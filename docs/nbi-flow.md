# NBI Clearance (clearance.nbi.gov.ph): mga page, field at hakbang

> Pinag-aralan noong 2026-11-28. **Walang na-submit, walang na-click, walang ginawang account.**
> Pinagmulan ng impormasyon:
> - **[NAKITA]**: binuksan ang unang page sa browser (headless) at binasa ang form (walang click).
> - **[CODE]**: binasa sa pampublikong JavaScript ng site (`/js/home-bundle.js`, `/profile-bundle.js`). Hindi pa ito nakita nang aktwal. **Kumpirmahin ito sa unang totoong subok.**

## Teknikal
- React app (lumang bersyon, 2018). Ang API ay `https://alpha-ws.nbi-clearance.io/api/v1` (`API_ENDPOINT` sa HTML).
- Dalawang bahagi: **home** (`/`, sign in at register) at **profile** (`/profile`, `/appointment`, `/transactions`, `/print`, `/account-security`), na kailangan ng login.
- Ang mga field ay may `name=` (hal. `select[name=gender]`), kaya madali ang selector. Kakaunti ang `id`.
- May **reCAPTCHA** (www.google.com/recaptcha) sa register. Ang encoder ang sasagot nito, gaya sa PNP.
- Mga host na kailangan ng browser: `clearance.nbi.gov.ph`, `alpha-ws.nbi-clearance.io`, `www.google.com`, `www.gstatic.com`, `cdnjs.cloudflare.com`.

![Unang page](img/nbi-01-home.png)

## Page 1: Unang page (`/`) [NAKITA, subok sa iMac 2026-11-28]
- Pagbukas, **tatlong modal na sunod-sunod** bago magamit ang form:
  1. **DATA PRIVACY CONTENT** (English/Tagalog) → button na **I AGREE**
  2. **ADVISORY** (kailangan ng 2 valid government ID; hindi tinatanggap ang Company ID at Barangay Clearance; Barangay Certificate para sa FTJ) → **CLOSE**
  3. **NBI Clearance Delivery now available!** (promo) → **CLOSE**
  - Ang tunay na text ng button ay "Close"; naka-uppercase lang sa CSS. Gumamit ng case-insensitive na paghahanap.
- Sa itaas, **Sign In**: `input[name=email]`, `input[name=password]`, button na **SIGN IN**, at link na "Forgot Password?".
- Sa kanan, ang **REGISTER AS NEW ACCOUNT** (nasa page 2).
- May link din sa **First Time Jobseekers** (RA 11261) at **NBI Clearance Online Verification**.
- Convenience fee mula sa API (`/maintenance/convenience_fee`): **₱30**, `is_waived: false`.

## Page 2: Register form (nasa unang page din) [NAKITA]
Dalawang opsyonal na button sa itaas: **REGISTER USING GOVERNMENT ID** at **REGISTER USING NBI CLEARANCE (2014 ONWARDS)**. Hindi natin ito gagamitin para sa bagong registration.

| Label | Selector | Uri | Mga pagpipilian / patakaran |
|---|---|---|---|
| Gender | `select[name=gender]` | select | `MALE`, `FEMALE` |
| Civil Status | `select[name=civil_status]` | select | `SINGLE`, `MARRIED`, `SEPARATED`, `WIDOW`, `DIVORCED`, `ANNULLED`, `WIDOWER`, `SINGLE PARENT` |
| Birth Date (Year) | `select[name=birth_date_year]` | select | `2026` … `1900` |
| Birth Date (Month) | `select[name=birth_date_month]` | select | value `01`–`12` (text January…December) |
| Birth Date (Day) | `select[name=birth_date_day]` | select | value `01`–`31` (text 1–31) |
| First Name | `input[name=first_name]` | text | placeholder "Ex. DAVID JR, JOHN III": **ang qualifier (JR, III) ay kasama sa First Name** |
| Middle Name | `input[name=middle_name]` | text | **hindi required** |
| Last Name | `input[name=last_name]` | text | placeholder "Surname" |
| Mobile Number | `input[name=mobile]` | text | format `09XXXXXXXXX` (11 digits, may 0 sa unahan) |
| Email | `input[name=email]` (2nd sa page) | email | "Email address should be ACTIVE". **Ingat: may isa pang `name=email` sa Sign In; gamitin ang nasa register form.** |
| Password | `#password` | password | |
| Confirm Password | `#password_confirmation` | password | |
| Terms of Service | `input[name=terms_of_service]` | checkbox | pag-check, lalabas ang **Terms modal na may AGREE / DECLINE**; kailangang pindutin ang AGREE |
| reCAPTCHA | checkbox na "I'm not a robot" (iframe) | captcha | **encoder**. Tingnan ang babala sa ibaba. |
| | button **SIGN UP** / **CANCEL** | | |

- **Berdeng check** sa Mobile at Email: tinitingnan agad ng site (`/register/validate-mobile`, `/register/validate-email`) kung wala pang account na gumagamit nito.
- Minsan "Apelyido" ang label ng Last Name (may Tagalog na bersyon ang page); pareho ang `name=last_name`.

