IMPORTANT: First pull the latest changes from GitHub and keep every existing PNP Auto Encoder feature.

pnpclearance.ph now shows the mobile number field with a fixed leading zero mask ("0__________"). For the **PNP Auto Encoder only**, store and send the mobile number **without the leading 0** (10 digits, starting with 9, e.g. `9123564879`). Do NOT change the POS Customer Form contact number, the customers database, receipts, SMS, or any other module — only the PNP profile.

## 1. src/utils/pnpProfile.ts
- Add `normalizePnpMobile(value)`: keep digits only; accept `09XXXXXXXXX`, `9XXXXXXXXX`, `+639XXXXXXXXX`, `639XXXXXXXXX`; always return the last 10 digits when they start with 9 (e.g. `9123564879`), otherwise `''`.
- Use it in `normalizePnpProfileForSave`, `mergePnpProfileWithSharedFields` (when copying the POS contact number into the PNP profile), validation and the approval fingerprint.
- Validation: required, must match `^9\d{9}$`; error label "Mobile Number (9XXXXXXXXX)".

## 2. UI
- In `PnpDetailsSection`, the confirmation modal and the PNP Auto Encoder tab, display it as **`0` + number** in a muted prefix, e.g. a fixed grey "0" box followed by `9123564879`, so staff still recognise the number. If there is an editable mobile field in the PNP card, show the fixed "0" prefix outside the input and allow only 10 digits starting with 9 inside it.

## 3. Server + MySQL (src/server/pnpApplicantsRepo.ts)
- Normalize `profile.mobileNumber` with the same rule on save and when reading old rows (so existing `09…` values are returned as `9…`).
- One-time safe migration on startup: for rows where `JSON_UNQUOTE(JSON_EXTRACT(profile_json,'$.mobileNumber'))` matches `^09[0-9]{9}$`, rewrite only that field to the last 10 digits with `JSON_SET`. Parameterized queries; log only the number of rows updated.

## 4. Runner API
- `GET /api/pnp-runner/queue` and `POST /api/pnp-runner/claim` send `pnpProfile.mobileNumber` as 10 digits (`9XXXXXXXXX`). Keep every other field and the response shapes exactly the same. (The desktop runner already accepts both `09…` and `9…` and types it into the masked field.)

## 5. Checks
- Tests: `09123564879`, `+639123564879`, `639123564879`, `9123564879` → `9123564879`; invalid → validation error; old row migrated.
- Run `npm run lint` and `npm run build` and fix every error.
- Commit with message "fix(pnp): mobile number na walang 0 sa umpisa (9XXXXXXXXX)" and push to GitHub.
