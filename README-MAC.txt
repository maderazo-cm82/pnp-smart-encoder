PNP CLEARANCE SMART ENCODER — MAC (PANG-TEST)
=============================================
Pareho ang program sa Windows version. Iba lang ang install at run file.

INSTALL (isang beses)
1. Kung wala pang Python: https://www.python.org/downloads/macos/ (i-install ang .pkg)
2. Buksan ang Terminal (Cmd+Space, i-type ang Terminal).
3. I-drag ang install.command sa Terminal window, tapos pindutin ang Enter.
   (O i-right-click ang install.command → Open → Open.)
   Mga 2–5 minuto, dahil dina-download ang Chromium.

KAPAG LUMABAS ANG "macOS cannot verify that this app is free from malware"
(isang beses lang, sa unang pagbukas ng install.command at run.command)
1. I-Control-click (o right-click) ang file, piliin ang Open, tapos pindutin ulit ang Open.
2. Kung walang Open na button: buksan ang file nang isang beses at pindutin ang Done, tapos pumunta sa
   System Settings > Privacy & Security, at sa ibaba pindutin ang "Open Anyway" (ilagay ang password ng Mac).
Hindi na ito lalabas sa mga susunod na auto-update.

PATAKBUHIN
1. Punan ang PNP_Clearance_Encoding_Template.xlsx (sheet "Encode", row 3), Status = Pending.
2. I-save at ISARA ang Excel.
3. I-drag ang run.command sa Terminal, tapos Enter (o right-click → Open).
4. Piliin ang Excel file at i-type ang pangalan mo.
5. Sundin ang asul na panel sa kanan ng browser.

LIGTAS NA UNANG TEST (walang malilikhang account)
- Hayaang punan ng program ang Registration form.
- Suriin kung tama ang lahat ng field.
- Pindutin ang REJECT sa panel. HUWAG pindutin ang CREATE ACCOUNT.
- Walang mase-save sa PNP. Ang Remarks lang sa Excel ang magkakaroon ng note.

BUONG TEST (totoong applicant)
- Ituloy ang lahat ng approval sa site.
- Gagawa ito ng TOTOONG account at TOTOONG appointment na kailangang bayaran.

Kapag may error: tingnan ang "Remarks / Error" sa Excel at ang screenshot
sa folder na "logs", at ipadala kay Claude.

Basahin din ang README.txt para sa buong paliwanag ng Status at mga patakaran.

MGA UPDATE
----------
Awtomatiko: tuwing bubuksan ang run.command, kinukuha nito sa ERP ang bagong version (kung mayroon)
at kusang bumubukas ulit. Hindi ginagalaw ang config.json at logs. Bagong Mac: i-download ang ZIP sa
ERP > Operations > Automation Updates, i-extract, tapos install.command.
