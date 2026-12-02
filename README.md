# PNP Smart Encoder

Program na nag-e-encode ng PNP National Police Clearance applicant mula sa ERP (erp.primadz.com) papunta sa pnpclearance.ph. May mga checkpoint para sa duty encoder.

- **Para sa encoder / pag-install sa PC:** basahin ang [`README.txt`](README.txt) (Windows) o [`README-MAC.txt`](README-MAC.txt) (Mac).
- **Mga desisyon at susunod na gagawin:** [`DECISIONS.md`](DECISIONS.md)
- **Paano gumagana ang mga site:** [`docs/pnpclearance-flow.md`](docs/pnpclearance-flow.md), [`docs/nbi-flow.md`](docs/nbi-flow.md), [`docs/primeone-tpl-flow.md`](docs/primeone-tpl-flow.md), [`docs/erp-primadz-notes.md`](docs/erp-primadz-notes.md)
- **Mga prompt para sa Google AI Studio (pagbabago sa ERP):** [`prompts/`](prompts/)

## Laman ng repo

| File / folder | Para saan |
|---|---|
| `pnp_encoder.py` | Ang program mismo |
| `install.bat`, `run.bat`, `find_python.bat` | Pag-install at pagpapatakbo sa Windows |
| `install.command`, `run.command` | Pag-install at pagpapatakbo sa Mac |
| `config.example.json` | Halimbawa ng setting. Ang totoong `config.json` ay nasa bawat PC lang at **hindi** inilalagay dito. |
| `requirements.txt` | Mga Python package |
| `tests/` | Mga test laban sa simulation ng pnpclearance.ph at ng ERP |
| `tools/build_package.py` | Gumagawa ng ZIP para sa Windows at Mac (auto-update) |

## Mga lihim — huwag i-commit

Ang `config.json` (may runner token), mga log, at mga screenshot ng applicant ay nasa `.gitignore`. Itinatanong ng program ang runner token sa unang takbo sa bawat PC.

Ang universal password ng PNP accounts ng office ay nasa `pnp_encoder.py` (`OFFICE_PNP_PASSWORD`), ayon sa desisyon ni Christian (2026-11-29). Kaya private dapat ang repo na ito.

## Pagpapatakbo ng mga test

```bash
pip install -r requirements.txt
python -m playwright install chromium
python tests/test_auto.py        # buong daloy, awtomatiko
python tests/test_registered.py  # applicant na registered na
python tests/test_pause.py       # pause sa schedule
python tests/test_keepopen.py    # error panel (may sinadyang error)
```

## NBI: bilis at PAUSE (config.json)

Kapag wala sa config.json ang mga ito, ang default ang gamit (hindi kailangang baguhin ang mga PC).

- `nbi_pace_ms` (default: kapareho ng `pace_ms`, 300; 0 = pinakamabilis): hintay (ms) bawat galaw sa NBI browser.
- `nbi_type_delay_ms` (default 40): hintay (ms) bawat letra kapag nagta-type sa NBI form.
- `nbi_field_gap_ms` (default 250): hintay sa pagitan ng mga field (mas matagal pagkatapos ng Gender, Civil Status at Birth Date).
- `nbi_profile_checkpoint` (default true): titigil bago pindutin ang SAVE INFORMATION; ang encoder ang pipindot ng **SAVE** sa panel.
- `nbi_payment_checkpoint` (default false): titigil bago ang GCash + Proceed; **CONTINUE TO PAYMENT** para tumuloy.
- **PAUSE** sa bawat NBI panel: hihinto ang program sa susunod na ligtas na punto at hindi gagalawin ang page.
  Ayusin ang kailangan, saka **RESUME** (hindi papatungan ang inayos mo), **ERROR (send to ERP)** o **STOP**.
  Ang window lang na iyon ang naka-pause (hindi ang ibang NBI window o ang NPC); hawak pa rin ng PC ang client sa ERP.

## Paglabas ng bagong version (auto-update ng mga PC)

1. Itaas ang `VERSION` sa itaas ng `pnp_encoder.py`.
2. `python3 tools/build_package.py` → `dist/PNP-Encoder-Windows-<VERSION>.zip` at `dist/PNP-Encoder-Mac-<VERSION>.zip` (walang config.json, logs, tests, docs).
3. Kopyahin ang dalawang ZIP sa ERP repo (`Primadz-blends/automation/pnp-encoder/`), i-update ang `release.json` (version, files.windows, files.mac, notes), at i-push sa `main`. Walang upload o login.
4. Kusang mag-a-update ang bawat PC sa susunod na pagbukas ng program (`GET /api/pnp-runner/update`, runner token). Sinusuri ang checksum, ang Python, at ang VERSION sa loob ng ZIP; hindi ginagalaw ang `config.json` at `logs`.

Mga test ng update: `python3 tests/test_self_update.py`.
