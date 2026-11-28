IMPORTANT: First pull the latest changes from GitHub and keep every existing PNP Auto Encoder feature.

Several encoder PCs per branch will run the desktop PNP runner at the same time. Add an **atomic claim/lock** so that one applicant can only be processed by ONE PC. Do NOT change pricing, finance, ledger, payroll or `encodingStatus`. Keep `GET /api/pnp-runner/queue` working (older runners still use it).

## 1. MySQL (src/server/pnpApplicantsRepo.ts)
Add columns safely on startup (check `information_schema.COLUMNS` first, like the approval columns):
```sql
locked_by VARCHAR(80) NULL,
locked_until DATETIME NULL,
attempts INT NOT NULL DEFAULT 0
```
Add index `(automation_approved, stage, is_complete, branch, locked_until)`. Keep the in-memory fallback in sync.

## 2. Runner API (token auth exactly like the other /api/pnp-runner routes; no cookies/CSRF/session)
**`POST /api/pnp-runner/claim`** body `{ runnerId, branch?, days?, includeErrors? }`
- `runnerId` required (max 80 chars).
- Eligible rows: same filters as the queue (`automation_approved = 1`, `is_complete = 1`, `tx_date >= today - days`, stage in PENDING/ACCOUNT_CREATED/PROFILE_SAVED (+ERROR when includeErrors), branch filter, linked transaction not deleted) AND (`locked_by IS NULL` OR `locked_until < NOW()` OR `locked_by = runnerId`).
- Claim atomically: select up to 5 candidate ids ordered by `tx_date, created_at`; for each, run
  `UPDATE primadz_pnp_applicants SET locked_by = ?, locked_until = DATE_ADD(NOW(), INTERVAL 15 MINUTE), attempts = attempts + 1 WHERE id = ? AND (locked_by IS NULL OR locked_until < NOW() OR locked_by = ?) AND <eligibility conditions>`
  and take the first one where `affectedRows = 1`. This guarantees two PCs never get the same row.
- Response: `{ success: true, item: <exactly the same object shape as one item of GET /api/pnp-runner/queue> }` or `{ success: true, item: null }` when nothing is available.

**`POST /api/pnp-runner/result`** — add optional `runnerId` to the existing body:
- If the row is locked by a DIFFERENT runnerId and `locked_until >= NOW()` → 409 `{ success:false, error:'Locked by another runner.' }`.
- Otherwise save as today. For stages ACCOUNT_CREATED / PROFILE_SAVED extend `locked_until` by 15 minutes. For APPOINTMENT_SAVED, ERROR, SKIPPED clear `locked_by` and `locked_until`.
- Keep the 404 for deleted/unknown ids and the response shape unchanged.

**`POST /api/pnp-runner/release`** body `{ id, runnerId }` — clears the lock only if `locked_by = runnerId` (otherwise just return success:true, released:false).

**`GET /api/pnp-runner/queue`** — exclude rows that are locked by someone (`locked_until >= NOW()`); otherwise unchanged.

## 3. Encoders Hub → PNP Auto Encoder tab
- Show "🔒 Ine-encode ng <locked_by>" next to the stage while `locked_until` is in the future.
- Show `attempts` (e.g. "Subok: 2") when attempts > 1.
- Add a small **"Alisin ang lock"** action (with the existing employee PIN confirmation modal) for rows locked longer than 15 minutes, calling a new staff route `POST /api/pnp/applicants/:id/unlock` (session auth, branch-scoped, PIN verified server-side, audit-logged).
- Approving an ERROR row again (existing approve route) must also clear the lock.
- Broadcast `pnp:applicant-updated` after claim, result, release and unlock so the tab updates live.

## 4. Checks
- Tests in `src/server/pnpAutoEncoder.test.ts`: two runners claiming at the same time get different rows; an expired lock can be re-claimed; result from a different runner → 409; final stages clear the lock; release only by owner; queue excludes locked rows.
- Run `npm run lint` and `npm run build` and fix every error.
- Commit with message "feat(pnp): claim/lock para sa maraming runner PC" and push to GitHub.
