# PrimeOne (primeone.com.ph): TPL Insurance issuance — mga page, field at hakbang

> Pinag-aralan noong 2026-11-29. **Walang login, walang na-submit.**
> - **[NAKITA]**: binuksan ang login page sa browser (walang tina-type o kini-click).
> - **[CODE]**: binasa sa pampublikong JavaScript ng site (`/assets/index.738a8d0c.js`). Kumpirmahin sa unang totoong subok.
> - **[TEMPLATE]**: ang pampublikong batch template ng PrimeOne (`https://operations.primeone.com.ph/storage//batch_template.xlsx`).

Paalala: ang tamang address ay **primeone.com.ph** (hindi sumasagot ang primeone.com).

## Teknikal
- React app. API: `https://api.primeone.com.ph/api` (Laravel Sanctum: `GET /sanctum/csrf-cookie`, tapos `POST /login`).
- May **AWS WAF captcha** at **Google reCAPTCHA** sa login. Ang encoder ang sasagot ng reCAPTCHA (gaya sa PNP).
- Portal ito ng **ahente**: Username + Password ng office account. Walang customer registration.
- **May bayad ang bawat issuance mula sa wallet ng ahente** ("Insufficient wallet funds", "Charged Amount"). Kaya dapat may kumpirmasyon ng encoder bago mag-submit, at hindi kailanman magsa-submit nang kusa ang program.

![Login](img/primeone-01-login.png)

## Page 1: Login (`/login`) [NAKITA]
| Field | Selector | Tala |
|---|---|---|
| Username | `#login-username` (`name=login`) | office account |
| Password | `#password` | |
| reCAPTCHA | "I'm not a robot" | **encoder** |
| Login | `#login-button` | |

