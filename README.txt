PNP CLEARANCE SMART ENCODER (pnpclearance.ph)
=============================================

Ano ito
-------
Isang program sa Windows na nagbabasa ng PNP_Clearance_Encoding_Template.xlsx at
pinupunan ang pnpclearance.ph para sa bawat applicant:
  1. Registration    2. Login    3. Profile    4. Appointment (pinakamalapit na slot)
Pagkatapos, ibinabalik nito sa Excel ang Reference #, Appointment Date, Amount at Status.

Ang DUTY ENCODER ang nag-a-approve. Hindi pinipindot ng program ang mga button
na hindi na mababawi. Ang encoder mismo ang pumipindot sa site:
  Approval #1  Registration: "Confirm & Create Account"
  Approval #2  Registration: "Yes, Create Account"
  Approval #3  Profile: "SAVE PROFILE"
  Approval #4  Appointment: "SAVE APPOINTMENT", tapos "Save"
Ang encoder din ang:
  - nagche-check ng Terms & Conditions (8 checkbox) at pumipindot ng Agree / CREATE ACCOUNT
  - pumipindot ng YES kapag First Time Job Seeker
  - nagbabayad (LandBank / GCash). Hindi nagbabayad ang program.


ISANG BESES NA INSTALL (bawat PC)
---------------------------------
1. I-install ang Python 3.11 o mas bago: https://www.python.org/downloads/windows/
   (Kapag lumabas ang "py is not recognized": i-install ulit ang Python at i-check ang
   "Add python.exe to PATH", o gamitin ang bagong install.bat na kusang naghahanap ng Python.)
   Sa installer, i-check ang "Add python.exe to PATH".
2. I-extract ang folder na ito (hal. sa C:\PNP-Encoder).
3. I-double-click ang install.bat. Hintaying matapos (dina-download ang Chromium).

Libre ang lahat: Python, Playwright, at Chromium.


UNANG TAKBO (ERP ang default, walang Excel)
-------------------------------------------
Sa unang pag-double-click ng run.bat, kung wala pang config.json, itatanong ng program:
  1. PNP_RUNNER_TOKEN   (i-paste; galing sa admin / Hostinger)
  2. Branch ng PC       (1 = San Pablo, 2 = Cabuyao, Enter = lahat)
  3. Pangalan ng PC     (hal. SP-PC1)
  4. Pangalan ng duty encoder
Gagawin nito ang config.json, at mula noon sa erp.primadz.com na kukunin ang mga applicant.
Ang Excel ay ginagamit LANG kapag "source": "excel" sa config.json.


MGA UPDATE (awtomatiko mula sa ERP)
-----------------------------------
Tuwing bubuksan ang program (run.bat), tinitingnan nito sa ERP kung may bagong version.
Kapag mayroon: dina-download, sinusuri, pinapalitan ang mga file ng program, at kusang bumubukas ulit.
Hindi ginagalaw ang config.json at ang folder na logs. May backup: pnp_encoder.prev.py.
Kapag may problema sa update, tuloy lang sa lumang version (walang naaabala).
Para ma-update: isara at buksan ulit ang program. Makikita sa itaas ng screen ang "bersyon ...".
Bagong PC: i-download ang ZIP sa ERP > Operations > Automation Updates, i-extract, tapos install.bat.
Para patayin ang auto-update sa isang PC: ilagay ang "auto_update": false sa config.json.


ARAW-ARAW NA PAGGAMIT
---------------------
1. Punan ang PNP_Clearance_Encoding_Template.xlsx (sheet "Encode", simula row 3).
   Status = Pending para sa bagong applicant.
2. I-SAVE at ISARA ang Excel file (hindi makakasulat ang program kapag bukas ito).
3. I-double-click ang run.bat.
4. Piliin ang Excel file at i-type ang pangalan mo (duty encoder).
5. May lalabas na browser. Sa kanan, may asul na PANEL na:
     - nagpapakita ng data mula sa Excel (dilaw = dapat i-double check)
     - nagsasabi kung aling button ang pipindutin mo sa site
     - may REJECT (laktawan ang applicant) at STOP lahat
   Sa Registration, may "May account na" kung naka-register na ang applicant.