### ⚠ reCAPTCHA sa browser ng program [NAKITA 2026-11-28]
- Sa Chrome na binuksan ng Playwright (kontrolado ng program), **hindi makapasa ang tao sa reCAPTCHA**. Ganito rin ang nangyari sa LandBank. Hindi ito lulusutan.
- May nakasulat din sa CAPTCHA: *"This site is exceeding reCAPTCHA Enterprise free quota"*. Problema ito ng NBI site, at maaaring ito rin ang sanhi.
- **Susunod na subok:** mag-register sa **sariling Chrome** ng encoder. Kapag pumasa roon, ang registration (hanggang SIGN UP, OTP at activation) ay gagawin sa sariling Chrome. Ang program ay para sa mga page pagkatapos mag-login, kung walang CAPTCHA sa sign-in.

### Daloy pagkatapos ng SIGN UP [CODE]
1. `POST /register/validate` (kasama ang captcha). Kapag may mali, lalabas ang error at magre-reset ang captcha.
2. `POST /register/otp`: magpapadala ng **OTP sa cellphone ng customer**.
3. Lalabas ang modal na **One-Time Password (OTP)** (6 digits, `XXXXXX`) na may "Resend OTP". **CHECKPOINT: ang encoder ang maglalagay ng OTP mula sa customer.**
4. `POST /register` → modal na **Account Activation**: "We sent an ACTIVATION LINK to your EMAIL."
5. Bubuksan ang activation link mula sa email (`/activated`). **Dito gagamitin ang Hostinger Mail API** para basahin ang all.mail@primadz.com.
6. Mag-sign in. Pagkatapos ng login, pupunta sa `/profile`.
- May MFA (SMS/email/authenticator) sa `/account-security`. **Huwag i-on**, gaya sa PNP. Kapag may OTP sa login, checkpoint.

## Page 3: Profile / Application (`/profile`) [CODE]
Kailangang kumpleto ang profile bago mag-apply. Lahat ng may ✱ ay `required`.

| Label | Selector `name=` | Uri | Mga pagpipilian / tala |
|---|---|---|---|
| First Name ✱ | `fname` | text | |
| Middle Name ✱ | `mname` | text | |
| Last Name ✱ | `lname` | text | |
| Gender ✱ | `gender` | select | `MALE`, `FEMALE` |
| Nickname | `alias_name` | text | opsyonal |
| AKA/Other Name | `aka_name` | text | opsyonal |
| Civil Status ✱ | `civil_status` | select | gaya sa register (dito ang spelling ay `ANULLED`) |
| Birth Place ✱ | `bplace` | text | |
| Citizenship ✱ | `citizenship` | select | `FILIPINO` + mahabang listahan |
| Address ✱ | `address` | text | "Street/Unit/Bldg/Village, Barangay, City/Town, Province": **iisang field** |
| Mobile ✱ | `mobile` | text | |
| Email ✱ | `email` | email | |
| Husband's Last Name | `husband_surname` | text | para sa may asawa |
| Spouse Name | `spouse_name` | text | |
| Spouse Birth Place | `spouse_bplace` | text | |
| Father Name ✱ | `father_name` | text | |
| Father Birth Place ✱ | `father_bplace` | text | **bago, wala sa PNP** |
| Mother Name ✱ | `mother_name` | text | |
| Mother Birth Place ✱ | `mother_bplace` | text | **bago, wala sa PNP** |
| Educational Attainment ✱ | `education` | select | `COLLEGE GRADUATE`, `VOCATIONAL`, `COLLEGE LEVEL`, `HIGH SCHOOL GRADUATE`, `HIGH SCHOOL LEVEL`, `ELEMENTARY GRADUATE`, `MASTERAL`, `DOCTORAL`, `POST BACCALAUREATE` |
| Occupation ✱ | `occupation` | text | |
| Religion ✱ | `religion` | select | `ROMAN CATHOLIC`, `CHRISTIAN`, `ISLAM`, `BORN AGAIN`, `IGLESIA NI CRISTO`, `OTHER`, at iba pa |
| Height (CM) ✱ | `height` | text | may Feet (`foot`) / Inch(es) (`inches`) converter |
| Weight (KG) ✱ | `weight` | text | |
| Complexion ✱ | `complexion` | select | `FAIR`, `DARK`, `WHITE`, `YELLOW`, `BROWN`, `RED` |
| Identifying Marks | `scars_marks` | text | opsyonal |
| (Foreigner lang) | `alien_name`, `alien_address`, `passport_no/date/place`, `acr_no/date/place` | text | hindi natin kailangan |

Wala ang birth date sa form na ito; galing ito sa register.

Pagtutugma sa mga default natin sa PNP:

| PNP default | NBI value | Tala |
|---|---|---|
| Height 169, Weight 60 | `169`, `60` | pareho |
| Fair | `FAIR` | |
| Senior High School Graduate | **`HIGH SCHOOL GRADUATE`** | walang "Senior High" sa NBI |
| Roman Catholic | `ROMAN CATHOLIC` | |
| FILIPINO | `FILIPINO` | |
| Blood Type, Police Station | (wala sa NBI) | |
| Others (occupation?) | kailangang itanong | ✱ required ang Occupation |

May modal din na **Type of ID** (`ID_name`: UMID, PASSPORT, NATIONAL ID, PHILHEALTH, VOTERSID, BIR, PRC, BIRTHCERT, DRIVERSLIC, PAGIBIG, POSTALID, at iba pa) + **ID Number** (`ID_presented`) na ipinapadala kasama ng `POST /apply/me`. **Kailangang kumpirmahin kung kailan ito lumalabas.**

## Page 4: Apply + Appointment (`/appointment`) [CODE]
1. **Purpose ✱** (`select[name=purpose]`): `ABROAD` o `LOCAL`.
2. **Purpose Detail ✱** (`select[name=detail]`): galing sa `/purposes` ayon sa napili. Default sa code: `LOCAL` → "MULTI-PURPOSE CLEARANCE" ₱130.00.
3. **Delivery Type** (`select[name=detail]`, pangalawa): pickup o DELIVERY. Kapag DELIVERY, may Receiver name, Street, Zip Code, Province, City/Municipality, Barangay. **Pickup lang tayo.**
4. **Select NBI Branch** (dropdown na may "Select..."): galing sa `/branches`. Kailangan dito ang NBI San Pablo / Sta. Rosa / Calamba (Llanas) / V-Mall Sta. Rosa. **Hindi pa alam ang eksaktong pangalan sa listahan** (kailangan ng login para makita).
5. **Calendar ng schedule**: kinukuha sa `/schedule/me?branch=<code>`. Pipili ng petsa at oras (lumalabas ang "8:00AM"–"5:00PM"). Paalala ng site: "Please complete branch selection and payment to confirm your appointment."
6. May **Handog ng Pangulo special rate** minsan, na may **mahigpit na 5:00 PM payment cutoff** sa araw ding iyon; mag-e-expire kapag hindi nabayaran.

**Ayon sa napagkasunduan (gaya sa PNP): ang program ay hanggang Purpose (+ branch kung sigurado). Ang ENCODER ang bahala mula schedule hanggang bayad.**

## Page 5: Payment [CODE]
- "To complete transaction please choose payment option". May talaan ng **Particular / Amount / Total** (NBI Clearance Fee + System/Convenience Fee ₱30), **Appointment Schedule**, at "Please pay within the day."
- Button: **Proceed to Payment** → paalala → pagkatapos pumili ng payment option, lalabas ang **Reference Number** ("Your REFERENCE NUMBER shall serve as your GATE PASS").
- Mga payment option (`payment:`): `otc` (Bank OTC), `bank` (Online Bank), `nonbank` (Bayad Center at iba pa), `ecpay`, `seveneleven`, `card`, **`gcash`**, `paymaya` (Maya), `shopee` (naka-disable), `dragonpay`.
- **GCash: encoder ang magbabayad.** Hindi kailanman magbabayad ang program.
- Pagkatapos: "Thank you for using NBI ONLINE APPLICATION SYSTEM!" → **TRANSACTION PAGE** (`/transactions`). Dito kukunin ng program ang **Reference Number** para sa ERP (kapag pinindot ng encoder ang TAPOS NA).

## NAKITA SA TRIAL (2026-12-02, Windows PC, totoong customer)

> Unang buong subok mula register hanggang Reference #. Tool: `tools/nbi_trial.py` (Playwright +
> **naka-install na Google Chrome**, `channel="chrome"`, hiwalay na profile). Ang mga screenshot ay
> nasa PC lang (may personal na detalye), hindi sa repo. Walang personal na detalye ng customer dito.

### Mga desisyon ni Christian sa trial
- **Office email ang gagamitin** (`apelyido.inisyal` + 2 digit ng birth year `@primadz.com`, gaya ng sa ERP), para pumasok sa catch-all na all.mail@primadz.com ang activation. Inulit ang registration nang personal na email ang unang nagamit.
- **Automatic na ang mga popup** (hindi na encoder ang pipindot ng I AGREE). Tingnan ang listahan sa ibaba. **Pero HINDI ang PROFILE PREVIEW** (may SAVE/SUBMIT; encoder ang bahala).
- **Puwedeng pindutin ng program ang GCash at Proceed** para lumabas ang Reference # (`--allow-payment-option`). Ang encoder ang magbabayad gamit ang GCash app sa cellphone. Hindi kailanman nagbabayad ang program; laging harang ang ibang payment option.
- **Hindi na ise-save ang Reference #** sa ERP. Sa halip, **button na PAID** na pipindutin ng encoder pagkatapos magbayad (gaya ng PNP mula 2026-12-01).