## Mga page pagkatapos mag-login [CODE]
- `/dashboard`
- **`/issuance`**: pag-isyu ng bagong TPL (COC/policy). Dito ang automation.
- **`/issuance-history`**, `/issuance-search/:id`: listahan at paghahanap ng naisyu (dito kukunin ang COC/Policy # pagkatapos).
- `/digital-policy`, `/coc-series`: mga COC (Certificate of Cover) na naka-assign sa ahente.
- `/finance/v-wallet`, `/finance/wallet-statement`: wallet (pambayad sa bawat issuance).
- Iba pa: reports, sales, tickets, user management (hindi kailangan).

## Page 2: Bagong issuance (`/issuance`, `POST /issuance/new`) [CODE]
Tatlong grupo ng field. ✱ = kadalasang required (kumpirmahin sa site).

### Insurance Information
| Label sa site | Field sa API | Uri | Tala |
|---|---|---|---|
| Coverage | `coverage` | select | **1 Year** o **3 Years** (default 3) |
| Authentication Type ✱ | `authentication_type_id` | select | listahan galing sa site |
| Car Type ✱ | `car_type_id` | select | |
| Vehicle Type ✱ | `vehicle_type_id` | select | `data-management/get/vehicle_type` |
| LTO MV Type ✱ | `lto_mv_type_id` | select | depende sa Vehicle Type (may "TL - Trailer") |
| COC ✱ | `coc_id` | search select | **Search COC**: digital o manual COC na naka-assign sa ahente (`/issuance/async-coc-dd`). Kapag wala: "No available digital/manual COC". |
| Policy # | `policy_no` | text | |
| OR # | `or_no` | text | |
| LTO Branch ✱ | `lto_branch_id` | select | |
| Inception Date | `inception_date` | date | default: ngayon |
| Expiration Date | `expiration_date` | date | default: +3 taon (o +1 taon kapag 1 Year) |

### Vehicle Information
| Label | Field | Tala |
|---|---|---|
| Motor/Engine # ✱ | `engine_no` | max 40 |
| Serial/Chasis # ✱ | `chasis_no` | |
| Vehicle Make ✱ | `vehicle_make_id` | select |
| Vehicle Model/Series ✱ | `vehicle_model_id` | select, depende sa Make |
| Year | `vehicle_year` | |
| Unladen Weight/GVW in KG | `unladen_weight_kg` | |
| Body Type | `vehicle_body_type` | select |
| Authorized Capacity | `auth_capacity_kg` | |
| Vehicle Color | `vehicle_color` | |

### Owner's Information
| Label | Field | Tala |
|---|---|---|
| Assured Name ✱ | `assured_name` | max 100 |
| Mobile # | `mobile_no` | 11 digits |
| Assured Email Address | `email_address` | max 50 |
| Address (# Street, Barangay, City, ZIP Code) | `assured_address` | max 100 |
| Assured TIN # | `assured_tin` | |

Pagka-submit: kapag kulang ang wallet, lalabas ang "Insufficient wallet funds".

## Batch issuance (`POST /issuance/batch` → `/issuance/batch_save`) [TEMPLATE]
May upload ng file ("Batch file", `.csv`/`.xlsx`). Sinusuri muna ng site ("Total no. of rows", "Total no. of rows with errors", "Total Charges"), tapos isi-save. Mga column ng template (sa ganitong ayos):

1. Transaction Type · 2. Authentication Type · 3. Car Type · 4. Serial/Chassis No · 5. Motor No./Engine No. · 6. **Plate No** · 7. **MV file Number** · 8. Assured Name · 9. Assured Address · 10. Mobile Number · 11. Email Address · 12. O.R Number · 13. COC Number · 14. Policy Number · 15. Assured TIN · 16. Inception Date · 17. Expiration Date To · 18. Vehicle Type · 19. LTO MV Type · 20. LTO Branch · 21. Series/Model · 22. Vehicle Make · 23. Year · 24. Body Type · 25. Color · 26. Unladen Weight / GVW (KG) · 27. Authorized Capacity (KG)

May **Plate No** at **MV file Number** ang batch, pero wala sa single issuance form (kumpirmahin).

## Paghahambing sa ERP (TPL ngayon)
Ang TPL record sa ERP ay may **pangalan, contact, expiration, "vehicle details" (malayang text), premium at bayad** lang. Kulang para sa PrimeOne:
- **Sasakyan:** Plate No, MV File No, Chassis, Engine, Make, Model, Year, Body Type, Color, Unladen Weight, Authorized Capacity, Vehicle Type, LTO MV Type, Car Type
- **May-ari:** address, email, TIN
- **Policy:** Coverage (1 o 3 taon), Authentication Type, LTO Branch, COC #, Policy #, OR #

Kadalasang galing ang mga ito sa **OR/CR ng sasakyan**, kaya puwedeng kopyahin mula sa larawan ng OR/CR.

## Dalawang posibleng paraan ng automation
1. **Batch file (mas simple):** gagawa ang ERP ng file ayon sa template mula sa mga TPL ng araw, at ia-upload ng encoder (o ng program) sa PrimeOne batch. Kita agad ng site ang mga error at ang Total Charges bago i-save. Kailangan: **eksaktong mga pangalan** ng dropdown (Authentication Type, Car Type, Vehicle Type, LTO MV Type, LTO Branch, Make, Model, Body Type) ayon sa PrimeOne.
2. **Isa-isang issuance (gaya ng PNP smart encoder):** pupunuin ng program ang form sa `/issuance`, at ang encoder ang pipili ng COC at pipindot ng Submit (may bayad sa wallet).

## Hindi pa alam (kailangan ng office account; mag-login ang encoder, titingin lang)
- Ang mga listahan ng dropdown: Authentication Type, Car Type, Vehicle Type, LTO MV Type, LTO Branch, Make/Model, Body Type.
- Kung alin ang talagang required, at kung paano pumili ng COC.
- Ang itsura ng resulta (COC/Policy #) at kung saan ito kukunin para sa ERP.
- Magkano ang charge kada issuance at ang laman ng wallet.
