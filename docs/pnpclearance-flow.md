# PNP Clearance (pnpclearance.ph) — Flow Notes

## Page 1: Landing (https://pnpclearance.ph/)
- Click: REGISTER → /register

## Page 2: New Applicant Registration (/register)
| Field | name | Type | Rules / Options |
|---|---|---|---|
| Email | email | text | unique per applicant |
| Password | password | password | min 12, max 50, 1 upper, 1 lower, 1 number, 1 special |
| Confirm Password | confirm_password | password | same as password |
| Given Name | firstname | text | "Insert Ñ" helper |
| Middle Name | middlename | text | "Insert Ñ" helper |
| Surname | surname | text | "Insert Ñ" helper |
| Qualifier | qualifier | select | (blank), JR, JR II, SR, I, II, III, IV, V, VI, VII, VIII, JR VII |
| Gender | gender | select | Male=1, Female=2 |
| Birth Date | birthday | date picker (required) | format MM/DD/YYYY, max = today; Cancel/Apply buttons |
| Agree | agree | checkbox | opens Terms & Conditions modal |

### Terms & Conditions modal (4 steps, 8 checkboxes) — HUMAN ONLY
1. Agreement, Privacy Policy
2. Your NPCS Account/Profile
3. Forfeiture of Payment and Cancellation, Clearance Printout
4. Validity of Clearance, Renewal, Valid IDs
- Buttons: Next → ... → Agree

### Submit
- Button: Create account → opens "Review Your Information" dialog
- Review shows: Email, Given/Middle/Surname, Qualifier, Gender, Birth Date
- WARNING on site: editing NOT allowed after saving → APPROVAL CHECKPOINT
- Buttons: Edit Information | Confirm & Create Account (HUMAN click)
- Confirmation window #2: "Confirm Account Creation" — "This action cannot be undone." Buttons: Yes, Create Account | Cancel (HUMAN click)
- DECISION: email comes from spreadsheet column; app fills everything, encoder approves at the 2 confirmation windows
- After Yes: redirect to /signin with "Success — Registration Complete! Please login to your account." [OK]
- NO email verification step observed.

## Page 3: Sign In (/signin)
| Field | Type |
|---|---|
| Email (User Name) | email |
| Password | password (has show/hide) |
- Button: Sign in. No CAPTCHA seen. Forgot password at /forgot.
- Login: when Claude drives the browser, the encoder types the password. The app's own script may log in with the spreadsheet password.

- Observed review display: names in UPPERCASE, blank qualifier shown as "N/A", Birth Date shown as YYYY-MM-DD
- Observed email pattern (email now comes from the spreadsheet): surname.[first initial][middle initial][2-digit birth year]@primadz.com
  e.g. MADERAZO, CHRISTIAN MAALA, 1982 -> maderazo.cm82@primadz.com

## Page 4: Profile (/view/Applicant) — tabs: Profile | Transaction History | Contact Us | Settings
Locked (from registration, disabled): Given/Middle/Surname, Birth Date (shown "Oct 08, 1982"), Email

