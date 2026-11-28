IMPORTANT: First pull the latest changes from GitHub and keep every existing PNP Auto Encoder feature.

Add a **Delete** button with **employee PIN confirmation** to the "PNP Auto Encoder" tab in the Encoders Hub. Follow the existing code style and the existing PIN verification logic used by `POST /api/auth/verify-pin-or-password` (same `timingSafeStringEqual`, `verifyStaffPasswordServer`, `isRateLimited` / `recordAuthFailure` / `clearAuthFailures` helpers). Do NOT change pricing, finance, ledger, payroll, `encodingStatus`, or delete the POS transaction itself.

## 1. UI (src/components/PnpAutoEncoderPanel.tsx + new src/components/PnpDeleteConfirmModal.tsx)
- Add a red trash button **"Burahin"** on every row.
- Clicking it opens a modal "Burahin ang PNP Applicant?" that shows: full name, email, stage (Tagalog label), Reference # (if any), and Approved by.
  - Warning text (red): "Mabubura lang ang record sa PNP Auto Encoder. Hindi mabubura ang POS transaction at ang account sa pnpclearance.ph."
  - Extra warning when stage is ACCOUNT_CREATED or PROFILE_SAVED: "Maaaring ine-encode pa ito ngayon ng runner."
  - Extra warning when stage is APPOINTMENT_SAVED: "May Reference # na ito. Siguraduhing naitala na sa ibang lugar."
  - A required **Dahilan** dropdown: "Maling data", "Duplicate", "Hindi na itutuloy ng client", "Test lang", "Iba pa" (free text required when "Iba pa").
  - A **PIN** input (type=password, inputMode=numeric, autocomplete=off) for the **currently logged-in employee**.
  - Buttons: **Kanselahin** and **Burahin** (disabled until PIN and reason are filled). Show the server error inline (e.g. "Maling PIN").
- After a successful delete: close the modal, remove the row, refresh the counters, and show a short toast "Nabura ang PNP record ni <name>".

## 2. Server (server.ts + src/server/pnpApplicantsRepo.ts)
`DELETE /api/pnp/applicants/:id` with JSON body `{ pin, reason }`:
- `requireAuthenticatedStaff`, `canViewerAccessTransactions`, and branch scoping exactly like the other `/api/pnp/applicants` routes.
- Verify `pin` against the **authenticated actor's own** PIN (or password) on the server. Rate-limit per actor+IP with the existing helpers; wrong PIN → 403 `{ success:false, error:'Maling PIN.' }`; too many attempts → 429.
- `reason` is required (max 200 chars).
- Delete the row from `primadz_pnp_applicants` (parameterized query; keep the in-memory fallback in sync). 404 when not found.
- Write an audit entry using the existing audit log mechanism (`/api/audit-logs` style): action "PNP_APPLICANT_DELETED", applicant id, branch, stage, reference number, reason, actor name/id, time. Do not log the PIN or profile data.
- Broadcast a Socket.IO event `pnp:applicant-deleted` `{ id, branch }` to authorized viewers (same scoping as `pnp:applicant-updated`), and make the panel remove the row live when it receives it (dispatch a window event like the existing `primadz_pnp_applicant_updated`).

## 3. Runner compatibility
- A deleted applicant must simply disappear from `GET /api/pnp-runner/queue`.
- `POST /api/pnp-runner/result` for a deleted id must return **404** `{ success:false, error:'PNP applicant record not found.' }` (the desktop runner treats 404 as "deleted" and skips it). Keep the response shapes of both runner endpoints exactly as they are.

## 4. Rename the POS button
- In the POS "PNP Clearance Details" card, change the button label **"🤖 I-automate sa PNP Clearance"** to **"Encode"** (keep the same icon, colors, disabled rules, tooltip and confirmation modal behaviour).
- Update every related text to match: the confirmation button "Kumpirmahin at I-automate" → **"Kumpirmahin at I-encode"**, and the approved badge "✓ Naka-approve para sa Auto Encode ni <name>" → **"✓ Naka-approve para i-encode ni <name>"**. Do the same for the "I-approve" action in the Encoders Hub modal if it reuses the same text.

## 5. Checks
- Add tests to `src/server/pnpAutoEncoder.test.ts`: correct PIN deletes; wrong PIN → 403 and row still exists; missing reason → 400; other-branch user → 403; runner result after delete → 404.
- Run `npm run lint` and `npm run build` and fix every error.
- Commit with message "feat(pnp): delete PNP applicant with employee PIN confirmation" and push to GitHub.
