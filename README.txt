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
2. I-download ang package: ERP > Operations > Automation Updates > "I-download para sa Windows".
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
   Pagkatapos, pindutin ang TAPOS NA sa panel. Itatala ng program sa ERP na tapos na, at
   lilipat agad sa susunod na applicant. (Hindi na kinukuha ang Reference # at Appointment.)
5. Sa POS: pagka-Encode, nalilinis agad ang form para sa susunod na customer. Ang in-encode ay
   nasa "pila ng babayaran" sa ibabaw ng Cash/GCash; pindutin ang Bayad / I-save kapag nagbayad.


KAPAG MAY ERROR
---------------
Hindi isinasara ang browser. Lalabas ang panel na may eksaktong error at apat na button:
  TAPOS NA (mano-mano)   itama sa site at tapusin; itatala sa ERP na tapos na
  SUBUKAN ULIT           uulitin ang hakbang (hal. kapag mabagal ang site)
  SUSUNOD NA APPLICANT   mananatiling Error sa ERP; itama sa ERP at i-Encode ulit
  STOP                   ihinto lahat
Mga log at screenshot ng error: folder na "logs" (may personal data; huwag i-share).


MGA CHECKPOINT
--------------
- MAY RECORD NA: kapag registered na ang applicant, ina-update ng program ang profile gamit ang
  bagong detalye galing ERP at LAGING hihinto bago mag-SAVE PROFILE (kahit naka-off ang
  profile_checkpoint). Ipinapakita ang "Field | Dati (site) | Bago (ERP)" at ang mga field na hindi
  mapalitan ng program. Pagkapindot ng I-SAVE, tuloy-tuloy hanggang sa pagpili ng schedule.
    I-SAVE ANG PROFILE  papalitan ng galing ERP
    MAY MALI            hindi isi-save; itama sa ERP at i-Encode ulit
- ALTERNATE EMAIL: bago ang regular na email, sinusubukan muna ang alternate email ng office (pareho
  pero buo ang birth year, hal. delacruz.j95@ -> delacruz.j1995@). Kapag may account doon, iyon ang
  gagamitin. Sa ERP, may pagpipiliang "alternative email" sa Encode para gumawa ng bagong account dito
  (kapag mali ang spelling ng lumang account).
- ADDRESS / BIRTH PLACE NA HINDI MAPILI: hindi na Error. Hihinto ang program ("Piliin sa site ang
  address / birth place"); piliin ang tama sa site at pindutin ang I-SAVE ANG PROFILE. Itatama rin
  ng program ang ERP para hindi na mag-error sa susunod.
- PAGSUSURI BAGO MAG-SAVE PROFILE: binubura ang lumang laman na wala sa ERP at ikinukumpara
  ang buong form. Kapag hindi tugma, hindi isi-save ("Hindi tugma ang form sa ERP: ...").
- 2FA popup: pinipindot ng program ang "Remind Me Later". Huwag i-on ang 2FA.


LANDBANK
--------
Hinaharang ng LandBank ang browser ng program ("Error 15"). Sa panel, pindutin ang
BUKSAN SA SARILING CHROME (LandBank), tapos ang Kopyahin ang EMAIL / PASSWORD at i-paste sa
Chrome. Sa Chrome: mag-login > Transaction History > Pay > LandBank > QR. Pagkabayad,
bumalik sa panel at pindutin ang TAPOS NA. Gumagana ang GCash sa browser ng program.


PRIMEONE TPL ENCODER (run-primeone.bat)
---------------------------------------
Para sa TPL Insurance (primeone.com.ph). ISANG PC lang ang gagamit nito sa isang pagkakataon.
1. I-double-click ang run-primeone.bat. Sa unang takbo, itatanong ang pangalan ng PC.
2. Ang ENCODER ang magta-type ng username at password ng PrimeOne, sasagot ng reCAPTCHA at pipindot
   ng Login. Hindi ito sine-save ng program; naaalala lang ng browser ang login.
3. Sa ERP: Printing and Insurance Services > TPL POS and Database > pindutin ang Encode ng client.
4. Pupunuin ng program ang Renewal/New Registration form at ikukumpara sa ERP. Sa asul na panel:
     TAPOS NA         pagkatapos IKAW ang pumindot ng Submit sa PrimeOne (may bayad sa wallet)
     IBALIK SA PILA   hindi muna ie-encode
     MAY MALI         lalabas na Error sa ERP; itama sa Details at i-Encode ulit
   HINDI kailanman pipindot ng Submit ang program.
5. Pagkatapos ng TAPOS NA, hinihintay ng program ang AUTH CODE at inilalagay sa ERP (para sa print ng COC).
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
  "open_erp_window": true      false = huwag buksan ang ERP window
  "schedule_checkpoint": true  false = ang program na rin ang pipili ng schedule
  "profile_checkpoint": true   hihinto bago mag-SAVE PROFILE para suriin
  "payment_checkpoint": true   hihinto sa payment para sa encoder
  "keep_open_on_error": true   false = isasara ang browser kapag may error
  "auto_update": true          false = huwag mag-auto-update
  "runner_id": "SP-PC1"        pangalan ng PC (dapat iba-iba kada PC)
  "erp_username": "juan"       para hindi na itanong tuwing bubuksan
Kapag binago ng PNP ang website, puwedeng tumigil ang program sa isang hakbang. Makikita ang
dahilan sa remarks ng ERP at sa screenshot sa logs. Ipaalam para ma-update ang program.
