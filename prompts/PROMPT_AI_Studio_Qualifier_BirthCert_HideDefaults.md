# Prompt para sa Google AI Studio — Qualifier dropdown, alisin ang Birth Cert Reg #, checkbox para itago ang naka-default

Kopyahin ang lahat sa ibaba ng linya at i-paste sa Google AI Studio.

---

You are editing the Primadz ERP repo (React 19 + Vite frontend, Express `server.ts`, MySQL). Make exactly the three changes below. Do not change anything else, do not rename existing fields or API routes, do not drop database columns, and keep all existing tests passing.

## 1. Qualifier must be a dropdown that matches pnpclearance.ph exactly

Problem: the PNP automation failed with `Qualifier: walang option na "JR."`. pnpclearance.ph only accepts these qualifier values (no periods):

`JR, JR II, SR, I, II, III, IV, V, VI, VII, VIII, JR VII`

These are already in `public/pnp/lists.json` under `"qualifier"`.

Changes:

a. **`src/components/QuickPos.tsx` – POS "Qualifier / Suffix" field** (`id="pos-client-qualifier"`, currently a free-text `<input>`). Replace it with a `<select>`:
   - First option: value `""`, label `Wala`.
   - Then one option per value from the PNP qualifier list (load it with the same `loadPnpLists()` helper that `PnpDetailsSection.tsx` uses; fall back to the hard-coded list above if loading fails).
   - Keep the same `id`, `disabled={isPnpDraftLocked}`, `value={qualifier}`, `onChange={(e) => handleNameChange('qualifier', e.target.value)}` and the same Tailwind classes.

b. **Add one shared helper** in `src/utils/pnpProfile.ts`:
   ```ts
   export const PNP_QUALIFIERS = ['JR','JR II','SR','I','II','III','IV','V','VI','VII','VIII','JR VII'];
   export function normalizePnpQualifier(raw?: string | null): string
   ```
   It must: uppercase, remove every period, collapse spaces, trim, and map common variants: `JUNIOR`→`JR`, `SENIOR`→`SR`, `JR.`/`JR`→`JR`, `SR.`→`SR`, `2ND`→`II`, `3RD`→`III`, `4TH`→`IV`. Return the value only if it is in `PNP_QUALIFIERS`, otherwise return `''`.

c. Use `normalizePnpQualifier` in **every** place the qualifier is set or saved:
   - The name parser in `QuickPos.tsx` (the `suffixList = ['JR', 'JR.', 'SR', 'SR.', ...]` logic around line 970): detect suffixes with the same variants, but store the normalized value.
   - When the PNP profile is merged/saved (`mergePnpProfileWithSharedFields` and the sanitize step around `cleanUpper(merged.qualifier, 30)` in `src/utils/pnpProfile.ts`).
   - **Server side:** in the PNP runner queue / claim responses (the code that builds the item sent to `/api/pnp-runner/queue` and `/api/pnp-runner/claim`), return `normalizePnpQualifier(qualifier)` so that **old records already saved as `JR.`** are sent as `JR`. Do the same for father's, mother's and spouse's qualifier if those fields exist.

d. In `PnpDetailsSection.tsx` (Encoders Hub modal), the qualifier `<select>` already uses the list; just make sure an old stored value like `JR.` shows as `JR` (pass it through `normalizePnpQualifier` for the `value`).

## 2. Remove the "Birth Cert Reg # (optional)" input

- In `src/components/PnpDetailsSection.tsx` remove the whole field block whose label is `Birth Cert Reg #` (`value={effectiveProfile.birthCertNo || ''}`, around line 479–490). Re-balance the grid so there is no empty gap in that row.
- Keep `birthCertNo` in the TypeScript types, the database column and the API payloads (do NOT drop or rename anything), so old data is not lost. It simply is no longer shown or edited.
- Make sure `birthCertNo` is not listed as a required/missing field anywhere in `validatePnpProfile`.

## 3. Checkbox to hide the fields that still have their default values

In `src/components/PnpDetailsSection.tsx`, add a checkbox near the top of the PNP details form (both `mode === 'pos'` and `mode === 'modal'`):

`☑ Itago ang mga naka-default (Nationality, Height, Weight, Complexion, Blood Type, Religion, Education, Occupation, Purpose, Police Station)`

Behaviour:
- Default: **checked** (hidden). Remember the choice in `localStorage` key `pnp.hideDefaults` (wrap reads/writes in try/catch).
- The default values are the ones from `createDefaultPnpProfile` in `src/utils/pnpProfile.ts`: Nationality `FILIPINO`, Height `169`, Weight `60`, Complexion `Fair`, Blood Type `Unknown`, Religion `Roman Catholic`, Educational Attainment `Senior High School Graduate`, Occupation `Others`, Purpose `General`, Police Station = `defaultPoliceStationForBranch(branch)`.
- When checked, hide **only** the fields whose current value is still equal to its default. A field that was changed by the user, or a field that appears in `validation.missingFields`, must always stay visible.
- When at least one field is hidden, show one small grey line in its place: `Naka-default: Height 169 · Weight 60 · Complexion Fair · …` listing exactly the hidden fields and their values, so the encoder can still see them without opening them.
- Unchecking the box shows all fields again. Hiding is visual only: the values must still be saved and sent to the runner exactly as before.

## Testing

- Add unit tests for `normalizePnpQualifier`: `"Jr."`→`JR`, `"jr"`→`JR`, `"Sr."`→`SR`, `"III"`→`III`, `"3rd"`→`III`, `"Junior"`→`JR`, `"JR II"`→`JR II`, `"xyz"`→`''`, `""`→`''`.
- Run the existing test suite and `npm run build`; both must pass.
- Commit message: `feat(pnp): qualifier dropdown matching pnpclearance, remove Birth Cert Reg #, hide default fields`.
