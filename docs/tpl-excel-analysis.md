# TPL Excel (TPL - PRIMADZ EDITED 2.xlsm): pagsusuri

> Pinag-aralan noong 2026-11-29 mula sa kopya. Hindi binago ang file.
> Ito ang magiging **pattern ng printing** sa ERP. Ang mga print sheet ay naka-ayon sa **pre-printed na papel** (resibo, policy at COC), kaya ang posisyon ng bawat cell ay dapat manatili.

## Mga sheet
| Sheet | Para saan |
|---|---|
| **TPL Form** | Dito tina-type ang detalye (input). May button: Save, Modify, Reset (macro). |
| **Record** | Database: bawat na-save na TPL (isang row bawat isa). |
| **Policy-Print** | Print sa policy form. |
| **OR-Print** | Print sa Official Receipt (may breakdown ng bayad). |
| **COC-Print** | Print sa COC (lumang form). |
| **COC-PRINT NEW** | Print sa COC (bagong form; may print area A1:E17). |

Lahat ng print sheet: **A4 (paperSize 9), portrait**. Ang mga print sheet ay kumukuha lang sa TPL Form (formula).

## TPL Form (input)
| Cell | Label | Halimbawa |
|---|---|---|
| C4 | Date | `=TODAY()` |
| C5 | Policy Type | (blangko) |
| C6 | Premium Total | 350 |
| C7 | Policy Number | 1704111 |
| C8 | COC Number | 19764015 |
| C9 | OR Number | 1454214 |
| C10 | Client Name | |
| C11 | Client Address | |
| C12 | Inception Date From | 2026-11-17 |
| E4 | Plate Number | |
| E5 | Year Model | 2010 |
| E6 | Make | YAMAHA |
| E7 | Type | TC |
| E8 | MV File Number | 040125--1234567 |
| E9 | Chassis Number | |
| E10 | Engine Number | |
| E11 | Verification Code | 7B58-8974-76C5-58B9 (ang Auth Code ng PrimeOne) |
| B14 / D14 | Prepared By / Referred By | |
| D1 / E1 | (gamit ng macro) row at serial kapag Modify | |

Expiration sa lahat ng print = Inception + 1 taon (`DATE(YEAR+1, MONTH, DAY)`).

## Bakit lumalabas ang FALSE
**Sa OR-Print, D12, D14 at D16** (at sa Policy-Print E12, E13 at E15 na kumukuha roon):
```
D12 = IF(B10=0,0, IF(B10=1800,1200, IF(B10=950,490, IF(B10=650,220, IF(B10=1250,690)))))
D14 = IF(B10=950,129, IF(B10=650,146.4, IF(B10=1250,175, IF(B10=1800,165))))
D16 = IF(B10=950,146.6, IF(B10=650,135.2, IF(B10=1250,164.6, IF(B10=1800,148.6))))
```
Ang B10 ay ang Premium Total. **Iilang halaga lang ang nakalista** (0, 650, 950, 1250 at 1800). Kapag iba ang premium, gaya ng **350 para sa motorsiklo o tricycle (TC)**, walang tugmang IF, kaya **FALSE** ang ibinabalik ng Excel.

Ang breakdown ng bawat premium (napatunayang tama ang kabuuan sa lahat ng apat):
| Premium | D12 | D14 | D15 = 12% ng total | D16 | D17 (fixed) | Kabuuan |
|---|---|---|---|---|---|---|
| 650 | 220 | 146.40 | 78 | 135.20 | 70.40 | 650 ✓ |
| 950 | 490 | 129 | 114 | 146.60 | 70.40 | 950 ✓ |
| 1250 | 690 | 175 | 150 | 164.60 | 70.40 | 1250 ✓ |
| 1800 | 1200 | 165 | 216 | 148.60 | 70.40 | 1800 ✓ |
| **350** | ? | ? | 42 | ? | 70.40 | D12 + D14 + D16 ay dapat **237.60** |

**Ayos:** idagdag ang tamang breakdown ng 350 (at ng iba pang premium na ginagamit), o gawing talaan ang breakdown. Sa ERP, gagawin itong **talaan ng premium** na mapapalitan sa settings, sa halip na mahabang IF.