6. Pagkatapos ng Appointment, lalabas ang Reference #. Pindutin ang TULOY para sa susunod.


STATUS SA EXCEL
---------------
  Pending            bago; magsisimula sa Registration
  Account Created    tapos ang Registration; magsisimula sa Login, tapos Profile
  Profile Saved      tapos ang Profile; magsisimula sa Appointment
  Appointment Saved  tapos; may Reference #, hintayin ang bayad
  Error              may mali sa data o sa site; basahin ang "Remarks / Error"
  Skipped            hindi na ipoproseso (manual mong ilagay)

Kapag Error: ayusin ang data, tapos ibalik ang Status sa tamang hakbang
(Pending kung hindi pa nakarehistro, Account Created kung nakarehistro na).
Kapag REJECT: hindi nagbabago ang Status; may note sa Remarks. Ayusin at patakbuhin ulit.

Mga log at screenshot ng error: folder na "logs" katabi ng Excel file.


MGA PATAKARAN NA NAKA-BUILD-IN
------------------------------
- Mga default kapag blangko: Height 169, Weight 60, Complexion Fair,
  Educational Attainment Senior High School Graduate, Occupation Others.
- Occupation na wala sa listahan ng site: gagawing Others.
- PWD ID Number na may laman: iche-check ang PWD (kailangan ang PWD Category).
- Police Station: Cabuyao PS, LAGUNA PPO o San Pablo City PS, LAGUNA PPO lang.
- Schedule: unang available (asul) na slot simula ngayong araw, AM bago PM.
  Nilalaktawan ang slot na lumipas na ang oras (AM 8:00, PM 1:00).
- Ang 2FA popup ay sinasagot ng "Remind Me Later". Huwag i-enable ang 2FA.


PAALALA
-------
- May Password column ang Excel. Itago ito at huwag i-share.
- Kapag binago ng PNP ang website, puwedeng tumigil ang program sa isang hakbang.
  Makikita ang dahilan sa Remarks at sa screenshot sa logs. Ipa-update ang script.


ERP MODE (erp.primadz.com ang pinagkukunan ng data)
---------------------------------------------------
Sa halip na Excel, puwedeng kunin ang mga applicant sa ERP:
- Sa POS ng ERP, may bagong seksyon na "PNP Clearance Details" kapag NPC ang napili.
  Kapag "Kumpleto" ang badge, kukunin ito ng Auto Encoder.
- Gumawa ng config.json katabi ng pnp_encoder.py (kopyahin ang config.example.json):
    source        "erp"
    erp_url       https://erp.primadz.com
    runner_token  parehong value ng PNP_RUNNER_TOKEN sa server ng ERP (Hostinger)
    pnp_password  password ng mga PNP account
    branch        "" = lahat; "SAN_PABLO" o "CABUYAO" para sa isang branch lang
    encoder_name  (optional) para hindi na itanong tuwing tatakbo
- Patakbuhin ang run.bat / run.command. Babalik sa ERP ang stage, Reference #,
  appointment at bayad ng bawat transaksyon.
- Para gamitin pa rin ang Excel kahit may config.json:
    run.bat C:\path\PNP_Clearance_Encoding_Template.xlsx
- Tuloy-tuloy na mode: idagdag sa config.json ang  "watch_seconds": 20
  Bawat 20 segundo, titingnan ng program kung may bagong naka-approve na
  applicant sa ERP at kusang sisimulan ang encoding. Ctrl+C o STOP para huminto.
- AUTO mode (default sa ERP mode): "auto_confirm": true
  Dahil naka-approve na ang applicant sa ERP (🤖 I-automate), ang program na ang
  pipindot ng CREATE ACCOUNT, Confirm, Yes, SAVE PROFILE at SAVE APPOINTMENT.
  May STOP button pa rin sa panel. Para bumalik sa may-checkpoint na paraan:
  "auto_confirm": false
