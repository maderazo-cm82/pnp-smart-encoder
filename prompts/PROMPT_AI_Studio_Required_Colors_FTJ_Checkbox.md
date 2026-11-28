# Prompt para sa Google AI Studio — Pula/berde na outline, FTJ checkbox, at pag-alis ng 2 text

Kopyahin ang lahat sa ibaba ng linya at i-paste sa Google AI Studio.
(Pinapalitan nito ang naunang "PROMPT_AI_Studio_FTJS_Checkbox.md". Huwag nang gamitin iyon.)

---

You are editing the Primadz ERP repo (React 19 + Vite + Tailwind frontend, Express `server.ts`, MySQL). Make exactly the four changes below. Do not rename fields, API routes or database columns, do not change saving/validation rules, and keep all existing tests passing.

## 1. Red outline = required but empty, green outline = has a value

This applies to every input box, `<select>` and `SearchableSelect` used for the PNP automation:
- all fields in `src/components/PnpDetailsSection.tsx` (both `mode === 'pos'` and `mode === 'modal'`);
- the POS client fields in `src/components/QuickPos.tsx` that the automation uses: First Name, Middle Name, Last Name, Qualifier, Birthday (month/day/year dropdowns), Contact Number and Client Email.

Rules:
- **Required and empty → red outline:** `border-red-500 ring-1 ring-red-200 bg-red-50/40`. "Required" means the field would appear in `validatePnpProfile(...).missingFields` (from `src/utils/pnpProfile.ts`) when empty. Use that function or the same rules. Do not create a second list that can drift. For the POS client fields use the same rule: they are required by the PNP validation (First Name, Last Name, Birthday, Contact Number, Email). Middle Name is required unless "No middle name" is checked.
- **Has a value (any field, required or optional) → green outline:** `border-emerald-500 ring-1 ring-emerald-200`.
- **Optional and empty → keep the current neutral style:** `border-slate-200`.
- A field that has a value but is invalid (for example, a mobile number that is not 10–11 digits, or a city not in the selected province) counts as **red**.
- Colours must update live as the encoder types or selects.
- Disabled/locked fields keep their current disabled look, but still show the red/green border.
- Create one small helper, for example `fieldStatusClass(value, { required, invalid })` in `src/utils/pnpProfile.ts` or a new `src/utils/pnpFieldStyle.ts`, and use it everywhere instead of repeating class strings. For `SearchableSelect` (Birth Place), add an optional `className` or `status` prop so the same border can be applied.

## 2. First Time Job Seeker (FTJ): a real checkbox that selects the FTJ transaction

Today, `PnpDetailsSection.tsx` shows a read-only badge (`{/* Read-only First Time Job Seeker indicator */}`, `Oo (First Time Job Seeker)` / `Hindi`). It cannot be edited.

Replace it with a checkbox in that same "First Time Job Seeker (FTJ):" row:
- Label: `First Time Job Seeker (FTJ)`, with a small grey hint: `Kapag naka-check: pipiliin ang transaction na FTJ, at iche-check din ng automation sa pnpclearance.ph. Kailangan ng Barangay Certification.`
- **POS mode:** the checkbox is checked exactly when `selectedNpcType === 'FIRST_TIME_JOB_SEEKER'` in `QuickPos.tsx`. Derive it from that state; do not add a second state that can disagree.
  - **Check** → select the FTJ police clearance transaction: the same action as clicking the `FTJ - {price}` NPC button (the button with `handleSelectClearance('POLICE_CLEARANCE', 'FIRST_TIME_JOB_SEEKER')`, currently FTJ ₱100), so the price and customer type update exactly as if that button had been clicked.
  - **Uncheck** → select the Regular police clearance transaction: the same action as `handleSelectClearance('POLICE_CLEARANCE', 'REGULAR')`.
  - Clicking the NPC service buttons must keep the checkbox in sync automatically. Because the value is derived, this needs no extra code.
  - Pass the handler from `QuickPos` to `PnpDetailsSection` through a new optional prop, `onFirstTimeJobSeekerChange?: (checked: boolean) => void`.
  - Respect the existing rules in `handleSelectClearance`: if the PNP draft is locked (`isPnpDraftLocked`) or a Payment Services transaction is selected, disable the checkbox.
  - Note: `handleSelectClearance` currently toggles off when the same type is clicked again (`prev === custType ? null : custType`). The checkbox must set the type and never toggle it off, so call a small wrapper that only selects.
- **Modal mode (Encoders Hub):** the checkbox calls `updateField('firstTimeJobSeeker', checked)` and saves with the record. It does not change prices there.
- The value keeps flowing as `firstTimeJobSeeker` (boolean) into the saved PNP profile and into `pnpProfile.firstTimeJobSeeker` in `/api/pnp-runner/queue` and `/api/pnp-runner/claim`. Check that `mapRecordToRunnerQueueItem` in `src/server/pnpApplicantsRepo.ts` sends it unchanged, and that nothing overwrites it on the server.

## 3. Remove these two texts from the UI

In `src/components/PnpDetailsSection.tsx`:
- Remove the line `Pwede pa ring i-record ang POS transaction kahit kulang; maaari itong kumpletuhin sa Encoders Hub.` (around line 480), including its wrapper element if that becomes empty.
- Remove the grey summary line `Naka-default: {hiddenSummaryParts.join(' · ')}` (around line 450) and its wrapper. **Keep** the "Itago ang mga naka-default" checkbox and the hiding behaviour. Delete `hiddenSummaryParts` only if nothing else uses it.

## 4. Tests and finish

- Add tests: (a) the field-status helper returns red for a required empty value, green for any non-empty value, neutral for an optional empty value, and red for a non-empty invalid value; (b) a profile saved with `firstTimeJobSeeker: true` is sent with `pnpProfile.firstTimeJobSeeker === true` in the runner queue item.
- Run the existing test suite and `npm run build`; both must pass.
- Commit message: `feat(pnp): red/green field status, FTJ checkbox selects FTJ transaction, remove helper texts`
- Push to GitHub branch `main` with AI Studio's GitHub sync.
