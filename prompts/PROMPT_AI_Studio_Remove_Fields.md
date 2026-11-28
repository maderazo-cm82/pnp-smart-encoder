IMPORTANT: First pull the latest changes from GitHub and keep every existing PNP Auto Encoder feature.

Remove two optional fields from the PNP Auto Encoder feature. Do NOT change pricing, finance, ledger, payroll, `encodingStatus`, or any other field.

## Remove these fields completely
1. **Identifying Marks** (`identifyingMarks`)
2. **Telephone** (`telephone`)

## Where
- `src/components/PnpDetailsSection.tsx`: remove both inputs and their labels from the "PNP Clearance Details" card (POS and the Encoders Hub edit modal). Re-balance the grid so there is no empty gap.
- `src/components/PnpAutomateConfirmModal.tsx` and `src/components/PnpAutoEncoderPanel.tsx`: remove them from any summary or detail view.
- `src/types/index.ts`: remove `identifyingMarks` and `telephone` from `PnpProfile`.
- `src/utils/pnpProfile.ts`: remove them from the default profile, normalization, validation and the approval fingerprint.
- `src/server/pnpApplicantsRepo.ts`: when saving or reading `profile_json`, drop these two keys if present (old rows may still contain them). No MySQL schema change is needed.
- `src/server/pnpAutoEncoder.test.ts`: update tests.

## Runner API
`GET /api/pnp-runner/queue` simply no longer includes these two keys inside `pnpProfile`. Keep every other field and the response shape exactly the same.

## Checks
- Run `npm run lint` and `npm run build` and fix every error.
- Commit with message "chore(pnp): alisin ang Identifying Marks at Telephone" and push to GitHub.
