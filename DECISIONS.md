# Smart Encoder — STATUS, mga desisyon at mga susunod na gagawin

> Kopya ito ng note na `STATUS-at-mga-desisyon.md` sa Claude project na "Smart encoder".
> Ina-update ito sa dulo ng bawat session. Huling update: 2026-11-30 (TPL sa ERP at PrimeOne TPL encoder). Buod ng session: [`docs/session-log-2026-11-28-30.md`](docs/session-log-2026-11-28-30.md)

## 1. Ano ito, sa madaling salita
- **Smart encoder** (ang repo na ito; Python + Playwright): kinukuha ang applicant mula sa ERP (erp.primadz.com) at ine-encode sa pnpclearance.ph. Tumatakbo sa mga Windows PC (Cabuyao at San Pablo) at sa Mac para sa testing.
- **ERP**: repo `maderazo-cm82/Primadz-blends`, branch `main`. Naka-ON ang auto-deploy sa Hostinger, kaya ang bawat push sa `main` ay **live agad**.
- Binabago ang ERP sa **Google AI Studio** gamit ang mga prompt sa `prompts/`, o direktang push ni Claude kapag pinayagan.

## 2. Mga patakaran (mga napagkasunduan na)
- **Lahat ng button ay English** (desisyon ni Christian 2026-12-01), sa ERP at sa asul na panel ng Chromium. Ang bagong button ay laging English (hal. DONE, RETRY, SAVE PROFILE, Pay / Save, Approve, Delete). Puwedeng Tagalog ang paliwanag sa paligid nito.
- Password ng PNP account: **universal password ng office, nakalagay na sa program** (`OFFICE_PNP_PASSWORD` sa `pnp_encoder.py`, desisyon ni Christian 2026-11-29; dati ay nasa `config.json` lang). Hindi na ito itinatanong sa setup; ginagamit din ito kapag kulang o mali ang password sa `config.json`. Dahil dito, nasa private repo at sa mga ZIP sa ERP ang password. Email: galing sa ERP.
- Mga default: Height 169, Weight 60, Fair, Senior High School Graduate, Others, Roman Catholic, Blood Type Unknown, FILIPINO, Purpose General.
- Police Station: Cabuyao → Cabuyao PS; San Pablo → San Pablo City PS.
- Huwag i-on ang 2FA. Pinipindot ng program ang "Remind Me Later".
- Kapag registered na ang applicant, ina-update ang profile. Kapag may field na **hindi tugma** sa ERP, may checkpoint bago i-save.
- **Pause sa schedule**: pinupunan ng program ang Purpose at Police Station, tapos ang ENCODER ang bahala mula sa schedule hanggang sa bayad. Pagkatapos, pipindutin niya ang **TAPOS NA**, at kukunin ng program ang Reference # at ilalagay sa ERP.
- **Kapag may error**: hindi isinasara ang browser. May panel na may 4 na button: TAPOS NA (mano-mano), SUBUKAN ULIT, SUSUNOD NA APPLICANT, STOP.
- Hindi kailanman nagbabayad ang program. Hindi rin nito sinasagutan ang CAPTCHA.
- Ang Encode ay tumatakbo sa PC ng naka-login na ERP account (claim at lock).
- Lihim ang runner token: hindi kailanman ilalagay sa repo o sa group chat. Ang PNP password ay nasa private repo na (tingnan sa itaas); huwag pa ring ilagay sa group chat.

## 3. Mga kilalang problema
- **LandBank (lbp-eservices.com)**: hinaharang ang browser ng program ("Error 15", security service). Hindi ito lulusutan. **Nakumpirma (2026-11-28): gumagana sa sariling Chrome.** May button na sa panel: "BUKSAN SA SARILING CHROME (LandBank)" + Kopyahin ang EMAIL/PASSWORD. Gumagana ang GCash sa browser ng program.
- **AI Studio GitHub sync**: minsan "in sync" ang sabi pero walang na-push. I-check ang GitHub.
- Babala lang ang `SESSION_SECRET is not set` sa logs ng ERP. Mas secure kung lalagyan ito sa hPanel.

## 4. Mga naka-live na (ERP)
- Ayos sa collation error sa result update (commit 242df00).
- Qualifier dropdown ("JR." → "JR"), inalis ang Birth Cert Reg #, at checkbox na "Itago ang mga naka-default" (commit 7e250ee).
- Pula/berde na outline ng field, FTJ checkbox na pumipili ng FTJ/Regular, at inalis ang 2 text (commit 01ab664, na-review ni Claude 2026-11-28).

