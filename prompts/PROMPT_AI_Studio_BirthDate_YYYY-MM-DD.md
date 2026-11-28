IMPORTANT: First pull the latest changes from GitHub and keep all existing PNP Auto Encoder features.

Standardize the PNP Auto Encoder birth date to **YYYY-MM-DD** (ISO format, e.g. `1982-10-08`) everywhere it is stored or sent. Do NOT change how the POS Customer Form birthday dropdowns work, and do NOT touch pricing, finance, ledger, payroll or `encodingStatus`.

## 1. Profile format (src/types/index.ts, src/utils/pnpProfile.ts)
- Change the `PnpProfile.birthDate` comment/type doc to `// YYYY-MM-DD`.
- Replace `normalizeBirthDateToMmDdYyyy` with `normalizeBirthDateToYyyyMmDd(value)` that accepts all of these inputs and always returns zero-padded `YYYY-MM-DD` (or `''` when invalid):
  `YYYY-MM-DD`, `YYYY-M-D`, `YYYY/MM/DD`, `MM/DD/YYYY`, `M/D/YYYY`, `MM-DD-YYYY`, ISO timestamps like `1982-10-08T00:00:00.000Z` (take the date part only; do not shift by timezone), and JS `Date` objects (use the Manila date).
- Validate that it is a real calendar date (reject 2026-02-30) and not in the future (Manila date). Missing-field label stays "Birthday".
- Use the new function in `normalizePnpProfileForSave`, `mergePnpProfileWithSharedFields`, and `validatePnpProfile`. Keep reading old MM/DD/YYYY values correctly (they must be converted, not rejected).

## 2. Display
- In `PnpDetailsSection`, `PnpAutomateConfirmModal` and `PnpAutoEncoderPanel`, show the birth date as `YYYY-MM-DD`.
- In the confirmation modal, show it as `YYYY-MM-DD (Okt 08, 1982)` so staff can double-check the month and day.

## 3. MySQL data (src/server/pnpApplicantsRepo.ts)
- When reading `profile_json` (mapRowToRecord / parseProfileJson), normalize `birthDate` to `YYYY-MM-DD` so old rows saved as MM/DD/YYYY are returned in the new format.
- On server startup, after the table/column migration, run a one-time safe migration: for rows where `JSON_UNQUOTE(JSON_EXTRACT(profile_json, '$.birthDate'))` matches `MM/DD/YYYY`, rewrite only that field to `YYYY-MM-DD` using `JSON_SET`. Use parameterized queries and log only the number of rows updated (no personal data).

## 4. Runner API contract
- `GET /api/pnp-runner/queue` must send `pnpProfile.birthDate` as `YYYY-MM-DD`. Keep every other field and the response shape exactly the same. (The desktop runner converts it to MM/DD/YYYY itself, because pnpclearance.ph's date picker requires MM/DD/YYYY.)

## 5. Tests and checks
- Update `src/server/pnpAutoEncoder.test.ts` for the new format, including conversions from MM/DD/YYYY, M/D/YYYY, ISO timestamp, and rejection of invalid/future dates.
- Run `npm run lint` and `npm run build` and fix every error.
- Commit with message "fix(pnp): birth date YYYY-MM-DD sa profile, MySQL at runner API" and push to GitHub.
