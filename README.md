# PNP Smart Encoder

Program na nag-e-encode ng PNP National Police Clearance applicant mula sa ERP (erp.primadz.com) papunta sa pnpclearance.ph. May mga checkpoint para sa duty encoder.

- **Para sa encoder / pag-install sa PC:** basahin ang [`README.txt`](README.txt) (Windows) o [`README-MAC.txt`](README-MAC.txt) (Mac).
- **Mga desisyon at susunod na gagawin:** [`DECISIONS.md`](DECISIONS.md)
- **Paano gumagana ang mga site:** [`docs/pnpclearance-flow.md`](docs/pnpclearance-flow.md), [`docs/nbi-flow.md`](docs/nbi-flow.md), [`docs/erp-primadz-notes.md`](docs/erp-primadz-notes.md)
- **Mga prompt para sa Google AI Studio (pagbabago sa ERP):** [`prompts/`](prompts/)

## Laman ng repo

| File / folder | Para saan |
|---|---|
| `pnp_encoder.py` | Ang program mismo |
| `install.bat`, `run.bat`, `find_python.bat` | Pag-install at pagpapatakbo sa Windows |
| `install.command`, `run.command` | Pag-install at pagpapatakbo sa Mac |
| `config.example.json` | Halimbawa ng setting. Ang totoong `config.json` ay nasa bawat PC lang at **hindi** inilalagay dito. |
| `requirements.txt` | Mga Python package |
| `PNP_Clearance_Encoding_Template.xlsx` | Lumang Excel mode (ERP na ang ginagamit ngayon) |
| `tests/` | Mga test laban sa simulation ng pnpclearance.ph at ng ERP |
| `tools/build_template.py` | Gumagawa ng Excel template |

## Mga lihim — huwag i-commit

Ang `config.json` (may runner token at password), mga log, at mga screenshot ng applicant ay nasa `.gitignore`. Itinatanong ng program ang token at password sa unang takbo sa bawat PC.

## Pagpapatakbo ng mga test

```bash
pip install -r requirements.txt
python -m playwright install chromium
python tests/test_auto.py        # buong daloy, awtomatiko
python tests/test_registered.py  # applicant na registered na
python tests/test_pause.py       # pause sa schedule
python tests/test_keepopen.py    # error panel (may sinadyang error)
```

## Paggawa ng zip para sa mga PC

Kopyahin ang mga file sa itaas, maliban sa `tests/`, `prompts/`, `docs/`, `tools/`, at sa mga `.md`, sa isang folder na `PNP-Encoder` (Windows) o `PNP-Encoder-Mac` (Mac), tapos i-zip. Sa pag-update ng PC, palitan lang ang `pnp_encoder.py` at `README.txt`; **huwag galawin ang `config.json`**.