| Label | id/name | Type | Req | Options / rules |
|---|---|---|---|---|
| Qualifier | qualifier | select | | same list as registration |
| Sex | gender | select | * | Male=1, Female=2 (prefilled) |
| Civil Status | civilstatus | select | * | Single=1, Married=2, Legally Seperated=3, Widow=4, Annulled=5 |
| Birth Cert Registration # | brn | text max50 | | |
| PWD | pwd | checkbox | | enables pwdnum + pwd_category |
| PWD ID Number | pwdnum | text max15 | * if PWD | |
| PWD Category | pwd_category | select | * if PWD | Cancer=7, Hearing=1, Intellectual=2, Learning=3, Mental=4, Physical=9, Rare Disorder=8, Speech/Language=5, Visual=6 |
| First Time Job Seeker | ftjs | checkbox | | opens YES/NO confirm modal (ftjs_yes/ftjs_no); one-time FREE clearance |
| Nationality | nationality | select (210) | * | e.g. FILIPINO |
| Birth Place | birthplace | select (1662) | * | "CITY/MUN, PROVINCE" format; "OTHER COUNTRY" enables birthplaceother |
| House No/Building/Street | houseno | text max100 | * | |
| Province | province | select (85) | * | PSGC codes; NCR = "METRO MANILA"; MAGUINDANAO appears twice (139000000, 173800000) |
| City/Municipality | city | select | * | loads after province |
| Barangay | barangay | select | * | loads after city |
| Mobile Number | cellphone | tel max11 | * | 09XXXXXXXXX |
| Telephone | telephone | tel max20 | | |
| Height (cm) | height | text | * | Converter modal: feet 0-9, inch 0-12 |
| Weight (kg) | weight | text | * | Converter modal: pound |
| Complexion | complexion | select | * | Light=1, Fair=2, Medium=3, Olive=4, Brown=5 |
| Identifying Marks | identifyingmarks | text max100 | | |
| Blood Type | bloodtype | select | * | A+=1, A-=2, B+=3, B-=4, AB+=5, AB-=6, O+=7, O-=8, Unknown=9 |
| Religion | religion | select (35) | * | None=1 ... Roman Catholic=19 ... (see full list) |
| Educational Attainment | educationlevel | select | * | None=1, Elem Undergrad=2, Elem Grad=3, JHS Undergrad=4, JHS Grad=5, SHS Undergrad=6, SHS Grad=7, College Undergrad=8, College Grad=9, Master Undergrad=10, Master=11, Doctorate Undergrad=12, Doctorate=13, Vocational=14 |
| Occupation | occupation | select (100) | * | Data encoder=47, Service Crew=87, Others=72, Unemployed=85, Student=84 ... |
| Father Given/Middle/Surname | fathergivenname/fathermiddlename/fathersurname | text max50 | | |
| Father Qualifier | fatherqualifier | select | | |
| Father Birth Place | fatherbirthplace | select (1662) | | OTHER COUNTRY -> birthplaceotherfather |
| Mother Given/Middle/Surname | mother* | text max50 | | |
| Mother Qualifier / Birth Place | motherqualifier / motherbirthplace | select | | |
| Spouse Given/Middle/Surname/Qualifier | spouse* | text/select | | (Married) |
- Button: Save Profile (APPROVAL CHECKPOINT)
- Page also has a photo upload/crop widget (file input + zoom range) — to check

### Occupation full list
Seaman=1 | Accountant=2 | Technician=3 | Artist=4 | Administrative Officer=5 | Clerk=6 | Photographer=7 | Writer=8 | Aerobic instructor=9 | Mechanic=10 | Agent=11 | Media or Journalist=12 | Farmer=13 | Doctor=14 | Nurse=15 | Programmer=16 | IT Specialist=17 | Engineer=18 | Architect=19 | Archaeologist=20 | Secretary=21 | Social Worker=22 | Athlete=23 | Midwife=24 | Lawyer=25 | Auditor=26 | Designer=27 | Baby sitter=28 | Maid=29 | Baker=30 | Waiter=31 | Beautician=32 | Bell boy=33 | Bodyguard=34 | Bookkeeper=35 | Driver=36 | Cameraman=37 | Carpenter=38 | Cashier=39 | Chef=40 | Law Enforcer=41 | Librarian=42 | Conductor=43 | Construction Worker=44 | Systems Analyst=45 | Database Administrator=46 | Data encoder=47 | Data analyst=48 | Teacher=49 | Delivery man=50 | Dentist=51 | Electrician=52 | Fireman=53 | Fisherman=54 | Politician=55 | Life guard=56 | Security Guard=57 | Porter=58 | Machine Operator=59 | Magician=60 | Messenger=61 | Manager=62 | Customer Service Representative=63 | Technical Representative=64 | Repairman=65 | Saleslady=66 | Salesman=67 | Shoemaker=68 | Teller=69 | Jobless=70 | Self employed=71 | Others=72 | Guest Relation Officer=73 | Tailor=74 | Government Employee=75 | Domestic Helper=76 | OFW=77 | Mason=78 | Skilled Worker=79 | Broadcaster=80 | Reporter=81 | Police=82 | Detective=83 | Student=84 | Unemployed=85 | Housewife=86 | Service Crew=87 | Barangay Tanod=88 | Businessman=89 | Entrepreneur=90 | Janitor=91 | Housekeeper=92 | Factory Worker=93 | Soldier=94 | Judge=95 | Pharmacist=96 | Vendor=97 | Tour Guide=98 | Rescued POGO Worker=99 | POGO Employee=100

