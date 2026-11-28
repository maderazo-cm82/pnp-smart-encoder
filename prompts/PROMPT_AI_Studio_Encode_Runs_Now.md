IMPORTANT: First pull the latest changes from GitHub and keep every existing PNP Auto Encoder feature (approval, claim/lock, delete with PIN, YYYY-MM-DD birth dates, etc.).

## Observed bug to fix (trial with 2 computers)
The employee clicked **Encode on PC1** in erp.primadz.com, but the **automation ran on PC2** (any runner of the branch could claim it). The automation MUST run on the PC of the **employee whose ERP account is logged in** when Encode is clicked, because that employee must handle the payment QR. Each desktop runner tells the ERP which ERP username is on duty at that PC.

Goal: when the employee clicks **"🤖 Encode"** in the POS and confirms, the automation must **start immediately on that employee's own PC** (the desktop runner) and run until the payment-method selection. Today the applicant is only saved when "Record Transaction" is pressed; change that as described below. Do NOT change pricing, finance, ledger, payroll, `encodingStatus`, or the transaction recording flow itself.

## 1. Runner PCs (heartbeat + list)
- New table `primadz_pnp_runners` (create on startup like the other PNP tables; keep an in-memory fallback):
  `runner_id VARCHAR(80) PRIMARY KEY, branch VARCHAR(32) NULL, erp_user VARCHAR(120) NULL, encoder VARCHAR(120) NULL, busy TINYINT(1) NOT NULL DEFAULT 0, version VARCHAR(32) NULL, last_seen DATETIME NOT NULL`.
- New runner route (same token auth as the other `/api/pnp-runner/*` routes, no session/CSRF): **`POST /api/pnp-runner/heartbeat`** body `{ runnerId, branch, erpUser, encoder, busy, version }` → upsert with `last_seen = NOW()`; respond `{ success: true }`. The desktop runner already calls this every few seconds while idle and every 30 s while busy, and ignores a 404. `POST /api/pnp-runner/claim` now also receives `erpUser`; update the runner row from it too.
- Staff routes (session auth):
  - **`GET /api/pnp/runners?branch=`** (branch-scoped) → runners with `last_seen` within 90 seconds: `{ runnerId, branch, erpUser, encoder, busy, lastSeen }` (for the Encoders Hub).
  - **`GET /api/pnp/runners/mine`** → the online runner(s) whose `erp_user` equals the **logged-in actor's username** (case-insensitive; also accept the actor's employee id).

## 2. Target PC = PC of the logged-in ERP account (automatic, no manual choice)
- When Encode is confirmed, the **server** chooses the target runner: the online runner (heartbeat within 90 s) of the same branch whose `erp_user` matches the **session actor**. If several match, use the most recent heartbeat. Never trust a runner id sent by the browser for this.
- In the Encode confirmation modal (`PnpAutomateConfirmModal`) show a read-only line from `GET /api/pnp/runners/mine` (refresh every 10 s while open): **"Tatakbo sa: 🟢 SP-PC1 (naka-login: juan)"** (🟡 and "may ginagawa" when busy).
  - If no runner is online for this account: red message **"Walang naka-online na PNP-Encoder para sa account mo (<username>). Buksan ang run.bat at i-type ang ERP username mo."** and disable the confirm button.
  - If a runner dropdown or a "Ang PC na ito" localStorage setting already exists from an earlier change, remove it.

## 3. POS: "Encode" starts the automation right away
On **"Kumpirmahin at I-encode"**:
1. Immediately call `POST /api/pnp/applicants` with a NEW client-generated id `pnpdraft-<uuid>`, `transactionId: null`, `branch`, `txDate` (Manila today), `email`, `fullName`, `profile`, `automation: { approved: true }`. The server sets `automation_approved = 1` with the session actor (as today) and sets `target_runner_id` from the logged-in account (section 2). Return 409 with the Tagalog message above when no runner is online for that account.
2. Store the returned id in POS state as `pnpDraftId` and show a live status chip on the PNP card: "⏳ Tumatakbo sa SP-PC1 → Naghihintay / May account na / Naka-save ang profile / Tapos – Ref # … / Error: …" (listen to the existing `pnp:applicant-updated` socket event for that id).
3. Lock the PNP form and the Customer Form name/birthday/email fields while the draft is in progress (stage not ERROR), with a small "Kanselahin" link that uses the existing delete-with-PIN flow.

When the cashier later presses **"Record Transaction"** for a POLICE_CLEARANCE item and `pnpDraftId` exists: do NOT create a second applicant. Call a new route **`POST /api/pnp/applicants/:id/link-transaction`** `{ transactionId }` (session auth, branch-scoped) that sets `transaction_id` on the draft, then clear `pnpDraftId`. If there is no `pnpDraftId` (Encode not used), keep today's behaviour.

## 4. Server changes for drafts and targeting (src/server/pnpApplicantsRepo.ts + server.ts)
- Allow `transaction_id` to be NULL and add `target_runner_id VARCHAR(80) NULL` (safe migrations with `information_schema` checks).
- **Claim** (`POST /api/pnp-runner/claim`): a row with `target_runner_id` may only be claimed by that runner, EXCEPT when that runner has not sent a heartbeat for more than 2 minutes (then any runner of the same branch may claim it). Rows with a target are returned before rows without one. Keep everything else (atomic UPDATE, locks, response shape) exactly the same.
- The "linked transaction not deleted" filter must ignore rows whose `transaction_id` is NULL.
- Encoders Hub "PNP Auto Encoder" tab: show "PC: <target_runner_id> (<erp_user>)" and a "Walang transaksyon pa" badge for drafts without a linked transaction; add a small "Online PCs" list (runner, ERP user, busy, last seen).

## 5. Checks
- Tests: Encode by user "juan" targets the runner whose erpUser is "juan" and is never claimed by another runner while that runner is online; no online runner for the user → 409; stale runner (>2 min) → claimable by another runner of the branch; heartbeat upsert; runners list hides stale runners; link-transaction sets the id; a draft without transaction is not filtered out of the queue.
- Run `npm run lint` and `npm run build` and fix every error.
- Commit with message "feat(pnp): Encode runs on the PC of the logged-in ERP account" and push to GitHub.