## Iba pang mali sa file
1. **Policy-Print E7 = `'TPL Form'!#REF!`**: sira ang reference (nabura ang cell na tinutukoy). Laging `#REF!` ang lalabas sa print.
2. **COC-PRINT NEW B14 = `'TPL Form'!E8`** (MV File), pero dapat **E9 (Chassis)**. Kaya **dalawang beses lumalabas ang MV File, at wala ang Chassis** sa bagong COC print. (Tama ito sa lumang COC-Print.)
3. **Hindi sine-save ng macro (Save)** ang Premium (C6), Inception Date (C12), Verification Code (E11) at Policy Type (C5). Kaya sa **Modify**, hindi na maibabalik ang mga ito.
4. **Naiwan ang file sa "Modify" mode**: may laman ang D1 = 368 at E1 = 1. Ang susunod na **Save** ay **papatong sa row 368** (record #1), sa halip na gumawa ng bagong row. Burahin muna ang D1 at E1 bago mag-save ng bagong client.
5. Hindi binubura ng Reset ang Premium (C6) at ang Date.

## Mga sukat para sa printing sa ERP (para tumapat sa papel)
| Sheet | Margins (pulgada) | Mga column (lapad sa Excel unit) | Font |
|---|---|---|---|
| Policy-Print | L 0.25, R 0.25, T 0.75, B 0.75 | A 19, B 21.86, C 18.43, D 18.29, E 18.57 | Calibri 12; mga halaga Consolas 12 |
| OR-Print | L 0.7, R 0.7, T 0.75, B 0.75 | A 0.86, B 17.29, C 16.43, D 12.71, E 13.57 | Century Gothic 12; halaga Consolas 12 |
| COC-Print | L 0.24, R 0.24, T 0.55, B 0.75 | A 20.71, B 19.57, C 18, D 13, E 20.86 | Calibri 12 (10 sa chassis/engine) |
| COC-PRINT NEW | L 0.7, R 0.7, T 0.75, B 0.75; scale 99% | A 18.57, B 16.43, C 16.86, D 19.71, E 16.43 | Calibri 12 bold (8 sa chassis/engine) |
May **indent** din ang ilang cell (hal. pangalan sa Policy: 6, sa OR: 4). Sa COC-Print, **18 ang lapad ng column C at D** (iisang `<col min=3 max=4>`).

## Sa ERP (ginawa 2026-11-29)
- Nasa `src/utils/tplPrintLayouts.ts` ang apat na print (parehong lapad ng column, taas ng row, margin, font at indent). A4, walang margin sa browser.
- Inayos sa ERP: Policy E7 = **Chassis #** (dating `#REF!`; hula ito, kumpirmahin sa papel), COC NEW B14 = **Chassis #**, at **blangko** (hindi FALSE) ang linya kapag walang breakdown ang premium.
- Ang breakdown ay nasa **TPL Rates > OR Breakdown** (admin ang nagbabago). Sinusuri kung tugma ang kabuuan.
- Ikinumpara sa Excel na ginawang PDF (LibreOffice): karamihan ay wala pang 3 mm ang layo. Dahil iba-iba ang printer, may **"Usog sa PC na ito (mm)"** sa print window (naka-save sa bawat PC at bawat form).

## Mapa: TPL Form → PrimeOne → ERP
| TPL Form | PrimeOne (Renewal) | Tala |
|---|---|---|
| Plate Number (E4) | Plate # | |
| MV File Number (E8) | MV File # | sinusuri ng LTO |
| Chassis (E9), Engine (E10) | Serial/Chassis #, Motor/Engine # | |
| Make (E6), Year (E5) | Make, Vehicle Year | |
| Type (E7: TC, PC, MC…) | Vehicle Type / LTO MV Type / COC type | TC = tricycle, MC = motorcycle, PC = private car |
| Client Name (C10), Address (C11) | Assured Name, Assured Address | |
| COC Number (C8) | COC # | pinipili sa PrimeOne |
| Policy Number (C7), OR Number (C9) | Policy #, OR # | |
| Inception Date (C12) | Inception Date | |
| Verification Code (E11) | AUTH CODE (galing sa PrimeOne pagkatapos ng issuance) | |
| Premium Total (C6) | (charge sa wallet) | breakdown sa OR |
| — | Model/Series, Body Type, Color, Unladen Weight, Authorized Capacity, LTO Branch | **wala sa Excel; kailangan sa PrimeOne** |

## Inayos na Excel: TPL - PRIMADZ EDITED 3.xlsm (2026-11-29)
Ang **OR-Print D12, D14 at D16** lang ang binago (walang ginalaw sa layout, macro o button). Idinagdag ang 300, 350, 500 at 600, at blangko ("") sa halip na FALSE kapag wala ang premium. Nakatakdang mag-recalculate pagbukas (`fullCalcOnLoad`).

| Premium | D12 | D14 | D15 (12%) | D16 | D17 | Total |
|---|---|---|---|---|---|---|
| 300 | 123.91 | 32.62 | 36.00 | 37.07 | 70.40 | 300 |
| 350 | 152.07 | 40.03 | 42.00 | 45.50 | 70.40 | 350 |
| 500 | 236.55 | 62.28 | 60.00 | 70.77 | 70.40 | 500 |
| 600 | 292.88 | 77.10 | 72.00 | 87.62 | 70.40 | 600 |

Hati ng ₱950 ang ginamit (sabi ng may-ari: sundin ang Excel). Sinubok sa LibreOffice: tama ang OR-Print at Policy-Print sa 300/350/500/600/950. 

## TPL - PRIMADZ EDITED 4.xlsm (2026-11-29): para walang problema sa totoong gamit
Sa ibabaw ng EDITED 3:
- **Policy-Print E7** = MV File # (dating `#REF!`) at **B8** = Chassis # (dating MV File, kaya wala ang Chassis). Ngayon ay pareho na sa ayos ng COC-Print (row 13: Year, Make, Type, MV File; row 14: Plate, Chassis, Engine).
- **Policy B8/C8**: "shrink to fit", para hindi magdikit ang mahabang Chassis at Engine.
- **COC-PRINT NEW B14** = Chassis #.
- **TPL Form C6 (Premium)**: dropdown na 300, 350, 500, 600, 650, 950, 1250, 1800; hindi tatanggap ng iba.
- **D1/E1** binura (wala nang naiwang Modify).
- Hindi mababago ang macro sa loob ng file nang ligtas mula rito, kaya hiwalay ito: `docs/tpl-excel/Module1-ayos.bas` (Reset: binubura ang D1/E1 at ibinabalik ang =TODAY(); Save: sine-save din ang Inception, Premium, Verification Code at Policy Type sa Record AH:AK, at hindi magse-save kapag walang pangalan o mali ang premium; Modify: ibinabalik ang lahat ng ito, pati ang orihinal na petsa).
- Sa ERP, ganito na rin ang Policy print.
