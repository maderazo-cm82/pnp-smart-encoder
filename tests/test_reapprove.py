"""Edit + I-approve ulit sa Encoders Hub: dapat ipoproseso ulit ng tumatakbong program."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pnp_encoder as pe


def rec_for(approved_at: str):
    item = {"id": "app-1", "customerEmail": "x@primadz.com", "pnpProfile": {},
            "pnpResult": {"stage": "PENDING", "approvedAt": approved_at}}
    return pe.Record(1, pe.profile_to_row(item, "pw"))


def test_reapproval_is_a_new_key():
    first = pe.handled_key(rec_for("2026-12-01T01:00:00.000Z"))
    again = pe.handled_key(rec_for("2026-12-01T01:00:00.000Z"))
    reapproved = pe.handled_key(rec_for("2026-12-01T02:30:00.000Z"))
    handled = {first}
    assert again in handled, "same approval is skipped (no error loop)"
    assert reapproved not in handled, "re-approved after Edit is processed again"


if __name__ == "__main__":
    test_reapproval_is_a_new_key()
    print("PASS test_reapprove")