### Register (`/`)
- Tatlong popup pagbukas, **automatic**: DATA PRIVACY CONTENT → `I AGREE`; ADVISORY → `Close`; "NBI Clearance Delivery now available!" → `Close`.
- Tama ang mga field at selector sa talaan sa itaas (Page 2).
- **reCAPTCHA: PUMASA sa naka-install na Chrome** (`channel="chrome"`), dalawang beses. Iba ito sa Chromium ng Playwright (2026-11-28, hindi pumasa). **Gamitin laging ang naka-install na Chrome.** Encoder pa rin ang sasagot.
- Pagka-SIGN UP, nagre-reset ang reCAPTCHA at lumalabas ang **OTP modal**: "One-Time Password (OTP)", 6 digit (`X X X X X X`), huling 4 digit ng mobile (`XXXX-XXX-NNNN`), button na **RE-SEND ONE-TIME PASSWORD (OTP) (29)** (may ~30s countdown) at **SUBMIT**. Galing sa **SMS** ang OTP → checkpoint ng encoder.
- Tinanggap ang office email (berdeng check). Iba ang mobile number sa ikalawang registration, kaya **hindi pa nasusubok** kung tatanggihan ang parehong mobile sa pangalawang account.

### Register: babaeng may asawa (o dating may asawa) [NAKITA 2026-12-02, walang SIGN UP]
Kapag **Gender = FEMALE** at ang Civil Status ay **MARRIED, SEPARATED, WIDOW, WIDOWER, DIVORCED o ANNULLED**, nag-iiba ang form:

| Field | Label | Placeholder | Required |
|---|---|---|---|
| `last_name` | **"Apelyido ng dalaga"** (dating "Last Name") | "Maiden Name (Apelyido ng Pag-kadalaga)" | ✱ |
| `husband_last_name` (**bago**, sa ilalim ng Last Name) | **"Husband's Surname"** | "Husband's Surname (Apelyido ng Asawa)" | ✱ |

