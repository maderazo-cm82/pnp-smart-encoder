You are working on the PRIMADZ ERP app in this project (React 19 + Vite frontend, Express `server.ts` backend, MySQL via `mysql2/promise`, deployed on Hostinger Node.js). Add a "PNP Auto Encoder" feature. Follow the existing code style, auth helpers (`requireAuthenticatedStaff`, branch scoping, CSRF middleware), MySQL connection pool and Socket.IO broadcast patterns already used in `server.ts`. Do NOT change pricing, finance, ledger, payroll, `encodingStatus`, or any existing transaction fields/behaviour. Commit everything to GitHub when done.

## Goal
Cashiers encode the extra data needed for the PNP National Police Clearance website (pnpclearance.ph) directly in the POS. The data is saved in a NEW dedicated MySQL table. An external desktop program (a Python/Playwright "runner" on the encoder's PC) pulls pending applicants from the ERP through a token-protected API, encodes them on pnpclearance.ph, and pushes the result (stage, reference number, appointment) back to the same MySQL table.

## 1. MySQL table (create on startup with `CREATE TABLE IF NOT EXISTS`, same place the other `primadz_*` tables are created)
```sql
CREATE TABLE IF NOT EXISTS primadz_pnp_applicants (
  id VARCHAR(64) PRIMARY KEY,               -- same as the POS transaction id
  transaction_id VARCHAR(64) NOT NULL,
  branch VARCHAR(32) NOT NULL,              -- SAN_PABLO | CABUYAO
  tx_date VARCHAR(10) NOT NULL,             -- YYYY-MM-DD (Manila business date)
  email VARCHAR(190) NOT NULL,
  full_name VARCHAR(255) NOT NULL DEFAULT '',
  stage VARCHAR(32) NOT NULL DEFAULT 'PENDING',  -- PENDING | ACCOUNT_CREATED | PROFILE_SAVED | APPOINTMENT_SAVED | ERROR | SKIPPED
  is_complete TINYINT(1) NOT NULL DEFAULT 0,
  missing_fields TEXT NULL,
  profile_json LONGTEXT NOT NULL,           -- JSON of the PnpProfile below
  reference_number VARCHAR(64) NULL,
  appointment VARCHAR(120) NULL,
  amount_to_pay VARCHAR(32) NULL,
  payment_status VARCHAR(32) NULL,
  encoder VARCHAR(80) NULL,
  remarks VARCHAR(500) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_pnp_stage (stage, is_complete, branch, tx_date),
  INDEX idx_pnp_tx (transaction_id)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```
Store the PNP data ONLY in this table (not inside the transaction payload). Never store a password in this table.

## 2. PnpProfile (TypeScript type, put in `src/types/index.ts`)
```ts
export interface PnpProfile {
  firstName: string; middleName?: string; lastName: string; qualifier?: string;  // UPPERCASE
  sex: 'Male' | 'Female' | '';
  civilStatus: string;            // Single | Married | Legally Seperated | Widow | Annulled  (exact spelling)
  birthDate: string;              // MM/DD/YYYY
  birthCertNo?: string;
  pwdIdNumber?: string; pwdCategory?: string;
  firstTimeJobSeeker: boolean;    // true when the NPC type selected is FTJ
  nationality: string;            // default FILIPINO
  birthPlace: string;             // exact option text, e.g. "SAN PABLO CITY, LAGUNA" or "OTHER COUNTRY"
  birthPlaceOtherCountry?: string;
  houseNo: string;                // House No/Building/Street, max 100
  province: string; city: string; barangay: string;   // exact text from address.json
  mobileNumber: string;           // 09XXXXXXXXX
  telephone?: string;
  heightCm: string; weightKg: string;   // defaults "169" and "60"
  complexion: string;             // Light | Fair | Medium | Olive | Brown (default Fair)
  identifyingMarks?: string;
  bloodType: string;              // A+ A- B+ B- AB+ AB- O+ O- Unknown
  religion: string;
  educationalAttainment: string;  // default "Senior High School Graduate"
  occupation: string;             // default "Others"
  fatherGivenName?: string; fatherMiddleName?: string; fatherSurname?: string;
  motherGivenName?: string; motherMiddleName?: string; motherSurname?: string;
  spouseGivenName?: string; spouseMiddleName?: string; spouseSurname?: string;
  purpose: string;                // General | LTOPF Application | SOSIA (default General)
  policeStation: string;          // "Cabuyao PS, LAGUNA PPO" | "San Pablo City PS, LAGUNA PPO"
  complete: boolean;
  missingFields?: string[];
}
```

## 3. Dropdown data files
Use `public/pnp/lists.json` and `public/pnp/address.json` (I will upload them if they are not in the project). Load them lazily with `fetch('/pnp/lists.json')` and `fetch('/pnp/address.json')` only when the PNP section is shown.
- `lists.json` keys: `qualifier, civilstatus, pwd_category, nationality, birthplace, complexion, bloodtype, religion, educationlevel, occupation, purpose, pstation` (arrays of exact option texts).
- `address.json` shape: `{ "<PROVINCE>": { "<CITY/MUNICIPALITY>": ["<Barangay>", ...] } }`.
Values must be saved EXACTLY as the option text (the runner selects options by text on pnpclearance.ph).

## 4. POS UI (`src/components/QuickPos.tsx`)
Add a new collapsible card "PNP Clearance Details (para sa Auto Encoder)" right after the Customer Form card. Show it only when an NPC type is selected and it is NOT a Payment Services or Error transaction. Put the form in its own component `src/components/PnpDetailsSection.tsx` and helpers in `src/utils/pnpProfile.ts`.
- Reuse First/Middle/Last Name, Qualifier, Birthday (MM/DD/YYYY) and Contact Number from the existing Customer Form; do not ask for them again.
- Fields: Sex*, Civil Status*, Nationality* (default FILIPINO), Birth Cert Reg #, Birth Place* (searchable input with datalist from `birthplace`, must match a list item; if "OTHER COUNTRY" show "Bansang Sinilangan"*), House No/Building/Street*, Province* → City/Municipality* → Barangay* (cascading selects from address.json; changing a parent clears children), Height cm* (169), Weight kg* (60), Complexion* (Fair), Blood Type*, Religion*, Educational Attainment* (Senior High School Graduate), Occupation* (Others), Identifying Marks, Telephone, PWD ID Number (max 15) + PWD Category (required only when PWD ID has a value), Purpose* (General), Police Station* (default by branch: CABUYAO → "Cabuyao PS, LAGUNA PPO", SAN_PABLO → "San Pablo City PS, LAGUNA PPO"), and a collapsible "Magulang at Asawa (optional)" with father/mother/spouse given, middle, surname.
- First Time Job Seeker is read-only, derived from the selected NPC type (FTJ = yes).
- Show a badge "Kumpleto" (green) or "N kulang" (amber) plus the list of missing fields. Do NOT block recording the transaction when incomplete; incomplete records are saved with `is_complete = 0` and are not pulled by the runner.
- Uppercase names and houseNo before saving. Labels and messages in Tagalog/Taglish like the rest of the POS.
- After a successful "Confirm & Record Transaction", for every recorded POLICE_CLEARANCE item, call `POST /api/pnp/applicants` (authenticated staff) with `{ transactionId, branch, txDate, email, fullName, profile }`. Then reset the PNP form to defaults. If the call fails, show a non-blocking warning toast and retry once.

## 5. Staff API (session-authenticated, branch-scoped like other transaction routes)
- `POST /api/pnp/applicants` — upsert into `primadz_pnp_applicants` (id = transactionId). Server recomputes `is_complete`/`missing_fields` from the profile. Do not overwrite `stage`, `reference_number` or result columns on update unless stage is still PENDING.
- `PATCH /api/pnp/applicants/:id` — edit the profile (allowed only while stage is PENDING or ERROR; resets stage to PENDING when it was ERROR).
- `GET /api/pnp/applicants?branch=&from=&to=&stage=` — list for the Encoders Hub.
Add a small "PNP Auto Encoder" panel in the Encoders Hub (`EncoderPortal.tsx`) listing today's applicants with stage badge, reference number, appointment, remarks, and an Edit button that opens PnpDetailsSection prefilled (only when PENDING/ERROR).

## 6. Runner API (token auth, NO session) — keep this contract EXACTLY, the desktop runner already uses it
Enabled only if env `PNP_RUNNER_TOKEN` is set (min 24 chars); otherwise return 503. Compare header `X-PNP-Runner-Token` with `crypto.timingSafeEqual`; wrong token → 401 `{ success:false, error:'Invalid PNP runner token.' }`. These routes must not require cookies/CSRF.

`GET /api/pnp-runner/queue?branch=SAN_PABLO|CABUYAO&days=14&includeErrors=0|1`
Rows where `is_complete = 1`, `tx_date >= today - days`, stage in (PENDING, ACCOUNT_CREATED, PROFILE_SAVED) (+ ERROR if includeErrors=1), the linked transaction is not deleted, ordered oldest first. Response:
```json
{ "success": true, "count": 1, "items": [ {
  "id": "<id>", "date": "YYYY-MM-DD", "branchId": "SAN_PABLO",
  "customerName": "...", "customerEmail": "juan.dc95@primadz.com",
  "pnpProfile": { ...PnpProfile... },
  "pnpResult": { "stage": "PENDING", "referenceNumber": null, "appointment": null, "remarks": null }
} ] }
```

`POST /api/pnp-runner/result` with JSON body
`{ "id", "stage", "referenceNumber", "appointment", "amountToPay", "paymentStatus", "encoder", "remarks" }`
Validate stage against the 6 allowed values; clip strings (64/120/32/32/80/500 chars); ignore empty strings for referenceNumber/appointment/amountToPay/paymentStatus/encoder (keep previous values); `remarks` empty clears it. Update the row, then broadcast a Socket.IO event (e.g. `pnp:applicant-updated`) so the Encoders Hub refreshes live. Response `{ success: true, id, pnpResult: {...} }`.

## 7. Rules
- Use parameterized queries only. Never log profile data or tokens.
- Do not add the PNP password anywhere in the ERP (the runner keeps it locally).
- Run `npm run lint` and `npm run build`; fix all type errors.
- Commit with message "feat(pnp): PNP Auto Encoder (POS details, MySQL table, runner API)" and push to GitHub on a new branch `feat/pnp-mysql`.
- Tell me the env var to add on Hostinger: `PNP_RUNNER_TOKEN`.