- MARAMING PC KADA BRANCH: kapag may claim/lock na ang ERP, kusang gagamitin ito
  ng program. Isa-isang kinukuha at nila-lock ang applicant, kaya hindi magdodoble.
  Lagyan ng sariling "runner_id" ang bawat PC (hal. "SP-PC1", "CAB-PC2").
  Kapag luma pa ang ERP, lalabas ang babala: gamitin lang sa ISANG PC kada branch.
- REGISTERED NA? Bago mag-register, nagla-login muna ang program sa pnpclearance.ph.
  Kapag nakapag-login: registered na, kaya nilalaktawan ang registration at
  in-a-update ang PROFILE, tapos Appointment. Kapag hindi: bagong registration.
  Kapag "already registered" pero hindi maka-login (iba ang password): Error sa ERP.
- PAYMENT CHECKPOINT ("payment_checkpoint": true, default): pagkatapos ng appointment,
  titigil ang program at itatanong sa encoder: GCASH o LANDBANK.
  Ang napili ang iki-click ng program: Click here to Pay -> GCash/LandBank -> Yes, proceed,
  hanggang lumabas ang QR code. Ang encoder ang mag-i-scan gamit ang cellphone at magbabayad,
  tapos pipindot ng:
    TAPOS NA ANG BAYAD  -> titingnan ang Transaction History at ia-update ang ERP
    LAKTAWAN            -> iiwan na PENDING ang bayad sa ERP
  Hindi nagbabayad ang program. "payment_checkpoint": false para hindi na huminto.
- ENCODE SA POS = TAKBO AGAD: tuwing 3 segundo tumitingin ang program sa ERP at
  nagpapadala ng "heartbeat" para makita ng POS kung online ang PC na ito.
  Kapag pinili sa POS ang PC na ito at pinindot ang Encode, dito agad tatakbo ang
  automation hanggang sa pagpili ng payment.
- PAGSUSURI BAGO MAG-SAVE PROFILE: binubura ng program ang lumang laman sa site na wala
  sa ERP (hal. lumang pangalan ng magulang, telephone, identifying marks, qualifier),
  tapos binabasa ulit ang buong form at ikinukumpara sa ERP. Kapag may hindi tugma,
  isang beses itong inaayos; kapag mali pa rin, HINDI isi-save at lalabas ang
  "Hindi tugma ang form sa ERP: ..." sa remarks ng ERP.
- PROFILE CHECKPOINT ("profile_checkpoint": true, default): bago mag-SAVE PROFILE,
  titigil ang program at ipapakita ang buod ng data. Suriin ang form sa site:
    I-SAVE ANG PROFILE  -> ang program ang pipindot ng SAVE PROFILE at itutuloy
    MAY MALI            -> hindi isi-save; magiging Error sa ERP. Itama sa ERP at i-approve ulit.
  Puwede ring itama mismo sa site bago pindutin ang I-SAVE.
- ERP USERNAME: sa pagbukas ng run.bat, itatanong ang ERP username ng naka-duty
  (pareho ng login sa erp.primadz.com). Ang Encode na pinindot ng account na iyon sa POS
  ay sa PC na ito tatakbo. Kapag nagpalit ng encoder, isara at buksan ulit ang run.bat.
  (Puwedeng ilagay nang permanente sa config.json: "erp_username": "juan")
- BILIS: "watch_seconds": 3 (gaano kadalas tumingin sa ERP) at "slow_mo": 0.
  Sa logs at sa window, makikita ang oras ng bawat hakbang (hal. "Registration: OK (+10.9s)")
  at "Kabuuang oras". Ipadala ito kapag may mabagal na hakbang.

=====================================================================
BAGO: MAS MABILIS NA LOGIN + PAUSE SA SCHEDULE
=====================================================================
1) LOGIN / "REMIND ME LATER"
   Pagka-Sign in, hinihintay ng program ang 2FA popup at pinipindot agad
   ang "Remind Me Later" pagkalabas nito (kahit medyo late lumabas).
   Kapag walang popup, tuloy agad. Hindi ino-on ng program ang 2FA.

