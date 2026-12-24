PNP CLEARANCE SMART ENCODER (pnpclearance.ph) — WINDOWS
=======================================================

Ano ito
-------
Program na kumukuha ng PNP Police Clearance applicant mula sa ERP (erp.primadz.com) at
ine-encode sa pnpclearance.ph:
  1. Registration (o Login kung registered na)   2. Profile   3. Purpose at Police Station
Pagkatapos, ang ENCODER na ang bahala sa schedule at bayad. Ibinabalik ng program sa ERP
ang status (hal. Tapos na o Error).

Hindi kailanman nagbabayad ang program, at hindi nito sinasagutan ang CAPTCHA.


ISANG BESES NA INSTALL (bawat PC)
---------------------------------
1. I-install ang Python 3.11 o mas bago: https://www.python.org/downloads/windows/
   Sa installer, i-check ang "Add python.exe to PATH".
2. I-download ang package: ERP > Operations > Automation Updates > "Download for Windows".
   I-extract (hal. sa C:\PNP-Encoder).
3. I-double-click ang install.bat. Hintaying matapos (dina-download ang Chromium).

Libre ang lahat: Python, Playwright at Chromium.


UNANG TAKBO
-----------
Sa unang pag-double-click ng run.bat, itatanong ng program:
  1. PNP_RUNNER_TOKEN   (i-paste; galing sa admin. Huwag ilagay sa group chat.)
  2. Branch ng PC       (1 = San Pablo, 2 = Cabuyao, Enter = lahat)
  3. Pangalan ng PC     (hal. SP-PC1)
  4. ERP username       (Enter = itanong tuwing bubuksan)
Gagawin nito ang config.json. Ang universal password ng PNP accounts ng office ay nasa
program na; hindi na ito itinatanong.


"SMART ENCODER" SA DESKTOP
-------------------------
Pagkatapos ng install (o sa unang takbo ng bagong version), may "Smart Encoder" na sa Desktop na may
logo ng Primadz. I-double-click ito sa halip na ang run.bat. Ginagawa ito mismo ng program sa PC, kaya
walang babala ng Windows. Kasama na rin ang PrimeOne (TPL) sa iisang program na ito sa BAWAT PC:
walang hiwalay na window at walang tanong. Bubukas lang ang PrimeOne browser kapag may Encode ng TPL
na pinindot sa ERP ng PC na ito. (Para patayin sa isang PC: sa config.json, "primeone_off": true.)


ARAW-ARAW NA PAGGAMIT
---------------------
1. I-double-click ang run.bat. Ilagay ang ERP username ng naka-duty kung itatanong.
   Lalabas sa itaas ang "PNP Smart Encoder bersyon ...".
2. Sa POS ng ERP: punan ang "PNP Clearance Details" ng customer at pindutin ang Encode
   (o ang Encode sa Registered Clients). Piliin ang PC na ito.
3. Kusang tatakbo ang automation sa PC na ito. Sa kanan ng browser ay may asul na PANEL.
4. Sa schedule, HIHINTO ang program ("NAKA-PAUSE ANG AUTOMATION"). Ang encoder na ang:
     - pipili ng schedule (asul na AM/PM), Next > Next > SAVE APPOINTMENT > Save
     - magbabayad (GCash o LandBank)
   Pagkatapos, pindutin ang DONE sa panel. Titingnan muna ng program ang Transaction History sa
   pnpclearance.ph: kapag may appointment na, itatala sa ERP na tapos na (kasama ang Reference # at
   petsa) at lilipat sa susunod na applicant. Kapag WALA pang appointment, hindi ito itatala (hindi
   magiging "QR Ready" sa ERP); may pulang paalala, at pindutin ulit ang DONE pagka-save ng appointment.
5. Sa POS: pagka-Encode, nalilinis agad ang form para sa susunod na customer. Ang in-encode ay
   nasa "pila ng babayaran" sa ibabaw ng Cash/GCash; pindutin ang Pay / Save kapag nagbayad.


