# ERP (erp.primadz.com) — Flow Notes

> STATUS (2026-11-26): ACTIVE. ERP ang magiging encoding input para sa PNP Auto Encoder (PR #1, branch feat/pnp-auto-encoder).

## Page 1: Dashboard (/dashboard) — "OPERATIONS PORTAL"
- Page title: "PRIMADZ Document Processing Services - Cashier POS, Encoder Queue & Clearance Accounting"
- Logged-in user menu: "C Christian"
- Section buttons: Customers Database | Pricing and Tariff | Daily Capital Ledger | Export and Upload Database
- Branch distribution card: San Pablo / Cabuyao counts + total transaction visits
- Customers Database view:
  - Filters: Branch select (All Branches / San Pablo Branch / Cabuyao Branch), Date Last Visited (date)
  - Search box: "Search client name, email, alt email, contact, ref..."
  - Buttons: Export CSV | Upload CSV
  - Table columns: CLIENT NAME (+ branch, visit count) | CLIENT EMAIL | CONTACT NUMBER | ACTIONS (Edit, Delete)
  - Paginated 50 per page
- Email pattern seen across customers: <surname, spaces removed>.<initials of given name(s) + middle name><birth year 2 digits, sometimes 4>@primadz.com
  e.g. "dela cruz" -> "delacruz", "de guzman" -> "deguzman"; two given names -> 2 initials

## ROLE OF ERP (per user, 2026-11-26)
- Reference only: how many transactions came in, DTR, payroll, financial expenses.
- NOT the data source for PNP encoding (applicant data comes from the encoding spreadsheet).
- UPDATE: user wants the app to ALSO record each transaction in the ERP. Branches: Cabuyao Branch, San Pablo Branch.

## Page 2: Branch POS (e.g. "SAN PABLO POS") — Customer Form + Record Transaction
Header cards: Cash in drawer (branch), GCash payment received, Total payment received, Tally counter today
(Regular / Senior-PWD / Payment Service / FTJ / NBI Regular / Error)

### Customer Form (<Branch>)
| Field | id | Type | Notes |
|---|---|---|---|
| Client Email | pos-client-email | text | entering email checks old/returning client record; "Generate Email" button builds it |
| Payment Services Transaction | (checkbox) | checkbox | |
| First Name * | pos-client-firstname | text | |
| No Middle Name | (checkbox) | checkbox | |
| Middle Name | pos-client-middlename | text | |
| Last Name * | pos-client-lastname | text | |
| Qualifier / Suffix | pos-client-qualifier | text | free text (Jr., Sr., III) |
| Birthday | pos-client-bmonth / pos-client-bday / pos-client-byear | 3 selects | MM / DD / YYYY (1920-2026) |
| Contact Number | pos-customer-contact | tel | 09171234567 |

### Transactions (<Branch>) — can select up to 2 ("Napiling Transaction: 1 / 2")
1. POLICE CLEARANCE (NPC): Regular - 250 | Senior/PWD - 220 | Payment Service - 200 (online reference payment only) | FTJ - 100
2. NBI CLEARANCE: NBI Regular - 250 | FTJ - 100
- Counter Payment Method: CASH | GCASH
- Payment Channel (San Pablo): select id pos-san-pablo-gateway-select = VYBE | GCASH
- Processed By: logged-in user (e.g. Christian Maala Maderazo)
- Summary: selected transaction(s), paid via, total fee
- Button: Record Transaction  => APPROVAL CHECKPOINT (ERP)

### Registered Clients — <Branch>
- Date filter (Today / Show All Dates); columns: DATE | CLIENT NAME | SERVICE/DESCRIPTION (+ cashier) | PAYMENT CHANNEL
- Actions seen on page: SAVE, LOAD / EDIT, DELETE, "Kopyahin ang Email"

### Proposed mapping from encoding spreadsheet -> ERP
- Branch: Police Station "Cabuyao PS, LAGUNA PPO" -> Cabuyao Branch; "San Pablo City PS, LAGUNA PPO" -> San Pablo Branch (TO CONFIRM)
- NPC type: PWD ID Number filled -> Senior/PWD 220; First Time Job Seeker = YES -> FTJ 100; else Regular 250 (TO CONFIRM; senior not in sheet)
- Payment method / channel: needs spreadsheet column (CASH / GCASH; channel VYBE / GCASH)
- DECISION: Senior Citizen is computed automatically in the spreadsheet (Edad from Birth Date; YES if >= 60).
- Template now has calc columns: Edad, Senior Citizen, ERP Branch, ERP NPC Type (FTJ > Senior/PWD > Regular), ERP Fee (100/220/250),
  plus input columns Counter Payment (CASH/GCASH) and Payment Channel (VYBE/GCASH).

## Main Menu ("Open Main Menu & Profile Settings" button, top right)
- User card: name, email, Role (e.g. Supervisor)
- MAIN MENU NAVIGATION: Central Dashboard | San Pablo POS | Cabuyao POS | Encoders Hub | Printing and Insurance Services | Human Resource Portal | Finance | Operations
- ACCOUNT SETTINGS: My Page (Personal Info, DTR, Payslip, Requests & Security) | Log Out

## Cabuyao POS
- Same Customer Form fields/ids as San Pablo POS.
- Differences: Payment Service = 180 (San Pablo = 200); NO Payment Channel select (VYBE/GCASH select exists only in San Pablo POS).
- Regular 250, Senior/PWD 220, FTJ 100, NBI Regular 250, NBI FTJ 100 (same).

- DECISION (confirmed): Police Station "Cabuyao PS, LAGUNA PPO" -> Cabuyao POS; "San Pablo City PS, LAGUNA PPO" -> San Pablo POS.

## PNP Auto Encoder integration (PR #1 sa maderazo-cm82/primadz-blends)
- Repo ng ERP: maderazo-cm82/primadz-blends (React + Express server.ts + MySQL payload_json, Hostinger Node.js)
- POS: "PNP Clearance Details" section kapag NPC (src/components/PnpDetailsSection.tsx, src/utils/pnpProfile.ts)
  -> transaction.pnpProfile {..., complete, missingFields}; transaction.pnpResult {stage, referenceNumber, appointment, amountToPay, paymentStatus, encoder, remarks}
- Data: public/pnp/lists.json, public/pnp/address.json
- API: GET /api/pnp-runner/queue?branch=&days=14 ; POST /api/pnp-runner/result ; header X-PNP-Runner-Token = env PNP_RUNNER_TOKEN (off kapag wala)
- Runner config.json: source=erp, erp_url, runner_token, pnp_password (fixed: per user), branch, encoder_name
- Hindi binabago ng runner ang encodingStatus o finance fields.
- Kulang pa: pag-edit ng pnpProfile pagkatapos ma-record; pagpapakita ng PNP status sa Encoders Hub.