2) PAUSE SA SCHEDULE — ENCODER NA HANGGANG PAYMENT
   Pupunuin ng program ang Purpose at Police Station, tapos HIHINTO
   ("NAKA-PAUSE ANG AUTOMATION"). Ang encoder na ang gagawa ng:
     - pagpili ng schedule (asul na AM/PM)
     - Next → Next → SAVE APPOINTMENT → Save
     - Payment (GCash / LandBank)
   Pagkatapos ng lahat, pindutin ang TAPOS NA sa panel. Babasahin ng
   program ang Reference # sa Transaction History, ilalagay sa ERP, at
   lilipat sa susunod na applicant.
   Para bumalik sa dating awtomatikong appointment, ilagay sa config.json:
     "schedule_checkpoint": false

3) MAY RECORD NA — CHECKPOINT KAPAG HINDI TUGMA
   Kapag registered na ang applicant at may laman na ang profile sa
   pnpclearance.ph, binabasa muna ng program ang DATING laman bago palitan.
   Kung may field na iba sa galing ERP (hal. Mobile, Address, Civil Status),
   HIHINTO ang program bago mag-SAVE PROFILE at ipapakita ang talaan:
       Field | Dati (site) | Bago (ERP)
   - I-SAVE ANG PROFILE  → papalitan ng galing ERP at isi-save
   - MAY MALI            → hindi isi-save; itama muna sa ERP at i-Encode ulit
   Lumalabas ito kahit naka-off ang "profile_checkpoint". Kapag tugma ang
   lahat (o bagong account), tuloy-tuloy lang.

4) KAPAG MAY ERROR — HINDI NA ISINASARA ANG BROWSER
   Lalabas ang panel na "May ERROR — hindi isinara" na may eksaktong error
   (hal. Qualifier: walang option na "JR."). Pumili:
   - TAPOS NA (mano-mano): itama mismo sa site at ituloy hanggang matapos;
     pagpindot, kukunin ang Reference # sa Transaction History at ilalagay
     sa ERP.
   - SUBUKAN ULIT: uulitin ng program ang hakbang (hal. kapag mabagal ang
     site). Data galing ERP ulit ang ilalagay.
   - SUSUNOD NA APPLICANT: mananatiling "Error" sa ERP; itama ang data sa
     ERP at i-Encode ulit.
   - STOP lahat.
   Para bumalik sa dating awtomatikong pagsara: "keep_open_on_error": false

5) MAS MABAGAL AT MAS MAINGAT NA GALAW + ERP AT AUTOMATION MAGKATABI
   - Bilis: 300 ms ang pagitan ng bawat galaw ng program (dati 0), para
     makita ng encoder ang bawat click at hindi magmadali ang site.
     Baguhin sa config.json:  "pace_ms": 300   (mas mataas = mas mabagal;
     0 = pinakamabilis)
   - Magkatabi ang mga window: ERP sa KALIWANG kalahati ng screen,
     automation (pnpclearance) sa KANAN. Unang beses: mag-login sa ERP
     window; tatandaan na ito (folder "erp-profile").
     Kapag makitid ang window, kusang lumiliit ang panel at may espasyo
     sa kanan para hindi matakpan ang mga button ng site.
   - Para bumalik sa dati:  "side_by_side": false
     Para huwag buksan ang ERP window (sariling Chrome ang gamit):
       "open_erp_window": false

6) LANDBANK — "BUKSAN SA SARILING CHROME"
   Hinaharang ng LandBank ang browser ng program ("Access denied / Error 15").
   Gumagana ito sa SARILING Google Chrome. Sa panel (pause at error) may:
   - BUKSAN SA SARILING CHROME (LandBank): bubuksan ang pnpclearance.ph/signin
     sa normal na Chrome ng PC.
   - Kopyahin ang EMAIL / Kopyahin ang PASSWORD: i-paste (Ctrl+V) sa Chrome.
   Sa Chrome: mag-login → Transaction History → Pay → LandBank → QR.
   Pagkabayad, bumalik sa panel ng program at pindutin ang TAPOS NA.
   Sa GCash, puwede pa rin sa browser ng program.