ISANG LOGIN SA ERP AT SMART ENCODER
-----------------------------------
Kung sino ang naka-login sa ERP sa computer na ito, siya rin ang account ng Smart Encoder, kahit sa karaniwang
Google Chrome naka-login (mula 2026.12.5.21). Sa unang Auto Encode, magtatanong ang Chrome kung papayagan ang ERP na
kumonekta sa device na ito: pindutin ang ALLOW (isang beses lang). Doon sa computer na iyon tatakbo ang encode.


SABAY-SABAY NA ENCODE
--------------------
Kapag maraming nakapila para sa PC na ito, magbubukas ang program ng HIWALAY na Chromium window para
sa bawat isa (hanggang 3; config: "max_parallel"). Habang naka-pause ang isa (hal. schedule o bayad),
tuloy ang iba. Tingnan ang pangalan/email sa asul na panel ng bawat window.
  - Ang STOP THIS CLIENT, error, o pagsara ng isang window ay para sa client na iyon lang; tuloy ang iba.
    Error ang lalabas sa ERP; i-Encode ulit para ituloy. Para ihinto ang LAHAT: Quit Smart Encoder o Ctrl+C.
  - "max_parallel": 1 = isa-isa (dating takbo).


CUSTOMER QR (KUSANG NAGSISIMULA, MAY PAUSE)
-------------------------------------------
Pagka-send ng customer sa Clearance QR form (PNP lang, hindi NBI), kusang nagbubukas ang isang NAKA-MINIMIZE na window
(hanggang 3 customer na sabay). Gumagawa ito ng PNP account gamit ang office email at pinupunan ang profile.
Mula 2026.12.5.24:
  - HUMIHINTO ito BAGO ang SAVE PROFILE at kumukurap nang pula sa taskbar. Buksan, suriin, at pindutin ang SAVE PROFILE.
  - Hindi na ito nagsasara pagka-save: hihinto ulit sa pagpili ng schedule, tapos payment, gaya ng walk-in.
  - Pagka-SAVE PROFILE, lalabas ang customer sa Encoders Queue and Payment ng ERP.
  - Tumatakbo kahit busy ang 3 window ng walk-in; hindi ito binibilang na "busy" sa POS. Ang naka-pause ay kumukuha ng
    isa sa 3 pwesto; kapag puno, sa ibang bukas na PC ng parehong branch mapupunta ang susunod, o maghihintay ito.
  - ON/OFF, oras at limit bawat araw: ERP > Encoders Hub > QR Customers > Auto-encode settings.
  - May PNP account na: kapag iba ang password, kusang nire-reset sa password ng office (Forgot Password >
    online@primadz.com). Kapag hindi tugma ang pangalan o birth date, may pulang babala sa pause. Hindi binubura ang
    lumang detalye na blangko sa ERP.
  - Hiwalay na browser bawat customer; 10 segundo ang pagitan ng pagbukas ng bawat isa.
  - "background_parallel": 3 = ilang sabay (0 hanggang 5). 0 = huwag gamitin sa PC na ito; babaan kapag
    bumabagal ang PC. (Ang lumang "background_slots" ay hindi na gamit, maliban sa 0 = off.)


UMAGANG PAGSUSURI NG MGA WEBSITE
--------------------------------
Mula 2026.12.5.16: kapag hindi mabuksan ang isang website (hal. HTTP 500), susubukan ulit pagkalipas ng
2 minuto at 10 minuto pa. Iuulat lang sa ERP bilang "could not be opened" (hiwalay sa "Changes detected")
kapag palya pa rin sa 3 subok. Ang Hostinger Webmail na HTTP 403 (hinaharang ang automatic na pag-check)
ay hindi na iniuulat.


KAPAG MAY ERROR
---------------
Hindi isinasara ang browser. Lalabas ang panel na may eksaktong error at apat na button:
  DONE (manual)          itama sa site at tapusin; itatala sa ERP na tapos na
  RETRY                  uulitin ang hakbang (hal. kapag mabagal ang site)
  NEXT APPLICANT         mananatiling Error sa ERP; itama sa ERP at i-Encode ulit
  STOP                   ihinto ang client na ito lang
