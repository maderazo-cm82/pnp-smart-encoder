PNP CLEARANCE SMART ENCODER — MAC
=================================
Pareho ang program sa Windows version; iba lang ang install at run file.
Basahin ang README.txt (sa Windows package) para sa buong paliwanag ng mga checkpoint at setting.

INSTALL (isang beses)
1. Kung wala pang Python: https://www.python.org/downloads/macos/ (i-install ang .pkg)
2. I-download ang package: ERP > Operations > Automation Updates > "Download for Mac".
   I-extract.
3. I-double-click ang install.command (o i-drag sa Terminal at Enter).
   Mga 2-5 minuto, dahil dina-download ang Chromium.

KAPAG LUMABAS ANG "macOS cannot verify that this app is free from malware"
(isang beses lang, sa unang pagbukas ng install.command at run.command)
1. I-Control-click (o right-click) ang file, piliin ang Open, tapos pindutin ulit ang Open.
2. Kung walang Open na button: buksan ang file nang isang beses at pindutin ang Done, tapos pumunta sa
   System Settings > Privacy & Security, at sa ibaba pindutin ang "Open Anyway" (ilagay ang password ng Mac).
Hindi na ito lalabas sa mga susunod na auto-update.

UNANG TAKBO
I-double-click ang run.command. Itatanong ang PNP_RUNNER_TOKEN, branch, pangalan ng PC at ERP
username; gagawin nito ang config.json. Ang universal password ng PNP accounts ng office ay nasa
program na.

"SMART ENCODER" SA DESKTOP
Pagkatapos ng install (o sa unang takbo ng bagong version), may "Smart Encoder" app na sa Desktop na may
logo ng Primadz. I-double-click ito. Ginagawa ito mismo ng program sa Mac at inaalis ang "downloaded" na
marka ng folder, kaya hindi na lalabas ang "cannot verify". Sa Mac na nakatoka sa TPL, itatanong nang
isang beses kung isasabay ang PrimeOne (bubukas sa hiwalay na Terminal window).

ARAW-ARAW
1. I-double-click ang run.command.
2. Sa POS ng ERP: pindutin ang Encode (o ang Encode sa Registered Clients) at piliin ang Mac na ito.
3. Sundin ang asul na panel. Sa schedule, ang encoder na ang pipili ng schedule at magbabayad,
   tapos pipindot ng DONE. Itatala ng program sa ERP na tapos na (hindi na kinukuha ang Reference #).

PRIMEONE TPL ENCODER
I-double-click ang run-primeone.command. Pareho ang paliwanag sa README.txt (bahaging PRIMEONE).
Hindi kailanman pipindot ng Submit ang program; ang encoder ang magsa-Submit (may bayad sa wallet).

MGA UPDATE
Awtomatiko: tuwing bubuksan ang run.command, kinukuha nito sa ERP ang bagong version (kung mayroon)
at kusang bumubukas ulit. Hindi ginagalaw ang config.json at logs.

Kapag may error: tingnan ang remarks sa ERP at ang screenshot sa folder na "logs".

NBI CLEARANCE (NPC + NBI)
- Kasama na ang NBI sa Smart Encoder (walang hiwalay na window). Makikita ang "[NBI]" sa mga mensahe.
- Kapag "NPC + NBI" ang pinili sa ERP, pagkatapos ng PNP ay bubukas ang Google Chrome sa NBI.
- Encoder: reCAPTCHA, SIGN UP, OTP (SMS ng customer), SUBMIT sa PROFILE PREVIEW, at ang bayad sa
  GCash app. Pagkatapos magbayad: PAID.
- Activation link (mula 2026.12.5.25): kinukuha ng program sa ERP, binubuksan, at nagsa-Sign In nang kusa.
  Kapag wala pa ang link sa loob ng 10 segundo, bubuksan na rin nito ang webmail (online@primadz.com).
- Hindi kailanman nagbabayad ang program. Kailangan ng Google Chrome sa PC.


UMAGANG PAGSUSURI NG MGA WEBSITE
--------------------------------
Mula 2026.12.5.16: kapag hindi mabuksan ang isang website (hal. HTTP 500), susubukan ulit pagkalipas ng
2 minuto at 10 minuto pa. Iuulat lang sa ERP bilang "could not be opened" (hiwalay sa "Changes detected")
kapag palya pa rin sa 3 subok. Ang Hostinger Webmail na HTTP 403 (hinaharang ang automatic na pag-check)
ay hindi na iniuulat.
