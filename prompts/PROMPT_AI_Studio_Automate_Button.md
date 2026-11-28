IMPORTANT: First pull the latest changes from GitHub (they include a SearchableSelect for Birth Place, default Religion "Roman Catholic" / Blood Type "Unknown", and a separate "PNP Auto Encoder" sub-tab in the Encoders Hub). Keep all of those.

Add an employee-approved "Automate" step to the PNP Auto Encoder feature. Follow the existing code style. Do NOT change pricing, finance, ledger, payroll, `encodingStatus`, or the existing transaction recording flow.

## 1. POS button (src/components/PnpDetailsSection.tsx + QuickPos.tsx)
At the bottom of the "PNP Clearance Details" card, before the "Transactions" section, add a full-width button:
**"🤖 I-automate sa PNP Clearance"**
- Disabled (with a tooltip that lists the missing fields) while the PNP details are incomplete, or while Client Email, First Name, Last Name, Birthday or Contact Number in the Customer Form are empty.
- Clicking opens a **confirmation modal** titled "Kumpirmahin ang Auto Encoding":
  - Shows a read-only summary: Email, full name (UPPERCASE), Birthday (MM/DD/YYYY), Sex, Civil Status, Birth Place, full address (House No, Barangay, City, Province), Mobile, PWD ID/Category (if any), First Time Job Seeker (Oo/Hindi), Purpose, Police Station. Highlight name and birthday in yellow with the note "Hindi na mae-edit ang pangalan at birthday sa pnpclearance.ph pagkatapos mag-register."
  - Shows "Inaprubahan ni: <logged-in employee full name>".
  - A required checkbox: "Na-verify ko ang data sa valid ID ng client at pumayag ang client na i-encode ito sa pnpclearance.ph."
  - Buttons: **Kanselahin** and **Kumpirmahin at I-automate** (disabled until the checkbox is checked).
- On confirm: store in the POS state `pnpAutomation = { approved: true, approvedBy: <employee name>, approvedById: <employee id>, approvedAt: <ISO time> }` and show a green badge on the card: "✓ Naka-approve para sa Auto Encode ni <name>" with a small "Bawiin" (undo) link.
- If any PNP field or Customer Form field (name, birthday, email, contact) changes after approval, automatically clear the approval and show "Binago ang data. I-approve ulit."
- When "Confirm & Record Transaction" records a POLICE_CLEARANCE item, send the approval together with the profile in `POST /api/pnp/applicants`: add `automation: { approved, approvedBy, approvedById, approvedAt }`. Reset `pnpAutomation` after recording.
- Recording a transaction WITHOUT approval must still work exactly as today (the applicant is saved but not automated).

## 2. MySQL (src/server/pnpApplicantsRepo.ts)
Add columns to `primadz_pnp_applicants`, safely on startup. Check `information_schema.COLUMNS` first and only run `ALTER TABLE ... ADD COLUMN` for columns that do not exist (do not rely on `ADD COLUMN IF NOT EXISTS`):
```sql
automation_approved TINYINT(1) NOT NULL DEFAULT 0,
approved_by VARCHAR(120) NULL,
approved_by_id VARCHAR(64) NULL,
approved_at DATETIME NULL
```
Add an index on `(automation_approved, stage, is_complete, branch, tx_date)`. Keep the in-memory fallback in sync with these fields.

## 3. Server rules (server.ts + repo)
- `POST /api/pnp/applicants`: if `automation.approved` is true, set `automation_approved = 1`. Use the **authenticated actor** from the session for `approved_by` / `approved_by_id` (do not trust names from the client) and the server time for `approved_at`.
- `PATCH /api/pnp/applicants/:id` (profile edit): reset `automation_approved = 0` when the profile changes.
- New `POST /api/pnp/applicants/:id/approve` (session auth, branch-scoped): sets `automation_approved = 1` with the actor and time; only when `is_complete = 1` and stage is PENDING or ERROR (ERROR goes back to PENDING). New `POST /api/pnp/applicants/:id/unapprove` sets it back to 0 while stage is PENDING.
- **Runner queue** `GET /api/pnp-runner/queue`: return only rows with `automation_approved = 1` (in addition to the existing filters). Keep the response shape exactly the same, and add `approvedBy` and `approvedAt` inside `pnpResult`.
- Broadcast `pnp:applicant-updated` after approve/unapprove like the other routes.

## 4. Encoders Hub → "PNP Auto Encoder" tab (PnpAutoEncoderPanel.tsx)
- Add a column "Auto Encode": "✓ <approvedBy> • <time>" when approved, or a button **"I-approve"** (same confirmation modal as the POS, reusing one shared component `PnpAutomateConfirmModal.tsx`) when not approved and the record is complete; "Bawiin" while PENDING.
- Add summary counters at the top: Naghihintay ng approval, Naka-queue (approved + PENDING), Nasa proseso (ACCOUNT_CREATED/PROFILE_SAVED), Tapos (APPOINTMENT_SAVED), Error.
- Show stages with Tagalog labels: PENDING = "Naghihintay", ACCOUNT_CREATED = "May account na", PROFILE_SAVED = "Naka-save ang profile", APPOINTMENT_SAVED = "Tapos – may Reference #", ERROR = "Error", SKIPPED = "Nilaktawan".

## 5. Checks
- Parameterized queries only; never log profile data or tokens.
- Run `npm run lint` and `npm run build` and fix every error.
- Commit with message "feat(pnp): employee-approved Automate button with confirmation" and push to GitHub.