Mga log at screenshot ng error: folder na "logs" (may personal data; huwag i-share).


MGA CHECKPOINT
--------------
- MAY RECORD NA: kapag registered na ang applicant, ina-update ng program ang profile gamit ang
  bagong detalye galing ERP at LAGING hihinto bago mag-SAVE PROFILE (kahit naka-off ang
  profile_checkpoint). Ipinapakita ang "Field | Dati (site) | Bago (ERP)" at ang mga field na hindi
  mapalitan ng program. Pagkapindot ng I-SAVE, tuloy-tuloy hanggang sa pagpili ng schedule.
    SAVE PROFILE        papalitan ng galing ERP
    WRONG DATA          hindi isi-save; itama sa ERP at i-Encode ulit
- ALTERNATE EMAIL: bago ang regular na email, sinusubukan muna ang alternate email ng office (pareho
  pero buo ang birth year, hal. delacruz.j95@ -> delacruz.j1995@). Kapag may account doon, iyon ang
  gagamitin. Sa ERP, may pagpipiliang "alternative email" sa Encode para gumawa ng bagong account dito
  (kapag mali ang spelling ng lumang account).
- RE-ENCODE (new account): kapag may record na pero mali pa rin ang lumang account (hal. spelling) at
  walang alternate account, sa pause ng profile ay may input box na may alternate email. Pindutin ang
  RE-ENCODE (new account): gagawa ng bagong account gamit ang parehong details galing ERP, ise-save ang
  email sa ERP, at tuloy hanggang sa schedule.