### Province list (PSGC)
ABRA, AGUSAN DEL NORTE, AGUSAN DEL SUR, AKLAN, ALBAY, ANTIQUE, APAYAO, AURORA, BASILAN, BATAAN, BATANES, BATANGAS, BENGUET, BILIRAN, BOHOL, BUKIDNON, BULACAN, CAGAYAN, CAMARINES NORTE, CAMARINES SUR, CAMIGUIN, CAPIZ, CATANDUANES, CAVITE, CEBU, COTABATO (NORTH COTABATO), DAVAO DE ORO, DAVAO DEL NORTE, DAVAO DEL SUR, DAVAO OCCIDENTAL, DAVAO ORIENTAL, DINAGAT ISLANDS, EASTERN SAMAR, GUIMARAS, IFUGAO, ILOCOS NORTE, ILOCOS SUR, ILOILO, ISABELA, ISABELA CITY, KALINGA, LA UNION, LAGUNA, LANAO DEL NORTE, LANAO DEL SUR, LEYTE, MAGUINDANAO (x2), MARINDUQUE, MASBATE, METRO MANILA, MISAMIS OCCIDENTAL, MISAMIS ORIENTAL, MOUNTAIN PROVINCE, NEGROS OCCIDENTAL, NEGROS ORIENTAL, NORTHERN SAMAR, NUEVA ECIJA, NUEVA VIZCAYA, OCCIDENTAL MINDORO, ORIENTAL MINDORO, PALAWAN, PAMPANGA, PANGASINAN, QUEZON, QUIRINO, RIZAL, ROMBLON, SAMAR (WESTERN SAMAR), SARANGANI, SIQUIJOR, SORSOGON, SOUTH COTABATO, SOUTHERN LEYTE, SULTAN KUDARAT, SULU, SURIGAO DEL NORTE, SURIGAO DEL SUR, TARLAC, TAWI-TAWI, ZAMBALES, ZAMBOANGA DEL NORTE, ZAMBOANGA DEL SUR, ZAMBOANGA SIBUGAY

## DECISIONS (2026-11-26)
- Email: from spreadsheet column
- Approvals: Registration window #1 (Review) + #2 (Confirm Account Creation), plus Save Profile
- PWD: spreadsheet has PWD ID Number column; if filled -> check PWD, fill pwdnum (+ PWD Category column)
- Parents & spouse names: optional columns
- Occupation: default "Others" (=72) when blank or not in list; Religion: Roman Catholic; Blood Type: Unknown
- Province/City/Barangay: copy full cascade from site endpoints
  POST /showCity {provinceCode,_token} -> [{cityCode,cityDescription}]
  POST /showBarangay {cityCode,_token} -> [{barangayCode,barangayDescription}]
  Barangay names are mixed case (e.g. "Sabnangan"); city names UPPERCASE
- DEFAULTS when spreadsheet cell is blank: Height=169 (cm), Weight=60 (kg), Complexion=Fair (2), Occupation=Others (72), Educational Attainment=Senior High School Graduate (7)
- CONFIRMED: PWD Category column in spreadsheet (dropdown: Cancer, Hearing Disablility, Intellectual Disablility, Learning Disablility, Mental Disablility, Physical Disablity, Rare Disorder, Speech Language and Communication Disability, Visual Disability)

## Page 5: Profile summary (/profile) — after Save Profile
- Shows name, email, birthday, gender, address (e.g. "98 SCHETELIG AVE Barangay IV-A (Pob.), SAN PABLO CITY - LAGUNA")
- Popup: "Secure Your Account" 2FA prompt -> click "Remind Me Later" (DO NOT enable 2FA: OTP would block automation)
- Menu: Edit Profile (/view/Applicant) | Clearance Application (/appointment) | Transaction History (/viewTransaction) | Certification

## Page 6: Application of Clearance (/appointment) — 3-step wizard
### Step 1. Select Appointment
| Field | id | Type | Options |
|---|---|---|---|
| Purpose* | purpose | select | General=0, LTOPF Application=1, SOSIA=2 |
| Police Station* | pstation | select (1,894) | "<Station>, <PPO>" e.g. "Adams PS, ILOCOS NORTE PPO" |
| Date | FullCalendar (.calendarapp-content) | calendar | AM/PM slot events appear after station selected |
- Buttons: Previous | Next
### Step 2. Clearance Fee
- Payment channels: LandBank, GCASH (+P10 convenience fee)
- National Police Clearance 150.00, Discount(20%) 30.00, Total 120.00 (observed on this account)
### Step 3. Save Appointment
- Notes: after SAVE APPOINTMENT -> PAYMENT PAGE with REFERENCE NUMBER; "Click here to Pay"
- Claim within 15 days after appointment else payment forfeited
- Save Appointment = APPROVAL CHECKPOINT (irreversible). PAYMENT = HUMAN ONLY.
- DECISION: Purpose from spreadsheet dropdown (General / LTOPF Application / SOSIA)
- DECISION: Police Station spreadsheet dropdown with 2 options only:
  "Cabuyao PS, LAGUNA PPO" = 043404000 ; "San Pablo City PS, LAGUNA PPO" = 043424000
  (beware "San Pablo PS, ISABELA PPO" and "San Pablo MPS, ZAMBOANGA DEL SUR PPO" — must match exact text/value)
