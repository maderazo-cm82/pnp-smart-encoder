# Prompt para sa Google AI Studio — First Time Job Seeker na checkbox (puwedeng i-edit)

Kopyahin ang lahat sa ibaba ng linya at i-paste sa Google AI Studio.

---

You are editing the Primadz ERP repo (React 19 + Vite frontend, Express `server.ts`, MySQL). Make only the change below. Do not rename fields, API routes or database columns, and keep all existing tests passing.

## Problem

In the PNP details form, "First Time Job Seeker (FTJ)" is a **read-only** badge that always shows `Hindi`. It cannot be edited.

Root cause:
- `src/components/PnpDetailsSection.tsx` (around the comment `{/* Read-only First Time Job Seeker indicator */}`) only displays `effectiveProfile.firstTimeJobSeeker`.
- In POS mode, `src/components/QuickPos.tsx` always passes `sharedCustomerFields.firstTimeJobSeeker = selectedNpcType === 'FIRST_TIME_JOB_SEEKER'` (two places, around lines 462 and 3217), and `mergePnpProfileWithSharedFields` in `src/utils/pnpProfile.ts` lets that shared value override the profile. So unless the FTJ price button is used, it is always `false`, and nothing the encoder does can change it.

The PNP automation (Smart encoder) already reads `pnpProfile.firstTimeJobSeeker` from `/api/pnp-runner/queue` and `/api/pnp-runner/claim`. When it is `true`, it ticks the "First Time Job Seeker" checkbox on pnpclearance.ph. So the ERP only needs to let the encoder set the value and save it.

## Required change

1. **Replace the read-only badge with a real checkbox** in `PnpDetailsSection.tsx`, for both `mode === 'pos'` and `mode === 'modal'`:
   - Label: `☐ First Time Job Seeker (FTJ) — kapag naka-check, iche-check din ng automation sa pnpclearance.ph`
   - Under it, show a small grey hint: `Kailangan ng Barangay Certification (First Time Jobseeker). Libre ang clearance kapag FTJ.`
   - Disabled only when the form is locked (`draftLocked` / `isPnpDraftLocked`), like the other fields.
   - Use clear green styling when checked, the same as the old `Oo (First Time Job Seeker)` badge.

2. **Make the value editable and saved:**
   - **Modal mode (Encoders Hub):** `onChange` calls `updateField('firstTimeJobSeeker', checked)`.
   - **POS mode:** add state in `QuickPos.tsx`: `const [pnpFtjs, setPnpFtjs] = useState(false);`.
     - When the encoder picks the NPC "FTJ" service (`selectedNpcType` becomes `'FIRST_TIME_JOB_SEEKER'`), set `pnpFtjs` to `true`. When they pick another NPC type, set it to `false`. This is only the starting value; after that, the encoder can tick or untick freely.
     - Pass `firstTimeJobSeeker: pnpFtjs` (instead of `selectedNpcType === 'FIRST_TIME_JOB_SEEKER'`) in **both** places where `sharedCustomerFields` / the PNP draft payload are built.
     - Add an optional prop to `PnpDetailsSection`: `onFirstTimeJobSeekerChange?: (checked: boolean) => void`. In POS mode, the checkbox calls it, and `QuickPos` passes `setPnpFtjs`.
     - Reset `pnpFtjs` to `false` wherever the POS form is cleared (where `setQualifier('')` etc. are reset).
   - When an existing PNP draft or record is loaded back into the POS form, initialise `pnpFtjs` from the saved `profile.firstTimeJobSeeker`.

3. **Saving and the runner:**
   - Make sure `normalizePnpProfileForSave` keeps `firstTimeJobSeeker` as a boolean (it already does: `Boolean(merged.firstTimeJobSeeker)`). Make sure no server code overwrites it from `customerType`.
   - Confirm `mapRecordToRunnerQueueItem` in `src/server/pnpApplicantsRepo.ts` sends `pnpProfile.firstTimeJobSeeker` unchanged (true/false) in the queue and claim responses.
   - `PnpAutomateConfirmModal.tsx` already shows `Oo`/`Hindi` from `profile.firstTimeJobSeeker`; it must now show the edited value.

4. **Price is not changed automatically.** Ticking the checkbox must NOT change the POS service or price. If the checkbox state and the selected NPC service do not match, show a small amber note under the checkbox:
   - Checked but the service is not FTJ: `Paalala: naka-check ang FTJ pero hindi FTJ ang napiling serbisyo/presyo.`
   - Unchecked but the service is FTJ: `Paalala: FTJ ang napiling serbisyo pero hindi naka-check ang FTJ.`

## Tests

- Add tests:
  - `mergePnpProfileWithSharedFields` keeps `firstTimeJobSeeker: true` when the shared field is `true`.
  - `normalizePnpProfileForSave` preserves `true`.
  - The runner queue item for a record saved with `firstTimeJobSeeker: true` has `pnpProfile.firstTimeJobSeeker === true`.
- Run the existing test suite and `npm run build`; both must pass.
- Commit message: `feat(pnp): editable First Time Job Seeker checkbox used by automation`

After the change, use AI Studio's GitHub sync to push to branch `main`.
