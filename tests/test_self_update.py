# Unit test ng apply_update: pinapalitan lang ang package kapag tama ang checksum, Python at VERSION,
# at hindi kailanman ginagalaw ang config.json at logs.
import base64, hashlib, io, sys, tempfile, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pnp_encoder as pe


def make_zip(files: dict[str, str]) -> dict:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    raw = buf.getvalue()
    return {"zipBase64": base64.b64encode(raw).decode(), "sha256": hashlib.sha256(raw).hexdigest()}


d = Path(tempfile.mkdtemp())
(d / "pnp_encoder.py").write_text('VERSION = "old"\n')
(d / "config.json").write_text('{"secret": 1}')
(d / "run.bat").write_text("old run")

good_files = {"PNP-Encoder/pnp_encoder.py": 'VERSION = "2099.01.01"\nprint(1)\n',
              "PNP-Encoder/run.bat": "new run", "PNP-Encoder/config.json": "{}",
              "PNP-Encoder/logs/x.csv": "pii"}
ok = {"version": "2099.01.01", **make_zip(good_files)}

assert pe.apply_update(d, {**ok, "version": pe.VERSION}) is False  # parehong bersyon
bad_cases = [
    ({**ok, "sha256": "x"}, "checksum"),
    ({"version": "2099.01.01", **make_zip({"pnp_encoder.py": 'VERSION = "2099.01.01"\ndef (:\n'})}, "syntax"),
    ({"version": "2099.02.02", **make_zip(good_files)}, "VERSION"),
    ({"version": "2099.01.01", **make_zip({"run.bat": "x"})}, "walang pnp_encoder.py"),
]
for data, why in bad_cases:
    try:
        pe.apply_update(d, data)
        raise AssertionError(f"dapat tinanggihan: {why}")
    except (ValueError, SyntaxError):
        pass
    assert (d / "pnp_encoder.py").read_text() == 'VERSION = "old"\n', f"nagalaw kahit mali ({why})"
    assert (d / "run.bat").read_text() == "old run"

(d / "install.bat").write_text("same")
same_mtime = (d / "install.bat").stat().st_mtime_ns
ok = {"version": "2099.01.01", **make_zip({**good_files, "PNP-Encoder/install.bat": "same",
                                           "PNP-Encoder/README.txt": "bago"})}
assert pe.apply_update(d, ok) is True
assert (d / "pnp_encoder.py").read_text().startswith('VERSION = "2099.01.01"')
assert (d / "README.txt").read_text() == "bago", "bagong file: isinusulat"
assert (d / "install.bat").stat().st_mtime_ns == same_mtime, "walang pagbabago: hindi ginagalaw"
assert (d / "run.bat").read_text() == "old run", "tumatakbong launcher: hindi pinapalitan habang bukas"
assert (d / "run.bat.new").read_text() == "new run", "bagong launcher: naka-save bilang .new"
assert (d / "config.json").read_text() == '{"secret": 1}', "hindi dapat galawin ang config.json"
assert not (d / "logs").exists(), "hindi dapat isama ang logs"
assert (d / "pnp_encoder.prev.py").read_text() == 'VERSION = "old"\n'
print("PASS test_self_update")