- DECISION: pick the EARLIEST available schedule
- Calendar (FullCalendar month view): each available day has 2 events "AM <n> slots" and "PM <n> slots" (.fc-event inside td[data-date=YYYY-MM-DD])
  - BLUE rgb(55,136,216) = available; RED #ff0000 = the slot CURRENTLY SELECTED by click (eventClick sets schedule_id = event.id)
  - AM = 8:00 AM to 12:00 PM ; PM = 1:00 PM to 5:00 PM
  - On click: success toast 'Schedule of Appointment: <Mon DD, YYYY> <time>' and #dateschedule updated
  - Next is blocked unless purpose, pstation and schedule_id are set (errors: 'Please select purpose', 'Please select police station', 'Please schedule in calebdar')
  - Weekends/holidays: no events
  - Observed San Pablo City PS 2026-11-26: AM 28, PM 62; 11-27: AM 72, PM 73; 12-01: AM 69, PM 74 ...
- NOTE T&C: "Failure to pay two banking days before scheduled appointment = cancellation" -> verify impact on picking near dates
- DECISION (final): EARLIEST-SLOT RULE = first BLUE event starting TODAY (date >= today), AM before PM, then next days, then next month.
  Skip a slot whose start time has already passed (AM after 8:00 AM, PM after 1:00 PM on today's date) — the site still shows them blue.
- Step 2 (Clearance Fee) is info only: no inputs. Click Next -> Step 3.
### Step 3 (observed)
- Summary panel: Police Station, Station Address (blank), Schedule of Appointment "<Mon DD, YYYY> <8:00 AM to 12:00 PM | 1:00 PM to 5:00 PM>", Clearance Fee
- No inputs. Buttons: Previous | Save Appointment (APPROVAL CHECKPOINT #4, irreversible)
- After save: PAYMENT PAGE with REFERENCE NUMBER, "Click here to Pay" (HUMAN). Verify payment in TRANSACTION HISTORY.
- Bring: reference number, 1 valid ID, official receipt to station (photo + fingerprint)
- Errors in printed clearance are NOT reprinted -> must re-apply (another payment) => strict approval
- Save Appointment opens SweetAlert: "Are you sure you want to save your appointment? You won't be able to revert this!" [Save | Cancel]
- After Save -> redirect /viewTransaction + "Appointment Successfully Saved!" [OK]

## Page 7: Transaction History (/viewTransaction)
Per transaction card: Status (PENDING), Reference # (e.g. 20261126O98BLQGBJ1), Payment Channel (LandBank of the Phils.),
Amount To Pay (P 120.00), Appointment Date ("Nov 27, 2026 / 8:00 AM to 12:00 PM"), Police Station ("San Pablo City PS - LAGUNA PPO"), Application (Appearance)
Buttons: Click Here To Pay | For More Payment Option | Change Police Station / Appointment Date | Print Transaction Details
- Online payment only. PAYMENT = HUMAN.
- APP SCRAPES: Reference #, Status, Amount, Appointment Date, Station -> write back to spreadsheet
- After "Appointment Successfully Saved!" click OK.

## Page 8: Payment (HUMAN ONLY)
- Button "Click here to Pay for More Payment Option" -> modal "Select Payment Method":
  - Landbank of the Philippines (Pay via iAccess and other payment options)
  - GCash (Pay via GCash Mobile Wallet, +P10 fee)
  - Cancel
- App stops here; encoder/applicant pays. Afterwards app can re-check Transaction History status (PENDING -> PAID?) and update spreadsheet.

## Spreadsheet template
- File: PNP_Clearance_Encoding_Template.xlsx — sheets: Paano Gamitin | Encode | Lists | Cities | Barangays
- Master lists copied 2026-11-26: 84 province names, 1,644 province/city pairs, 42,142 barangays (with PSGC codes)
- Cascading dropdowns: City via OFFSET/MATCH on Cities!A:B; Barangay via key "Province|City" on Barangays!A:B

## App (2026-11-26)
- Playwright (Python) app for Windows: PNP-Encoder.zip = pnp_encoder.py, install.bat, run.bat, README.txt, template xlsx
- Encoder clicks the site's own irreversible buttons (approvals #1-#4); app shows a side panel with spreadsheet data, REJECT, STOP, "May account na"
- Status flow in Excel: Pending -> Account Created -> Profile Saved -> Appointment Saved (Error / Skipped)
- Tested end-to-end against a mock of the site (same selectors); NOT yet tested on the live site
