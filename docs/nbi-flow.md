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

## Hindi pa alam (kailangan ng totoong account o kasama ang encoder)
- Eksaktong pangalan at code ng mga NBI branch sa dropdown.
- Hitsura ng calendar at time slot, at ang listahan ng Purpose Detail.
- Kung kailan lumalabas ang Type of ID / ID Number.
- Ang aktwal na itsura ng OTP modal at ng activation email (sender, subject, link).
- Paano lumalabas ang Reference # sa `/transactions` (selector).

**Mungkahi:** gumawa ng isang totoong account kasama ang isang customer (o staff na may sariling number), tapos sabay naming tingnan ang bawat page gamit ang browser ng encoder, at hihinto bago magbayad.