- ADDRESS / BIRTH PLACE NA HINDI MAPILI: hindi na Error. Hihinto ang program ("Piliin sa site ang
  address / birth place"); piliin ang tama sa site at pindutin ang SAVE PROFILE. Itatama rin
  ng program ang ERP para hindi na mag-error sa susunod.
- PAGSUSURI BAGO MAG-SAVE PROFILE: binubura ang lumang laman na wala sa ERP at ikinukumpara
  ang buong form. Kapag hindi tugma, hindi isi-save ("Hindi tugma ang form sa ERP: ...").
- 2FA popup: pinipindot ng program ang "Remind Me Later". Huwag i-on ang 2FA.


LANDBANK
--------
Hinaharang ng LandBank ang browser ng program ("Error 15"). Sa panel, pindutin ang
OPEN IN MY CHROME (LandBank), tapos ang COPY EMAIL / COPY PASSWORD at i-paste sa
Chrome. Sa Chrome: mag-login > Transaction History > Pay > LandBank > QR. Pagkabayad,
bumalik sa panel at pindutin ang DONE. Gumagana ang GCash sa browser ng program.


PRIMEONE TPL ENCODER (kasama sa run.bat)
---------------------------------------
Para sa TPL Insurance (primeone.com.ph). Tumatakbo sa loob ng Smart Encoder sa bawat PC (2026.12.5.17).
Ang Encode na pinindot sa ERP ng isang PC ay sa PrimeOne ng PC na iyon lang mapupunta. Mag-usap ang
mga encoder kung sino ang gagawa ng TPL, para doon mag-login ang PrimeOne account.
1. Buksan lang ang Smart Encoder (run.bat o ang icon sa Desktop). Hindi na kailangan ang run-primeone.bat.
2. WALANG browser habang naghihintay. Sa ERP: Printing and Insurance Services > TPL POS and Database >
   pindutin ang Encode ng client. Saka lang bubukas ang PrimeOne at diretso sa automation.
3. Kung kailangang mag-login: ang ENCODER ang magta-type ng username at password, sasagot ng reCAPTCHA
   at pipindot ng Login. Hindi ito sine-save ng program; naaalala ng browser ang login.
   Isinasara ang browser kapag wala nang nakapila nang 1 minuto. Kapag isinara mo ang browser bago
   matapos, Error ang itatala sa ERP (i-Encode ulit).
4. Pupunuin ng program ang Renewal/New Registration form at ikukumpara sa ERP. Sa asul na panel:
     DONE (I submitted)   pagkatapos IKAW ang pumindot ng Submit sa PrimeOne (may bayad sa wallet)
     BACK TO QUEUE        hindi muna ie-encode
     ERROR (send to ERP)  lalabas na Error sa ERP; itama sa Details at i-Encode ulit
   HINDI kailanman pipindot ng Submit ang program.
5. Pagkatapos ng DONE, hinihintay ng program ang AUTH CODE at inilalagay sa ERP (para sa print ng COC).
   Kapag may Error 604 (walang MV File No. sa LTO) o 603 (hindi tugma ang classification), lalabas ito
   sa pulang panel at sa ERP bilang Error.


MGA UPDATE (awtomatiko mula sa ERP)
-----------------------------------
Tuwing bubuksan ang program, tinitingnan nito sa ERP kung may bagong version. Kapag mayroon:
dina-download, sinusuri, pinapalitan ang mga file at kusang bumubukas ulit. Hindi ginagalaw ang
config.json at logs. May backup: pnp_encoder.prev.py. Kapag may problema, tuloy sa lumang version.
Para ma-update: isara at buksan ulit ang program.
Kapag may lumabas na "May bagong run.bat: naka-save bilang run.bat.new": isara ang program,
burahin ang run.bat, at palitan ang pangalan ng run.bat.new ng run.bat.


MGA DEFAULT SA PNP FORM
-----------------------
Height 169, Weight 60, Complexion Fair, Blood Type Unknown, Roman Catholic, Senior High School
Graduate, Occupation Others, FILIPINO, Purpose General. Police Station: Cabuyao PS, LAGUNA PPO o
San Pablo City PS, LAGUNA PPO.


SETTINGS SA config.json (optional)
----------------------------------
  "watch_seconds": 3           gaano kadalas tumingin sa ERP
  "pace_ms": 300               pagitan ng bawat galaw (mas mataas = mas mabagal; 0 = pinakamabilis)
  "side_by_side": true         ERP sa kaliwa, automation sa kanan ng screen
  "start_minimized": true      naka-minimize sa taskbar ang PNP window; kukurap nang pula kapag kailangan ang encoder
                               (false = laging nakikita). Hindi kasama ang NBI: kailangan itong bantayan (CAPTCHA)
  "open_erp_window": true      false = huwag buksan ang ERP window
  "schedule_checkpoint": true  false = ang program na rin ang pipili ng schedule
  "profile_checkpoint": true   hihinto bago mag-SAVE PROFILE para suriin
  "payment_checkpoint": true   hihinto sa payment para sa encoder
  "keep_open_on_error": true   false = isasara ang browser kapag may error
  "max_parallel": 3            ilang sabay na Chromium window (1 = isa-isa)
  "background_parallel": 3     ilang sabay na naka-minimize na window para sa QR auto-encode (0 = off)
  "auto_update": true          false = huwag mag-auto-update
  "runner_id": "SP-PC1"        pangalan ng PC (dapat iba-iba kada PC)
  "erp_username": "juan"       para hindi na itanong tuwing bubuksan
Kapag binago ng PNP ang website, puwedeng tumigil ang program sa isang hakbang. Makikita ang
dahilan sa remarks ng ERP at sa screenshot sa logs. Ipaalam para ma-update ang program.

NBI CLEARANCE (NPC + NBI)
- Kasama na ang NBI sa Smart Encoder (walang hiwalay na window). Makikita ang "[NBI]" sa mga mensahe.
- Kapag "NPC + NBI" ang pinili sa ERP, pagkatapos ng PNP ay bubukas ang Google Chrome sa NBI.
- Encoder: reCAPTCHA, SIGN UP, OTP (SMS ng customer), SUBMIT sa PROFILE PREVIEW, at ang bayad sa
  GCash app. Pagkatapos magbayad: PAID.
- Activation link (mula 2026.12.5.25): kinukuha ng program sa ERP, binubuksan, at nagsa-Sign In nang kusa.
  Kapag wala pa ang link sa loob ng 10 segundo, bubuksan na rin nito ang webmail (online@primadz.com).
- Hindi kailanman nagbabayad ang program. Kailangan ng Google Chrome sa PC.