- **CA, absence at payslip (commit c43cb23, 2026-11-28, direktang merge ni Claude):** ang file/approve/reject/delete ng CA at absence request ay ipinapadala na sa server (dati sa device lang nase-save). Nakikita na rin ng empleyado sa My Page ang sariling payslip line (hindi ang sahod ng iba). **Ang mga CA na na-file bago ito ay naiwan sa device ng nag-file; ipa-file ulit.** Babala: dapat kunin muna ng AI Studio ang pinakabagong code bago mag-push ulit, o mabubura ito.
- **RBAC / job description (commit 1c04e33, 2026-11-28):** 6 na job description lang ang kinikilala (Supervisor, Admin, Finance, Senior Encoder, Encoder, Cashier), at eksakto na ang pagtutugma. Hindi na nagiging Full Admin ang titulong may "admin" lang sa loob. Kinikilala pa rin ang mga lumang spelling: Administrator, Sr. Encoder, Frontdesk. **Ang job description na wala sa listahan ay walang ibinibigay na access**: ayusin sa HR → Employees kung may nawalan ng access. Sinuri ang lahat ng 79 na API route: may session check ang bawat isa (o runner token).
- **Malinaw na error sa pag-save (commit 6577782):** kapag tinanggihan ng server ang pag-save (hal. walang MANAGE_PAYROLL), pulang "NOT SAVED to the server: <dahilan>" na ang lalabas, hindi na "saved locally".
- **Pag-save ng sariling account sa HR (commit a3b185f, 2026-11-28):** dati, "1001" ang inilalagay ng form kapag nakatagong PIN ng admin, kaya napapalitan ang PIN at nalolog-out ang admin. Ngayon, blangko na ang PIN field ("Hidden - leave blank to keep current PIN") at hindi na ito ginagalaw. Ang PIN ng admin na nag-save bago ang ayos ay malamang 1001 na.
- **Nalolog-out kapag nag-save sa HR (commit 5478f51):** ang tunay na sanhi ay ang Chrome, na awtomatikong naglalagay ng naka-save na password sa "New Password" field ng employee form. Itinuturing ito ng ERP na bagong password, kaya nalolog-out ang account at kailangang palitan ang password. Ayos: autocomplete="new-password" sa field. Babala: basahin ang confirm dialog; kung may "Issued new temporary password" na hindi sinasadya, pindutin ang Back to Edit.
  - Kinumpirma ni Christian (2026-11-28): hindi na nalolog-out pagkatapos ng 5478f51. May mas siguradong ayos sa branch (7a48c9d: nakatago ang password field hangga't hindi pinipindot ang "set a new password"); **naka-merge at live na** (2026-11-28).
- **Finance sync (commit 1418458, 2026-11-28):** ipinapadala na lang ang mga bahaging may pahintulot ang user. Wala nang maling pulang "NOT SAVED" sa cashier, at nase-save na ang payroll adjustments ng payroll manager na walang bank-ledger permission. Kinumpirma sa cashier account (2026-11-29): "Changes saved". Paalala: kailangang i-refresh (Ctrl+Shift+R) ang bawat PC pagkatapos ng deploy, dahil lumang code ang tumatakbo sa tab na bukas na bago ang deploy.
- **Mula sa audit, hindi pa naaayos (ERP):** (a) hindi ipinapatupad ng server ang "kailangang palitan ang password", at nasa source code ang default password; (b) ang mga CA at absence na na-file bago ang c43cb23 ay naiwan sa device ng nag-file; (c) 6 na lumang test ang pumapalya (printing, phase3); (d) mahinang hash para sa bagong account; (e) hindi ginagamit ang @google/genai at motion, pati ang updateQuickPos.js.
- **Mula sa audit, hindi pa naaayos (smart encoder):** (a) ~~sa TAPOS NA, maaaring lumang Reference # ang makuha~~ **naayos 2026-11-29: transaction lang na hindi pa lumilipas ang appointment ang puwedeng piliin; kailangang ilagay ang bagong pnp_encoder.py sa bawat PC**; (b) sumusuko ang ErpStore.write pagkalipas ng 15s; (c) /tmp/flowtest ang nakasulat sa mga test.
- **Old client emails mula sa Excel (commit 30607d0, 2026-11-29):** Operations → Export and Upload Database → "Old client emails (from Excel)". Admin o Operations access lang. Nadadagdagan lang ang listahan sa server, hindi napapalitan, at hindi ito ipinapadala sa mga PC. Lumalabas sa POS ang "OLD CLIENT (from old Excel records)". Galing sa RN_2024.xlsx (Ene 2, 2024–Mar 18, 2026) at RN_2026.xlsx (Mar 19–Nob 6, 2026): 31,182 na natatanging @primadz.com email. Ang ibang domain (gmail at iba pa) ay hindi isinama. **Na-upload na (2026-11-29): Total old clients 31,182. Kinumpirma ni Christian na lumalabas ang OLD CLIENT sa POS.**
- **Data retention (commits 73695e6 at f3a5c57, live 2026-11-29):** awtomatikong paglilinis, isang beses kada araw (at 1 minuto pagkatapos ng bawat deploy), at nakatala sa audit log ("DATA_RETENTION_CLEANUP"). Mga tuntunin, nasa `src/utils/dataRetention.ts`:
  - PNP applicant record (buong profile, Ref #, appointment): 7 araw mula nang ma-encode sa ERP.
  - Transaction: 5 taon. Ang email, pangalan, birthday at number sa transaction: 3 taon.
  - Listahan ng old client: 3 taon mula sa huling pagbisita. Papalitan ng 3,103 returning client (2+ araw bumisita) gamit ang "Replace the whole list".
  - Printing: kapag na-release ang job order, buburahin ang pangalan at contact; sales figures lang ang matitira. Ang POS sale ay nagiging "Walk-in Customer". TPL: hanggang sa expiration. Nasa mismong pagsasama ng printing data ang tuntunin, kaya hindi ito maibabalik ng kopya sa ibang PC.
  - Hindi ginagalaw ang iba (audit trail, logs at iba pa).
  - **Kinumpirma ni Christian (2026-11-29): tama ang lahat** (audit log, OLD CLIENT sa POS, printing "Released"). Napalitan ang listahan ng 3,103 returning client.
- **Hindi pa naaayos:** nawawala ang KAPETOLIO sa Assigned Branches tuwing nagse-save ng admin account.
- **Supervisor at payroll:** kailangan ng FINANCE module + MANAGE_PAYROLL sa HR settings ng supervisor para makapag-finalize.
- **Finalized payroll na hindi lumalabas sa Finance/HR:** sa pagsubok, gumagana ang server (lumalabas sa ibang admin). Hinala: kulang ang permiso ng nag-finalize (kailangan ng Admin o FINANCE + MANAGE_PAYROLL); hindi nagpapakita ng error ang app kapag tinanggihan ng server (403), "FAILED" lang sa maliit na indicator. Hinihintay ang sagot: sinong account, may FAILED ba, may UNAUTHORIZED_SNAPSHOT_MUTATION_BLOCKED ba sa audit log.
- **Bilis at layout (2026-11-28):** `pace_ms` 300 (mas mabagal, mas maingat na galaw); ERP sa kaliwa at automation sa kanan ng screen (`side_by_side`, `open_erp_window`).

- **Auto-update ng smart encoder mula sa ERP (2026-11-29):** ERP → Operations → **Automation Updates** (version info, download para sa bagong PC, mga PC na online, instructions). **Ang package ay nasa ERP repo sa GitHub (`automation/pnp-encoder/`: dalawang ZIP, Windows at Mac, + release.json)**; ang bawat PC ay humihingi ng sariling platform. Kasalukuyang version: **2026.11.30.1** (2026-11-30; may PrimeOne TPL encoder). Ligtas sa Windows: hindi pinapalitan ang tumatakbong run.bat (nagiging run.bat.new); i-push sa `main` para maglabas ng bagong version, walang upload o login. Sa bawat pagbukas ng program, kinukuha ng PC ang bagong version gamit ang runner token, sinusuri (checksum, Python, VERSION), pinapalitan ang mga file maliban sa config.json at logs, at kusang bumubukas ulit. Backup: pnp_encoder.prev.py. Paggawa ng ZIP: `python3 tools/build_package.py`. **Isang beses na manual install** ng version 2026.11.29 sa bawat PC, dahil walang updater ang mga lumang version.

- **POS at PNP (ERP commits b1f5d33 at cc9d957, live 2026-11-29):** may row ng status ng PNP draft ng customer sa ibabaw ng Encode button, na pareho ang mga column sa Encoders Hub. May babala kapag nag-Save Transaction bago lumabas ang Reference #, pero puwede pa rin. Sa Registered Clients, bawat NPC row ay may Stage badge, **Tingnan** (mga input na iba sa default) at **Encode** (pila sa PC: "Nakapila sa PC"). **Kinumpirma ni Christian na gumagana (2026-11-29).**

## TPL INSURANCE AUTOMATION (PrimeOne, sinimulan 2026-11-29)
- **Site:** primeone.com.ph (ang primeone.com ay hindi sumasagot). Portal ng ahente: Username + Password ng office, may reCAPTCHA (encoder). Pag-aaral: [`docs/primeone-tpl-flow.md`](docs/primeone-tpl-flow.md).
- **May bayad ang bawat issuance mula sa wallet ng ahente**, kaya laging may kumpirmasyon ng encoder bago mag-submit.
- Dalawang paraan: (1) **batch file** ayon sa template ng PrimeOne (27 column; ERP ang gagawa ng file), o (2) isa-isang issuance sa `/issuance` gamit ang browser automation.
- Kulang sa ERP: ang mga detalye ng sasakyan (Plate, MV File, Chassis, Engine, Make, Model, Year, Body Type, Color, timbang, kapasidad), ng may-ari (address, email, TIN), at ng policy (Coverage 1/3 taon, Authentication Type, LTO Branch, COC/Policy/OR #).
- **Nakita pagkatapos mag-login (2026-11-29):** Renewal ang karaniwang issuance; required ang Plate # at MV File # (sinusuri laban sa LTO: error 604/603 kapag mali). Manual COC lang ang mayroon (63). Kumpleto na ang mga field at dropdown sa `docs/primeone-tpl-flow.md`.
- **Napili (2026-11-29/30): isa-isang issuance gamit ang browser** (PrimeOne TPL encoder). Tapos na ang TPL form sa ERP; tingnan ang mga bahaging "TPL SA ERP" at "PRIMEONE TPL ENCODER" sa ibaba.

## 5. HINIHINTAY
- [ ] Unang totoong TPL encode kasama ang encoder; test print ng OR/Policy/COC; import ng inayos na macro sa Excel. (Buong listahan: docs/session-log-2026-11-28-30.md)
- [ ] I-check kung live na: Encode Runs Now, Mobile No Leading Zero.

## NBI CLEARANCE AUTOMATION (bagong project, sinimulan 2026-11-28)
- **Site:** clearance.nbi.gov.ph (JavaScript app; pag-aaralan gamit ang screenshot). FTJ: firsttimejobseekers.nbi.gov.ph.
- Halos lahat ng customer ay bagong registration.
- Email: may sariling address ang bawat customer sa @primadz.com, at lahat ay pumapasok sa iisang inbox (all.mail@primadz.com, Hostinger). Babasahin ng program ang activation email gamit ang **Hostinger Mail API token** (nasa config.json lang), hindi ang password.
- OTP sa cellphone: checkpoint; ang encoder ang maglalagay ng OTP mula sa customer (sariling number ng customer).
- Bayad sa GCash: encoder ang bahala, gaya sa PNP.
- Plano: pag-aralan ang site → itugma ang mga field sa ERP → ERP: transaction na NBI / NPC+NBI → Smart encoder: bahagi para sa NBI → subok.
- **NBI branch:** San Pablo POS → NBI San Pablo (default). Cabuyao POS → dropdown sa ERP: Sta. Rosa District Office, Calamba (Llanas), V-Mall Sta. Rosa, o "Iba pa (wala sa 3)" → encoder ang pipili sa site.
- **Walang default sa Cabuyao:** ang encoder ang pipili ng NBI branch sa ERP (wala itong paunang napili).
- **Isang Encode lang sa ERP para sa NPC + NBI**, na may dagdag na mga tanong para sa NBI na kailangang sagutan sa ERP.
- **Pinag-aralan ang site (2026-11-28):** tingnan ang [`docs/nbi-flow.md`](docs/nbi-flow.md). Nakita ang unang page at register form; ang profile, appointment at payment ay binasa sa JavaScript ng site (walang login, walang submit).
  - Register: gender, civil status, birth date (3 dropdown), first/middle/last name (**ang JR/III ay isinasama sa First Name**), mobile `09XXXXXXXXX`, email, password, terms, reCAPTCHA (encoder).
  - Daloy: SIGN UP → OTP sa cellphone (checkpoint) → activation link sa email (Mail API) → login → profile → Purpose/Branch/Schedule → bayad (encoder) → Reference # sa `/transactions`.
  - Bagong field kumpara sa PNP (dapat itanong sa ERP): **Father Birth Place, Mother Birth Place, Birth Place, Civil Status, Occupation**; opsyonal ang Nickname/AKA/Identifying Marks.
  - Education: walang "Senior High School Graduate" sa NBI → gagamitin ang `HIGH SCHOOL GRADUATE`.
  - Fee: Multi-purpose (LOCAL) ₱130 + convenience fee ₱30. Minsan may "Handog ng Pangulo" rate na may 5 PM na cutoff ng bayad.
  - Ang Data Privacy na "I AGREE" ay **encoder ang pipindot**, hindi ang program.
- **Cloud environment "ERP automation":** idinagdag sa allowed hosts ang `clearance.nbi.gov.ph`, `alpha-ws.nbi-clearance.io`, `www.google.com`, `www.gstatic.com`, `cdnjs.cloudflare.com`.
- **Unang subok ng registration (2026-11-28, iMac ni Christian, gamit ang sariling detalye):** napunan ang form at tinanggap ng site ang mobile at email (berdeng check), pero **hindi makapasa sa reCAPTCHA sa browser ng program**. **Walang na-submit.** Babala rin ng site: "exceeding reCAPTCHA Enterprise free quota".
  - Susubukan ulit mamaya o bukas: **mag-register sa sariling Chrome** → OTP → activation → saka subukang mag-Sign In sa window ng program para pag-aralan ang profile, appointment at payment.
  - Kapag ganito rin palagi: ang **encoder ang gagawa ng registration sa sariling Chrome** (gaya ng LandBank), at ang program ay para sa mga page pagkatapos ng login.
  - Mga tool sa iMac (`~/Documents/playwright-test/`): `nbi-open.js` (nagbubukas ng Chrome na may hiwalay na profile), `nbi-look.js` (screenshot at listahan ng field; hindi nagki-click), `nbi-click.js` (pumipindot ng button ayon sa text).
- **Trial kasama ang totoong customer (2026-12-02):** nakarating hanggang Reference # (GCash). Detalye: `docs/nbi-flow.md` → "NAKITA SA TRIAL". Mga desisyon ni Christian:
  - Office email (@primadz.com, gaya ng ERP) sa registration; activation email sa catch-all.
  - **Automatic na ang mga popup** (I AGREE, Close sa Advisory/promo/Reminder, Not now sa Update password), pero hindi ang PROFILE PREVIEW (may SUBMIT).
  - Puwedeng pindutin ng program ang **GCash + Proceed**; encoder ang magbabayad sa GCash app.
  - **Hindi na ise-save ang Reference #**; button na **PAID** ang pipindutin ng encoder.
  - ERP: pagpili ng **NPC** o **NPC + NBI** sa Encode (dagdag na tanong para sa NBI; tingnan ang listahan sa docs).
  - **Address at mga Birth Place sa NBI:** walang comma at special character, `Ñ` → `N`, `-` → space. Birth Place = City/Municipality Province. Father/Mother/Spouse Name = buong pangalan (First Middle Surname); bagong input sa ERP ang Father/Mother/Spouse Birth Place.
  - **Dropdown sa NBI:** Complexion laging `FAIR`; Education at Religion ayon sa napili sa ERP form (NPC), itinutugma sa NBI; Widow → `WIDOW` (lalaki man); Occupation = **bagong text input sa ERP para sa NBI**. Pangalan: `FIRST MIDDLE SURNAME`, walang comma.
  - **Babaeng may asawa (o dating may asawa) sa NBI register:** may "Apelyido ng dalaga" + "Husband's Surname". Mula sa ERP: Middle Name → Apelyido ng dalaga, Surname → Husband's Surname, at **bagong input "Gitnang apelyido noong pagkadalaga"** → Middle Name ng NBI.
  - **NBI branch:** San Pablo POS → `SAN PABLO LAGUNA`; Cabuyao POS → Victory Mall (Sta. Rosa), `LIANAS CALAMBA` o Sta. Rosa District Office (pinapalitan ang "Iba pa").
  - reCAPTCHA: pumasa sa **naka-install na Chrome** (`channel="chrome"`). Login ay nasa sessionStorage: iisang tab hanggang matapos.
- **NBI module (2026-12-02, 2026.12.2.2):** `nbi_encoder.py` + ERP (Encode for: NPC / NPC + NBI, mga bagong input, NBI status at PAID sa PNP Auto Encoder at sa pila ng POS). Kinukuha lang ang NBI kapag tapos na ang PNP ng client sa parehong PC. Detalye: `docs/nbi-flow.md` → "NBI MODULE".
- Susunod: gumawa ng isang **totoong account kasama ang encoder** (sariling number ng customer o staff) para makita ang branch list, calendar, Type of ID at Reference #. Hihinto bago magbayad. Pagkatapos: idagdag sa ERP ang mga bagong tanong para sa NBI.

## 6. MGA IDEYA (hindi pa sinisimulan)
- **QR sa San Pablo**: rekomendado ang "i-paste ang screenshot ng QR sa ERP". Mga tanong pa: laging San Pablo ba o depende sa branch ng customer? Lahat ba ng naka-login o encoder/cashier lang? Kailangan ba ng button na "BAYAD NA"?
- **2 ERP + 2 automation sa iisang PC**: kaya, gamit ang magkaibang ERP account, `runner_id` at folder.
- **"100% tama"** (Yugto 1→4):
  1. Basahin ulit ang profile pagkatapos mag-save + tsek sa Reference #
  2. Pa-confirm sa customer bago mag-Encode + mas mahigpit na tsek
  3. Screenshot bilang patunay + report ng mali
  4. Araw-araw na tsek sa site

## TPL SA ERP: PrimeOne details, Encode queue at print na galing sa Excel (2026-11-29)
- **Pinagmulan:** `TPL - PRIMADZ EDITED 2.xlsm`. Pagsusuri: `docs/tpl-excel-analysis.md`. Hindi binago ang Excel.
- **FALSE sa Excel:** ang OR-Print D12/D14/D16 ay nested IF na may 0/650/950/1250/1800 lang; walang 350, kaya FALSE. Sa ERP: talaan ng breakdown (TPL Rates > OR Breakdown); blangko ang linya kapag wala pa. Ang premium ng office ay **300, 350, 500 at 600** (sabi ng may-ari, 2026-11-29). Ang hati nila ay sumusunod sa hati ng ₱950 sa Excel: 12% VAT, 70.40 sa D17, at ang natitira ay hinati na parang 950 (D12 64.0%, D14 16.8%, D16 19.1%). Napapalitan sa TPL Rates > OR Breakdown.
- **POS (TPL POS and Database):** may "PrimeOne at Print Details" (Renewal/New, Plate, MV File, Engine, Chassis, Make, Model, Year, Body Type, Color, Unladen Weight, Capacity, Vehicle Type, LTO MV Type, LTO Branch, Address, Email, TIN, Inception, COC/Policy/OR #, Verification Code, Prepared/Referred By). Puwedeng mag-save ng bayad kahit kulang; kinukumpleto sa **Details** sa table.
- **Encode queue:** button na **Encode** sa bawat row (hindi papayag kapag kulang ang required ng PrimeOne). **Isa-isa lang** ang ibinibigay sa runner dahil isang PC lang ang puwedeng naka-open sa PrimeOne. Ang naiwang ENCODING na walang update nang 30 minuto ay ibinibigay ulit.
  - Runner API (parehong token ng PNP runner): `GET /api/tpl-runner/queue`, `POST /api/tpl-runner/claim {runnerId}` (sagot: `item` o `busy`), `POST /api/tpl-runner/result {id, runnerId, status: DONE|ERROR|QUEUED, remarks, cocNo, authCode, policyNo, orNo}`.
  - Nasa `encode` ng TPL record ang status; sa merge, ang mas bagong `encode.updatedAt` ang nananalo para hindi mabura ng lumang browser ang update ng runner.
  - Kapag naging **Tapos** habang bukas ang TPL page, kusang bubukas ang print window.
- **Print:** OR, Policy, COC at COC bagong form, kapareho ng Excel (A4). May "Usog (mm)" kada PC.
- **Hindi pa tapos:** ang PrimeOne module ng Smart Encoder (gagamit ng API sa itaas). Hindi kailanman magsa-submit nang kusa: ang encoder ang pipindot ng Submit dahil may bayad sa wallet.

## PRIMEONE TPL ENCODER (2026-11-30, bersyon 2026.11.30.1)
- Hiwalay na program sa parehong package: `primeone_encoder.py` (run-primeone.bat / run-primeone.command). Kasama sa auto-update.
- Kinukuha ang TPL sa ERP (`/api/tpl-runner/claim`), isa-isa. Username/password ng PrimeOne: nasa `config.json` lang ng PC (`primeone_username`, `primeone_password`). Login: pinupunan ng program; reCAPTCHA at Login ay sa encoder. Profile ng browser: `primeone-profile/` (hindi isinasama sa update o GitHub).
- Pinupunan ang form ayon sa **eksaktong label** ng PrimeOne (nasuri sa totoong form gamit ang pekeng data at Cancel). Plate # at MV File # ay "Create". Nilalaktawan ang field na itinatago ng PrimeOne (hal. Make/Model/Year/Body sa motor at tricycle na Renewal). Pagkatapos punan, ikinukumpara ang form sa ERP.
- **HINDI pumipindot ng Submit** (may test). Ang encoder ang nagsa-Submit at pumipindot ng TAPOS NA.
- Pagkatapos: hinihintay ang AUTH CODE sa listahan ng Issuance (hanggang 3 minuto) at ipinapasa sa ERP. Kapag may notice na **Error 604** (walang MV File No. sa LTO) o **603** (classification), pulang panel sa encoder at **Error** sa ERP na may paliwanag.
- ERP: dropdown na ng PrimeOne ang Vehicle Type, LTO MV Type (depende sa Vehicle Type) at Body Type; ang contact number ay 11 digits na nagsisimula sa 09.
- Hindi pa nasusubukan: ang pagpili ng totoong COC at ang Submit (gagawin sa unang totoong customer, kasama ang encoder).

## PRIMEONE SA BAWAT PC, KASAMA SA RUN.BAT (2026-12-19, bersyon 2026.12.5.17)
- **Problema:** walang PC na nagpapatakbo ng PrimeOne (zero `/api/tpl-runner/claim` sa ERP logs). Bumubukas lang ito kapag "y" ang sagot sa isang beses na tanong (default N) o kapag binuksan ang run-primeone.bat.
- **Desisyon ni Ian:** puwede sa lahat ng PC (nag-uusap ang mga encoder kung sino ang magla-login sa PrimeOne), at isama sa run.bat.
- **Ayos:** `primeone_encoder.start_in_background()` ay tumatakbo bilang thread sa loob ng Smart Encoder (gaya ng NBI), runner ID = `<PC ID>-TPL`. Walang tanong; `"primeone_off": true` para patayin. Ang lumang `run_primeone` ay hindi na ginagamit. STOP sa panel = Error sa ERP para sa TPL na iyon (hindi ibinabalik sa pila, para hindi kunin ulit agad). Hindi isinasara ang program habang may TPL na ine-encode (BUSY).
- **ERP (kasabay):** ang Encode ay may `targetRunnerId` (PC ID ng ERP window, galing sa Smart Encoder) at sa PrimeOne ng PC na iyon lang mapupunta; walang target = kahit anong PC. Bawat PC ay tig-isang TPL sa isang pagkakataon (wala nang `busy` sa claim). May "PrimeOne encoder on this PC: running / not running" sa TPL page.
- Test: `tests/test_primeone_inline.py`.

## AYOS: Edit + I-approve sa Encoders Hub (2026-12-01, bersyon 2026.12.1.1)
- **Bug:** pagkatapos ng Error, in-Edit at in-approve ulit sa Encoders Hub > PNP Auto Encoder, pero hindi tumakbo ang automation hangga't hindi nire-restart ang Smart Encoder.
- **Sanhi:** tinatandaan ng program ang mga applicant na na-proseso na sa session (para hindi umikot sa error), gamit ang ID lang. Kaya nilalaktawan ang parehong applicant kahit in-approve ulit.
- **Ayos:** kasama na ang oras ng approval sa tinatandaan (`handled_key`). Ang bagong approval ay ipoproseso ulit; ang parehong approval ay nilalaktawan pa rin. Walang binago sa ERP (tama ang Edit at approve sa server). Test: `tests/test_reapprove.py`.

## POS AT PNP: walang Reference #, pila ng babayaran (2026-12-01, bersyon 2026.12.1.2)
- Desisyon ni Christian: hindi na kailangan sa ERP ang **Reference # at Appointment**. Inalis sa Encoders Hub > PNP Auto Encoder, sa POS at sa Registered Clients.
- **Smart Encoder:** sa TAPOS NA (pati TAPOS NA mano-mano), itinatala na lang na tapos (stage APPOINTMENT_SAVED, "Tapos na"); hindi na binabasa ang Transaction History, kaya mas mabilis lumipat sa susunod.
- **POS:** pagka-Encode, nalilinis agad ang form para sa susunod na customer. Ang in-encode ay lumilipat sa **pila ng babayaran** sa Counter Payment (sa ibabaw ng Cash/GCash), may live na status.
  - **Bayad / I-save:** ibinabalik sa form ang customer (itinatabi muna ang tina-type na bagong customer), binubuksan ang kumpirmasyon, itinatala ang transaction at ini-link sa PNP draft, tapos ibinabalik ang naitabing form. Kapag Cancel, nananatili sa pila.
  - Nawawala sa pila kapag bayad na at tapos na sa PC. Naka-save sa browser ng POS (inaalis pagkalipas ng 2 araw). Ang "×" ay nag-aalis lang sa listahan, hindi sa PNP record.

## MAY RECORD NA SA PNP: laging may pause bago i-save (2026-12-01, bersyon 2026.12.1.3)
- Kapag registered na ang applicant sa pnpclearance.ph: ina-update ang profile gamit ang bagong detalye galing ERP, tapos **laging may pause** ("May record na — in-update, suriin bago i-save") kahit naka-off ang `profile_checkpoint` sa PC. Ang encoder ang pipindot ng **I-SAVE ANG PROFILE**; pagkatapos, tuloy-tuloy na hanggang sa pagpili ng schedule (pause ng encoder).
- Kapag may field na hindi mapalitan ng program, **ipinapakita ito sa pause** (pula) sa halip na mag-Error at huminto. Puwedeng itama ng encoder sa site bago mag-I-SAVE, o pindutin ang MAY MALI.
- Bagong applicant: walang pagbabago (may pause lang kung naka-on ang `profile_checkpoint`). Test: `tests/test_record_pause.py`.

## PRIMEONE: walang automatic na login (2026-12-01, bersyon 2026.12.1.4)
- Desisyon ni Christian: **ang encoder na ang magta-type ng username at password** ng PrimeOne. Hindi na ito itinatanong o sine-save ng program; binubura ang dating `primeone_username` at `primeone_password` sa `config.json` sa susunod na takbo.
- Naaalala pa rin ng browser (`primeone-profile/`) ang login, kaya kadalasan isang beses lang mag-login.
- Inuuna na rin ang naka-install na Google Chrome o Edge (hindi ang Chromium ng Playwright), dahil mas mahirap na reCAPTCHA ang ibinibigay ng Google sa Chromium.

## PNP: alternate email at address na hindi mapili (2026-12-01, bersyon 2026.12.1.5)
- **Alternate email ng office:** pareho sa regular pero buo ang birth year (`delacruz.j95@primadz.com` → `delacruz.j1995@primadz.com`). Ginagamit ito dati kapag mali ang spelling ng lumang account sa pnpclearance.ph.
  - **Automation:** inuuna ang alternate email. Kapag may account doon, iyon ang ina-update (nakasulat sa remarks); kapag wala, ang regular (registered → update; wala → bagong account). Test: `tests/test_alt_email.py`.
  - **ERP:** sa kumpirmasyon ng Encode (POS, Registered Clients, Encoders Hub), may "May record na sa PNP na mali ang spelling? Gumamit ng alternative email" na may mungkahing email (buong taon). Ang napili ang ie-encode bilang bagong account; sa POS, nase-save ito sa `alternativeEmail` ng transaction.
- **Address / Birth Place na hindi mapili ng program:** hindi na Error. Pause na "Piliin sa site ang address / birth place"; ang encoder ang pipili sa site at pipindot ng I-SAVE. Pagkatapos, ipinapadala ng program sa ERP ang napili (`POST /api/pnp-runner/profile-correction`: province, city, barangay, birthPlace lang; ang runner lang na may hawak ng record; hindi binabago ang approval). Test: `tests/test_address_fix.py`, `src/server/pnpProfileCorrection.test.ts`.
- **May record na:** in-update ang profile sa site gamit ang detalye galing ERP, at laging may pause bago I-SAVE (mula 2026.12.1.3).

## Encode na napunta sa ibang PC (2026-12-01)
- **Problema:** ang Encode sa PC ni Jerson ay lumabas sa PC ni Melisa.
- **Sanhi:** may patakaran ang ERP na kapag walang heartbeat ang napiling PC nang mahigit 2 minuto, puwede nang kunin ng ibang PC sa parehong branch. Nagpapadala lang ng heartbeat ang program habang naghihintay, kaya puwedeng magmukhang offline ang PC habang abala sa isang applicant.
- **Ayos:** (1) ERP: ang PC lang na pinili ang puwedeng kumuha; wala nang awtomatikong paglipat (kung offline ang PC, maghihintay; i-Encode ulit at pumili ng ibang PC kung kailangan). (2) Smart Encoder 2026.12.1.5: nagpapadala ng heartbeat bawat 30s sa hiwalay na thread, kahit abala.

## Sabay-sabay na encode at English na button (2026-12-01, bersyon 2026.12.1.6)
- **Sabay-sabay na Chromium window:** kapag maraming nakapila para sa isang PC, isang window bawat applicant (hanggang `max_parallel`, default 3; 1 = isa-isa). Bawat window ay may sariling thread, Playwright at Encoder; habang naka-pause ang isa (schedule/bayad), tuloy ang iba.
  - ERP: ang claim ay may `excludeIds` (ang mga bukas na sa PC), para iba-ibang applicant ang bawat window. Test: `src/server/pnpClaimExclude.test.ts`.
  - STOP / STOP ALL sa isang window ay humihinto sa lahat (`STOP_EVENT`); ang pagsara ng isang window ay para lang sa applicant na iyon. Thread-safe ang log. Test: `tests/test_parallel.py` (2 window na sabay na naka-pause, parehong natapos).
  - Hindi sabay-sabay ang PrimeOne (isang session lang ang puwede).
- **English na button:** Chromium panel (DONE, DONE (manual), RETRY, NEXT APPLICANT, STOP ALL, SAVE PROFILE, WRONG DATA (don't save), OPEN IN MY CHROME, COPY EMAIL/PASSWORD, PAYMENT DONE, SKIP (pay later), CONTINUE, CANCEL, REJECT (skip); PrimeOne: DONE (I submitted), BACK TO QUEUE, ERROR (send to ERP), OK (NEXT)) at ERP (Pay / Save, ✓ Paid, Approve, Undo, Remove lock, Delete, View, Close, Cancel, Confirm & Encode, Retry Encode, Refresh, Download for Windows/Mac, Print, Save row, Remove, Stop, Encode again).
- **RE-ENCODE (new account):** sa pause ng profile ng may record na, may input box (may mungkahing alternate email) at button na RE-ENCODE (new account). Gagawa ng bagong account sa pnpclearance.ph gamit ang parehong details galing ERP (kapag may account na pala sa email na iyon, iyon ang ia-update), ise-save ang email sa ERP (`/api/pnp-runner/profile-correction` na may `email`), at tuloy hanggang sa schedule. Test: `tests/test_reencode.py`.

## Isang pindot at app na may logo (2026-12-01, bersyon 2026.12.1.7)
- **"Smart Encoder" sa Desktop** na may logo ng Primadz (galing sa `public/assets/aistudio/Logo_Icon` ng ERP; 192×161 lang, kaya bahagyang malabo sa malaking icon ng Mac; palitan ang `assets/primadz-logo.png` at patakbuhin ang `tools/make_icons.py` kapag may mas malaking logo). Windows: shortcut sa run.bat; Mac: `Smart Encoder.app` na nagbubukas ng run.command sa Terminal. Ginagawa ito ng install at ng program mismo (lokal, kaya walang babala ng Windows/Mac; sa Mac ay inaalis din ang quarantine ng sariling folder).
- **PNP + PrimeOne sa isang pindot:** `run_primeone` sa config (isang beses itatanong). Kapag true, bubukas ang PrimeOne sa hiwalay na window. Isang PrimeOne window lang bawat PC (`primeone.lock`, ina-update bawat 30s). Mananatili ang run-primeone.bat para sa PC na PrimeOne lang.
- **Icon ng Chromium:** hindi mapapalitan (icon iyon ng browser mismo). Sa halip, nasa header ng asul na panel ang logo ng Primadz.
- Test: `tests/test_launcher.py` (Mac .app, isang PrimeOne window). Hindi pa nasusubukan sa totoong Windows (shortcut gamit ang PowerShell).

## PrimeOne: bubukas lang kapag may Encode (2026-12-01, bersyon 2026.12.1.8)
- Walang browser habang naghihintay ang PrimeOne program. Kapag pinindot ang Encode sa ERP (TPL POS and Database), saka bubukas ang PrimeOne at diretso sa automation (login ng encoder kung kailangan). Isinasara kapag wala nang nakapila nang 60s; bubukas ulit sa susunod na Encode.
- Kapag isinara ng encoder ang browser bago matapos: Error sa ERP ("i-Encode ulit"), hindi na uulit nang kusa; tuloy ang program. STOP sa panel: hinto ang program, ibinabalik sa pila ang client.
- Test: `tests/test_primeone_ondemand.py`.

## Shortcut sa Windows: mas matibay (2026-12-02, bersyon 2026.12.2.1)
- Sa isang PC, inabot ng mahigit 30s ang PowerShell kaya hindi nagawa ang "Smart Encoder" sa Desktop. Ngayon: VBScript (cscript) muna, PowerShell kapag pumalya; ginagawa sa likod (hindi na pinapatagal ang pagbukas). Kapag pumalya pa rin: may mano-manong hakbang sa mensahe (run.bat > Send to > Desktop; Change Icon > assets\icon.ico), at hindi na susubukan ulit sa parehong bersyon (`launcher.failed`).

- **2026-12-02 (Christian):** Sa terminal ng Smart Encoder, hindi na itinatanong ang ERP username: kinukuha ang account na naka-login sa ERP window (kaliwa), at sinusundan kapag nagpalit ng naka-login. Kapag naka-set ang `"erp_username"` sa config.json, iyon pa rin ang gamit. (2026.12.2.9)
- **2026-12-02:** PNP "Registration failed. Email already exists." (lumabas sa totoong encode; huminto ang automation): OK → Sign In ulit (40s) → kapag nakapasok, gaya ng may record na (pause bago SAVE PROFILE); kapag hindi, pause na "May account na ang email" na may **RE-ENCODE (new account)** (alternate email) o mano-manong Sign In ng encoder (kusang tutuloy). (2026.12.2.10)
- **2026-12-02 (Christian):** PNP, may account na ang email pero "Invalid email or password": **Forgot Password** gamit ang email galing ERP → webmail.hostinger.com bilang **all.mail@primadz.com** (office password) → hanapin ang Forgot Password email ng applicant, **suriin ang email at pangalan** kung tugma sa ERP → **Click here to change your password** → **office password** → login ulit. Ginagawa ito pagkatapos ng "Email already exists" (sigurado nang may account; normal ding "Invalid" ang bagong client). Kapag pumalya: ang dating pause na may RE-ENCODE. Hanggang 3 reset lang kada araw ang site. (2026.12.2.11, `webmail.py`)
- **2026-12-02 (Christian):** Sa Smart Encoder, **laging** may alternate email input at **RE-ENCODE (new account)** sa pause bago SAVE PROFILE (dati: kapag may record lang). Ang RE-ENCODE ay bagong account + buong data ng client galing ERP; naka-save sa ERP ang email. (2026.12.2.12)
- **2026-12-02:** Bug: "online pero offline sa ERP" at "nalipat ng computer ang Encode". Sanhi: ang PC ID ay galing sa `runner_id`, o sa **pangalan ng encoder**, o **random tuwing bubuksan**. Kaya nagbabago ang ID, o dalawang PC ang may parehong ID. Ayos (2026.12.2.13):
  - Ang PC ID ay ang **pangalan ng computer** (naka-save sa config.json) kapag walang `runner_id`.
  - May **machine.id** bawat computer; ang ERP ay nagbababala (conflict) kapag may ibang computer na online na may parehong PC ID, at kusang lumilipat ang bagong bukas sa `PCID-COMPUTER`.
  - Inilalagay ng Smart Encoder sa ERP window ang **"PC na ito"** (localStorage), at sinusundan ito ng POS.
  - Ang PC na walang branch sa config ay online na sa lahat ng POS.
- **2026-12-02 (Christian):** Ang account sa terminal ay **laging ang naka-login sa ERP window** (hindi na ang `erp_username`/`encoder_name` sa config.json; ginagamit lang ang mga iyon kapag hindi mabuksan ang ERP window). Inayos din ang takbo ng terminal: hindi na kumukuha ng applicant bago mag-login sa ERP window, at hindi na "ERP" ang pangalang ipinapadala habang naghihintay. (2026.12.2.15)
- **2026-12-19 (Ian):** Laging "Changes detected" sa ERP kahit walang nagbago sa website. Sanhi: ang bawat HTTP error ay iniuulat (webmail.hostinger.com laging 403 dahil hinaharang ang automatic na pag-check; pnpclearance.ph 500 nang saglit ng 6:02 AM). Ayos (2026.12.5.16, `site_watch.py`): retry ng mga page na palya pagkalipas ng 2 min at 10 min, iuulat lang kapag palya pa rin; `blocked_ok: [403]` sa webmail = hindi problema; nababasa ang HTTP status kahit walang laman ang error page. Sa ERP: hiwalay na banner ang "could not be opened" (site down) at "Changes detected"; ang lumang ulat ng webmail 403 ay hindi na ipinapakita.
- **2026-12-22 (Ian):** QR auto-encode: 3 customer na sabay bawat PC (dating 1). Bagong config na `background_parallel` (default 3, 0-5; 0 = off). Ang lumang `background_slots` ay hindi na sinusunod (isinulat itong 1 ng setup), maliban sa 0. Hiwalay na browser bawat customer, 10s ang pagitan ng pagbukas; ang PC na kumuha ang may hawak ng customer. (2026.12.5.18)
- **2026-12-22 (Ian):** QR auto-encode: kapag may PNP account na at iba ang password, ang background na rin ang nagre-reset (Forgot Password) at tuloy sa SAVE PROFILE nang walang pause. Bantay: `same_person` (pangalan at birth date na naka-lock sa profile page) bago baguhin ang lumang account; hindi binubura ang lumang laman na blangko sa ERP; isa-isang reset bawat PC. (2026.12.5.19)
- **2026-12-23 (Ian):** (1) Nabubura ang barangay sa profile: kinukuha ng site ang City/Barangay sa server (`/showCity`, `/showBarangay`), at kapag huling dumating ang listahan ay nawawala ang napili na. Ayos: `fill_address` hinihintay na tumigil ang mga listahan bago at pagkatapos pumili, hanggang 3 ulit. (2) Kapag ang SAVE PROFILE ng site mismo ang pinindot ng encoder sa pause, tuloy na (dati: "Hindi makita ang button: SAVE PROFILE"). (3) `start_minimized` (default true): naka-minimize sa taskbar ang PNP window at kumukurap nang pula (`taskbar_alert.py`) kapag kailangan ang encoder. Ang NBI ay hindi naka-minimize: laging binabantayan dahil sa CAPTCHA. (2026.12.5.20)
- **2026-12-23 (Ian):** Isang login para sa ERP at Smart Encoder. `erp_link.py` ay nakikinig sa computer na ito lang (127.0.0.1:47813) at ang ERP lang ang sinasagot: sinasabi ng ERP (kahit sa karaniwang Chrome) kung sino ang naka-login, at ibinabalik ang PC ID, kaya ang Auto Encode ay sa computer na kinauupuan ng staff. Ang huling nag-login ang sinusunod; kapag nag-logout, natatanggal ang account sa PC (dati: naiiwan). Ang client na nakuha na ng isang PC ay hindi lumilipat. (2026.12.5.21)
- **2026-12-23 (Ian):** Ang STOP sa isang window ay para sa client na iyon lang (dati: humihinto ang lahat at ang buong program). Ang button ay **STOP THIS CLIENT**; Error ang itinatala sa ERP ("Press Encode to try again") para hindi ito paulit-ulit na makuha at hindi maharangan ang ibang nakapila. Ganoon din kapag isinara ang window. Kapag Appointment Saved na, hindi ibinabalik sa Error. Para ihinto ang lahat: Quit Smart Encoder o Ctrl+C. (2026.12.5.22)
- **2026-12-24 (Ian):** Binago ang 2026-12-18: ang Customer QR ay kusang nagsisimula pa rin pagka-send, pero NAGPA-PAUSE bago ang SAVE PROFILE para masuri ng encoder, at hindi nagsasara pagka-save (tuloy sa schedule at bayad sa parehong window). `make_qr()` = karaniwang encode na laging naka-minimize sa pwesto ng background; ginagamit kapag sinagot ng ERP ang claim ng `staffCheck`. Ang result na may `staffChecked` ang nagsasabi sa ERP na na-verify na ito ng encoder. Naiwan ang `make_background()` para lang sa lumang ERP. (2026.12.5.24)
- **2026-12-26 (Ian):** Bumagal ang pagbukas. Sanhi: 7 magkakasunod na tawag sa ERP bago buksan ang ERP window (bawat tawag ay hiwalay na koneksyon), at 15 segundong paghihintay kapag binuksan ulit habang nasa login. Ayos: bubukas agad ang ERP window at sa likod ginagawa ang mga tawag (`start_erp_side`); hinihintay pa rin ang session-start bago mag-encode; nagsasara agad ang luma kahit nasa login; iisang SSL context. Test: `tests/test_start_speed.py`. (2026.12.5.27)
- **2026-12-26 (Ian):** "Mabagal ang ERP" 3-21s at mga timeout sa PC ni Melisa (naka-Ethernet) habang 1-2 ms ang sagot ng server. Sanhi: mga 1 sa 3 bagong koneksyon papunta sa server/CDN ng ERP ang nawawalan ng packet, at bagong koneksyon ang bawat tawag ng program. Ayos: isang bukas na koneksyon bawat thread (`_erp_connection`, hanggang 50s na walang gamit). Hindi inuulit ang pumalyang tawag dahil baka natanggap na ng ERP ang claim. Sukat sa PC na iyon, 60 tawag: 20 ang lampas 1s sa bagong koneksyon, 0 sa iisang koneksyon. Test: `tests/test_erp_connection.py`. (2026.12.5.27)
- **2026-12-26 (Ian):** "hindi nakaminimize" pagkatapos ng 5.27: ang ERP window ay lumalabas agad pero ang terminal ay naiiwang bukas hanggang matapos ang mga tawag sa ERP at ang login. Ayos: itinatago na ang terminal bago buksan ang ERP window (`hide_terminal`), at ibinabalik ito saan man matapos ang program. Hindi nagbago ang `start_minimized` ng PNP window. (2026.12.5.28)
- **2026-12-26 (Ian):** "sa ibang computer ay nagloading na lang, di nagtutuloy". Sa litrato ng PC ni Karen, tapos na ang pagbukas pero naputol ang pag-download ng update (WinError 10054). Mga bahaging puwedeng tumigil sa pagbukas at ang ayos: (1) update: inuulit hanggang 3 beses kapag naputol at hanggang 60s lang ang kabuuan (`fetch_update`); (2) ERP window: hindi na hinihintay matapos ang page at hindi na iniiwan ang window kapag nag-timeout; `ErpWindowWatch` ang nagre-reload kapag naiwang naglo-load (25s, humahaba hanggang 120s); (3) pag-install ng pystray: sa likod na, dahil mula 5.28 ay nauuna ito sa ERP window at puwedeng umabot ng 5 minuto. Test: `tests/test_start_hang.py`. (2026.12.5.29)
- **2026-12-26 (Ian):** Hindi makuha ng mga PC ang update kapag mahina ang internet (WinError 10054, read timed out). Ang 3/4 ng ZIP ng Windows ay `icon.icns` na Mac lang ang gumagamit. Inalis ito sa Windows package: 798 KB -> 189 KB (1.09 MB -> 0.26 MB ang sagot ng ERP). Pareho pa rin ang bersyon dahil walang nabago sa program; gumagana ang maliit na ZIP sa lumang 5.27 at 5.28.
- **2026-12-26 (Ian):** "kelangan ba laging nagbabantay ang smart encoder?" Pinagsama ang mga tanong habang walang ginagawa: ang heartbeat (bawat 3s) ang nagsasabi kung may naghihintay sa PNP, QR, NBI o PrimeOne (`work_hint.py`, `work` sa sagot ng ERP), at saka lang nagke-claim. Hindi pinagsama ang mga claim mismo: kapag nawala ang sagot ng tanong na ito, walang client na maiiwang naka-lock, at pareho pa rin ang mga patakaran kung aling PC ang makakakuha. Kapag luma ang ERP o mahigit 25s nang walang sagot, bawat pila ay nagtatanong gaya ng dati; may dagdag na tanong bawat 60s kahit sinabing wala. Sukat sa pekeng ERP: 90 -> 20 tanong bawat minuto bawat PC. Test: `tests/test_one_question.py`. (2026.12.5.30)