- Hindi lumalabas para sa FEMALE + SINGLE / SINGLE PARENT, at **hindi kailanman para sa MALE**.
- Sa **register**, `ANNULLED` ang value ng Annulled; sa **profile** ay `ANULLED`. Magkaiba: piliin ayon sa page.
- Sa profile, ito ay `husband_surname` (Husband's Last Name).
- **Pagkuha mula sa ERP para sa babaeng may asawa** (kinumpirma ni Christian 2026-12-02):

  | NBI | Galing sa ERP (NPC) |
  |---|---|
  | `first_name` | First Name (+ qualifier) |
  | `last_name` (Apelyido ng dalaga) | **Middle Name** ng ERP (apelyido noong pagkadalaga) |
  | `husband_last_name` (Husband's Surname) | **Surname** ng ERP (apelyido ng asawa) |
  | `middle_name` | **bagong input sa ERP: "Gitnang apelyido noong pagkadalaga"** (para sa babaeng may asawa / dating may asawa) |

  (Desisyon ni Christian 2026-12-02: hiwalay na input box ito, hindi kinukuha sa Mother's Surname.)

### Activation email (para sa Hostinger Mail API)
- **From:** `NBI Online Services <support@nbi-clearance.com>`
- **Subject:** `NBI Online Services: Membership Confirmation`
- **To:** ang office email ng customer → dito itutugma ng program ang customer.
- Laman: "Activation Link … Click the link below to activate." Button **Activate Account** → `https://alpha-ws.nbi-clearance.io/api/v1/activate/<id>/<hash>?expires=<unix>&token=…&signature=…`
- **May `expires` ang link** (mukhang maikli, ~10 minuto); buksan agad.
- Kapag tagumpay: redirect sa `https://clearance.nbi.gov.ph/email-verification?success=1` → ito ang tsek ng program.
- Sa webmail, ang Activate Account ay nagbubukas ng bagong tab.

### Login at session
- Pagka-Sign In → `/profile`. Lumalabas ang **"Important: Update your password"** (CHANGE PASSWORD NOW / **Not now**) sa bawat page load → **automatic na `Not now`**. Hindi ito `.modal`, kaya hinahanap ang "Not now" kahit saan.
- **Nasa `sessionStorage` (bawat tab) ang login**, hindi sa cookie: ang bagong tab o ang muling pagbukas ng Chrome ay **naka-logout**. Kaya: iisang tab mula login hanggang Reference #; mag-login ulit kapag binuksan ulit ang browser.
- Walang OTP/MFA sa login (hindi in-on ang MFA).

### Profile (`/profile`)
- Kumpirmado ang talaan sa Page 3 (parehong `name=`). Dagdag:
  - **Address = ISANG text field** (`name=address`), label **"Street/Unit/Bldg/Village, Barangay, City/Town, Province ✱"**, walang dropdown. Bubuuin ng program mula sa ERP: `<street>, <barangay>, <city>, <province>` (hal. format na nakita: `<NO> <STREET> BRGY <BRGY> <CITY> <PROVINCE>`, uppercase).
  - Naka-lock (abo) ang **First/Last Name, Gender, BirthDate, Email** (galing sa register). Puwedeng palitan ang Civil Status, Mobile at iba pa.
  - Middle Name: "(Type NA if no Middle Name)"; Father Name / Father Birth Place: "(Type NA if no …)".
  - Walang Husband's Last Name na lumabas (lalaki ang customer).
  - Value na kakaiba: `ANULLED` (text ANNULLED), `JEHOVA'S WITNESS` (text JEHOVAH'S WITNESS), `BIBILE METHODIST`.
  - Bagong Religion option: EVANGELICAL, BUDDHIST, PROTESTANT, SEVENTH DAY ADVENTIST, BAPTIST, LATTER DAY SAINT, PENTECOST, UNITED METHODIST, CHURCH OF CHRIST, JESUS MIRACLE CRUSADE, AGLIPAYAN, CHURCH OF GOD, JESUS IS LORD CHURCH, EL SHADDAI, ASSEMBLIES OF GOD, HINDU, JUDAISM, SIKH.
- **SAVE INFORMATION** → modal na **PROFILE PREVIEW** (suriin ang detalye) na may **CLOSE** at **SUBMIT**. ⚠ Huwag automatic na isara ito. Encoder ang pipindot ng SUBMIT (o program kapag kumpirmado ang data).
- Pagka-SUBMIT: read-only na buod sa `/profile`: **Application Type: NEW**, **ID Presented: -**, at lahat ng detalye. Walang hiwalay na button na "Apply" na nakita sa buod; ang `/appointment` ay direktang binuksan.

### Appointment / Payment (`/appointment`)
- Pagbukas: modal na **"Important Reminder"** (English/Tagalog): ang Reference Number ay ibibigay pagkapili ng payment option; GATE PASS ito sa NBI → **Close** (ligtas, puwedeng automatic).
- **Walang hiwalay na Purpose page na lumabas**: default ay **`MULTI-PURPOSE CLEARANCE` ₱130.00** (Particular/Amount, Total 130.00).
- **Select NBI Branch**: react-select v1 (`.Select-control`, `.Select-input input`, `.Select-option`), **may search** (i-type para salain). Bawat option: pangalan + address sa ilalim. Nakitang pangalan:
  - **`SAN PABLO LAGUNA`**: `4F SAN PABLO CITY SHOPPING MALL`
  - **`LIANAS CALAMBA`**: `LIANAS SUPERMARKET PARIAN CALAMBA LAGUNA` (⚠ "LIANAS", hindi "Llanas")
  - Sta. Rosa District Office at V-Mall Sta. Rosa: **hindi pa nahanap** (subukan ang `rosa`, `mall`).
- **Walang calendar/schedule na lumabas** bago o pagkatapos pumili ng branch. Ang tala ng site: "Please complete branch selection and payment to confirm your appointment." Ang schedule ay malamang pagkatapos ng bayad (tingnan sa susunod na subok, sa `/transactions`).
- **Type of ID**: hindi lumabas sa daloy na ito ("ID Presented: -").
- Mga payment option (button): Bank Over the Counter, Online Bank, Cash Payments, ECPay, 7-Eleven, Visa/Master Card, **GCash**, Maya, Shopee Pay, DragonPay App.
- **GCash** → modal na **"A REMINDER"**: "Once you click PROCEED TO PAYMENT: 1. A REFERENCE NUMBER will be generated 2. Use your GCash App 3. Pay using your REFERENCE NUMBER or scan QR Code" → **Proceed** / Close.
- **Proceed** → modal na **"Payment"**: **QR code** + **Reference Number** (10 character, letra at numero) + NBI Clearance Fee PHP 130.00 + System Fee PHP 30.00 = **Total PHP 160.00** → button **Accept**.
- Dito hihinto ang program: ipapakita sa encoder ang QR/Reference # para bayaran sa GCash app, tapos pipindutin niya ang **PAID** (bagong button). Hindi ise-save ang Reference #.

### Para sa ERP (NPC lang o NPC + NBI)
Sa Encode, pagpili ng **NPC** o **NPC + NBI**. Kapag NPC + NBI, dagdag na tanong (wala sa PNP):
- Civil Status, Birth Place, **Father Birth Place**, **Mother Birth Place** (NA kung wala), Occupation (required), Spouse Name/Birth Place kung may asawa.
- **NBI branch**: San Pablo → `SAN PABLO LAGUNA`; Cabuyao → `LIANAS CALAMBA` / Sta. Rosa / V-Mall Sta. Rosa (eksaktong pangalan ng huling dalawa: hanapin pa).
- Address: gamitin ang address ng PNP, pagsamahin sa isang linya.
- Education: walang "Senior High School Graduate" → `HIGH SCHOOL GRADUATE`.
- Email: office email (pareho sa PNP).
- Status: button na **PAID** (walang Reference #).

### Mga patakaran sa pag-encode sa NBI (Christian, 2026-12-02)
**Paglilinis ng text** (Address, Birth Place, Father/Mother/Spouse Birth Place):
1. `Ñ`/`ñ` → `N`.
2. `-` → space.
3. Alisin ang comma at lahat ng special character (letra, numero at space lang ang matitira).
4. Pagsamahin ang sunod-sunod na space; UPPERCASE.

| Field sa NBI | Galing sa ERP (PNP) | Halimbawa ng anyo |
|---|---|---|
| Address (`address`) | `houseNo` + `barangay` + `city` + `province`, sa ganitong ayos | `12 RIZAL ST BARANGAY IV A POB SAN PABLO CITY LAGUNA` (mula sa `Barangay IV-A (Pob.)`) |
| Birth Place (`bplace`) | `birthPlace` (PNP: "CITY/MUN, PROVINCE") → **City/Municipality Province** | `SAN PABLO CITY LAGUNA` |
| Spouse Name (`spouse_name`) | **buong pangalan**: First Middle Surname (kung MARRIED lang) | `JUANA REYES CRUZ` |
| Spouse Birth Place (`spouse_bplace`) | **bagong input sa ERP** (kung MARRIED) | City/Municipality Province |
| Father Name (`father_name`) | **buong pangalan**: First Middle Surname (+ qualifier) | `JUAN SANTOS CRUZ SR` |
| Father Birth Place (`father_bplace`) | **bagong input sa ERP** (required; `NA` kung wala) | City/Municipality Province |
| Mother Name (`mother_name`) | **buong pangalan**: First Middle Surname | |
| Mother Birth Place (`mother_bplace`) | **bagong input sa ERP** (required; `NA` kung wala) | City/Municipality Province |

- Sa pangalan, **walang comma**: `FIRST MIDDLE SURNAME` (kinumpirma ni Christian 2026-12-02).
- Sa Mother: **Mother Birth Place** input box (kinumpirma).

**NBI branch ayon sa POS:**
- **San Pablo POS** → `SAN PABLO LAGUNA` (automatic).
- **Cabuyao POS** → pipili ang encoder sa ERP: **Victory Mall (Sta. Rosa Laguna)**, **`LIANAS CALAMBA`**, o **Sta. Rosa District Office**. (Eksaktong pangalan sa NBI ng Victory Mall at Sta. Rosa District Office: hanapin pa gamit ang `branch rosa` / `branch victory`.) Pinapalitan nito ang dating "Iba pa (wala sa 3)".

### Paghahambing ng dropdown: NPC (pnpclearance.ph) → NBI
**Mga sagot ni Christian (2026-12-02):**
- **Complexion:** laging `FAIR` (default) sa NBI.
- **Education:** sundin ang **napili sa NPC (ERP form)**, gamit ang talaan sa ibaba. Ang walang eksaktong katumbas ay ang pinakamalapit na nakasulat doon.
- **Civil Status Widow:** `WIDOW`, babae man o lalaki (hindi WIDOWER).
- **Occupation:** **bagong input box sa ERP para sa NBI** (text), at iyon ang ita-type sa NBI. Hindi na gagamitin ang dropdown ng NPC.
- **Religion:** sundin ang **nasa ERP form (pareho sa NPC)**, itugma sa NBI ayon sa pangalan; `OTHER` kapag walang katumbas.

| Field | NPC (ERP) | NBI value | Tala |
|---|---|---|---|
| Gender | Male / Female | `MALE` / `FEMALE` | tugma |
| Qualifier | JR, JR II, SR, I…VIII, JR VII | (walang field) | **idikit sa First Name**: `JUAN JR` (site: "Ex. DAVID JR, JOHN III") |
| Civil Status | Single | `SINGLE` | |
| | Married | `MARRIED` | |
| | Legally Seperated | `SEPARATED` | |
| | Widow | `WIDOW` | babae man o lalaki |
| | Annulled | `ANULLED` (value; text ANNULLED) | |
| | (wala) | `DIVORCED`, `SINGLE PARENT` | wala sa NPC |
| Nationality / Citizenship | FILIPINO (210) | `FILIPINO` (~140) | parehong text para sa FILIPINO |
| Complexion | (anuman) | **`FAIR`** | laging default na FAIR |
| Educational Attainment | None, Elem Undergrad | `ELEMENTARY GRADUATE` | pinakamalapit (walang "level" sa elementary ng NBI) |
| | Elem Grad | `ELEMENTARY GRADUATE` | |
| | JHS Undergrad, JHS Grad, SHS Undergrad | `HIGH SCHOOL LEVEL` | |
| | SHS Grad (default) | `HIGH SCHOOL GRADUATE` | |
| | College Undergrad | `COLLEGE LEVEL` | |
| | College Grad | `COLLEGE GRADUATE` | |
| | Master Undergrad | `POST BACCALAUREATE` | pinakamalapit |
| | Master | `MASTERAL` | |
| | Doctorate Undergrad | `MASTERAL` | pinakamalapit |
| | Doctorate | `DOCTORAL` | |
| | Vocational | `VOCATIONAL` | |
| Religion | listahan sa ERP form (pareho sa NPC) | 28 (`ROMAN CATHOLIC`…) | itugma ayon sa pangalan; `OTHER` kapag wala. Kunin ang listahan sa ERP kapag ginagawa na ang code |
| Occupation | dropdown (100) para sa NPC | **text** | **bagong input box sa ERP para sa NBI**; iyon ang ita-type |
| Blood Type, PWD, Purpose, Police Station | mayroon | (wala) | hindi kailangan sa NBI |
| Purpose | General / LTOPF / SOSIA | `MULTI-PURPOSE CLEARANCE` (default) | walang pinili sa trial |

### Mga bagong input sa ERP para sa NBI (kapag **NPC + NBI**)
Mayroon na sa ERP (galing PNP): pangalan, qualifier, gender, civil status, birth date, nationality, birth place, address, mobile, height, weight, complexion, religion, education, occupation, at **father/mother/spouse given/middle/surname**.
**Kailangang idagdag:**
1. Pagpili sa Encode: **NPC** o **NPC + NBI**.
2. **Father Birth Place** ✱ (City/Municipality Province; `NA` kung wala). Puwedeng gamitin ang parehong dropdown ng Birth Place sa NPC.
3. **Mother Birth Place** ✱ (pareho).
4. **Spouse Birth Place** (kapag MARRIED).
5. **NBI Branch**: San Pablo = automatic; Cabuyao = dropdown na may 3 option (walang default).
6. **NBI Occupation** (text input box, para sa NBI lang).
6a. **Gitnang apelyido noong pagkadalaga** (text, required kapag FEMALE at hindi SINGLE / SINGLE PARENT). Sa NBI: Middle Name; ang Middle Name ng ERP ay magiging "Apelyido ng dalaga", at ang Surname ng ERP ay "Husband's Surname".
7. Gawing **required** kapag NPC + NBI: Father at Mother name (o `NA`), NBI Occupation, at Spouse name kapag MARRIED (opsyonal ang mga ito sa NPC).
8. Status: button na **PAID** (walang Reference #).

### Tool: `tools/nbi_trial.py`
- `python tools/nbi_trial.py --out <folder sa labas ng repo> [--start /profile] [--allow-payment-option]`
- Mga command (terminal o `<out>/cmd.txt`): `reg`, `snap <label>`, `branch <hanap>`, `click <text>`, `find`, `go <path>`, `url`, `quit`.
- Mga natutunan: ang pagre-restart ng script ay nagla-logout (sessionStorage); ang tab na binabantayan ay ang pinakabagong tab ng `nbi.gov.ph`.

## Hindi pa alam (kailangan ng totoong account o kasama ang encoder)
> Ang ilan dito ay nasagot na sa "NAKITA SA TRIAL" sa itaas. Natitira: pangalan ng Sta. Rosa at V-Mall sa branch list, ang schedule/calendar, kung kailan lumalabas ang Type of ID, at ang nangyayari pagka-Accept at sa `/transactions`.
- Eksaktong pangalan at code ng mga NBI branch sa dropdown.
- Hitsura ng calendar at time slot, at ang listahan ng Purpose Detail.
- Kung kailan lumalabas ang Type of ID / ID Number.
- Ang aktwal na itsura ng OTP modal at ng activation email (sender, subject, link).
- Paano lumalabas ang Reference # sa `/transactions` (selector).

**Mungkahi:** gumawa ng isang totoong account kasama ang isang customer (o staff na may sariling number), tapos sabay naming tingnan ang bawat page gamit ang browser ng encoder, at hihinto bago magbayad.

## NBI MODULE (2026-12-02, bersyon 2026.12.2.2)
- File: `nbi_encoder.py`. **Mula 2026.12.2.3: tumatakbo sa loob ng Smart Encoder** (thread, parehong PC ID ng PNP), hindi na hiwalay na window. Sa unang trial, tumigil ang hiwalay na window ilang segundo pagkabukas, kaya hindi nakuha ang NBI pagka-DONE ng PNP. Patayin gamit ang `"run_nbi": false` sa config.json. Puwede pa ring patakbuhin nang mag-isa: `python nbi_encoder.py`. Bubukas lang ang **Google Chrome** (profile `nbi-profile/`) kapag may **NPC + NBI** na tapos na sa PNP sa PC na ito.
- ERP: `POST /api/pnp-runner/nbi/claim` (kasama ang `nbiForm`: eksaktong value ng bawat field, binuo ng `src/utils/pnpNbi.ts`) at `POST /api/pnp-runner/nbi/result` (`IN_PROGRESS`, `QR_READY`, `PAID`, `ERROR`, `PENDING`).
- Daloy: Register (program ang pumupuno; encoder: password, reCAPTCHA, SIGN UP, OTP, activation link, Sign In) → Profile (program ang pumupuno at pumipindot ng SAVE INFORMATION; encoder ang SUBMIT sa PROFILE PREVIEW) → `/appointment` (program: Close sa Important Reminder, NBI branch) → **GCash + Proceed** → QR / Reference # → encoder ang magbabayad → **PAID** (o **PAY LATER**; puwedeng i-PAID sa ERP).
- Kapag may account na ang email: encoder ang magsa-Sign In; tuloy ang program.
- Religion na wala sa NBI → `OTHER` (ipinapakita sa panel). Branch na hindi makita → encoder ang pipili.
- Test: `tests/test_nbi.py` (pekeng NBI site; walang totoong NBI).

### 2026.12.2.5
- **Kusang pagpuno kahit mabagal ang site:** hinihintay ang form (hanggang 60s) bago punan, sinusuri kung napunan, at pinupunan ulit nang kusa kapag naging blangko (walang dagdag na button). Sa unang totoong subok, nauna ang program sa form kaya walang napunan.
- **Kasabay ng PNP:** kinukuha ang NBI pagka-Encode (hindi na hinihintay ang DONE ng PNP), sa hiwalay na Chrome window.
- **Sabay-sabay na NBI:** hanggang `nbi_parallel` (default = `max_parallel`, max 4) na window, bawat isa may sariling profile (`nbi-profile`, `nbi-profile-2`, ...).
- **Mas mabilis:** hindi na isinasara ang Chrome bawat client (bagong tab na lang), `wait_until="commit"`, at hindi kinukuha ang Google Fonts, video at mga tracker.

### 2026.12.2.6
- **Webmail (activation):** pagkalabas ng "activation link", binubuksan ang `webmail.hostinger.com`, nagla-login gamit ang **email ng client mula sa ERP** at ang **password ng office (pareho sa PNP; desisyon ni Christian 2026-12-02)**, binubuksan ang "Membership Confirmation" at pinipindot ang **Activate Account**. Pagka-activate: balik sa NBI tab na may email na sa Sign In (password ng NBI account: encoder). Kapag may hindi magawa sa webmail, ang encoder ang gagawa sa tab na iyon.
- Bago bawat webmail login: nililinis ang cookie ng Hostinger (logout sa mailbox ng naunang client).
- **Bilis:** bukas na ang Google Chrome at naka-load na ang NBI page pagbukas ng Smart Encoder (`"nbi_prewarm": false` para patayin); bagong naka-load na tab pagkatapos ng bawat client.

### 2026.12.2.7 (pagtatama ni Christian)
- Webmail: ang ila-login ay **all.mail@primadz.com** (catch-all) + password ng office. Hinahanap (search) ang **email ng client mula sa ERP**, binubuksan ang "Membership Confirmation", at ina-activate lang kapag nakasulat doon ang email ng client (kapag iba: balik sa inbox, hanap ulit; pagkatapos ng 5 subok, encoder na).
- **NBI account password = password ng office:** pinupunan na ng program ang Password at Confirm Password sa register.
- **Sign In:** pagka-activate, kusang inilalagay ang email ng client at ang password ng office, at pinipindot ang SIGN IN.
- Hindi na nili-logout ang webmail bawat client (iisang mailbox).

### 2026.12.2.8 (hiling ni Christian)
- Pagbukas ng Smart Encoder: **ERP lang ang bubukas**. Ang window ng PNP (Chromium) at ng NBI (Google Chrome) ay lalabas lang kapag pinindot ang **Encode**, at isinasara kapag wala nang nakapila (NBI: pagkalipas ng 30s).
- Wala na ang naka-load na NBI page sa simula (`"nbi_prewarm": true` sa config.json kung gusto ulit).
- Kahit `"max_parallel": 1`, hindi na bumubukas ang Chromium sa simula.

### 2026.12.5.25 (desisyon ni Ian, 2026-12-24)
- **Activation link galing sa ERP:** pagkalabas ng "activation link", tinatanong ng program ang ERP (`POST /api/pnp-runner/nbi/activation-link`). Binabasa ng ERP ang online@primadz.com, hinahanap ang "Membership Confirmation" na para sa email ng client sa ERP, at **link lang** ang ibinabalik (null habang wala pang email).
- Ibinibigay lang ng ERP ang link sa PC na nag-e-encode ng client na iyon (`IN_PROGRESS`). Sinusuri ng ERP at ng program na NBI ang link (`nbi-clearance.io`, `nbi-clearance.com`, `clearance.nbi.gov.ph`, may `/activate/`). Kapag nagpalit ng domain ang NBI: palitan ang dalawang listahan (`ACTIVATION_LINK_RE` dito, `NBI_HOSTS` sa `src/server/nbiActivationLink.ts` ng ERP).
- **Backup = webmail**, gaya ng dati: lumang ERP, walang naka-set na password ng online@, dalawang sunod na error, walang email sa loob ng 90 segundo, o walang `success=1` sa loob ng 45 segundo pagkabukas ng link.

### 2026.12.5.26 (hiling ni Ian: bilisan ang paghihintay)
- Tanong sa ERP bawat 1.5 segundo (dati 4). Wala pang link sa loob ng 10 segundo (dati 90): binubuksan na rin ang webmail **habang tuloy ang tanong sa ERP**; kung alin ang mauna, iyon ang gagamitin. Walang `success=1` sa loob ng 20 segundo (dati 45): webmail.
