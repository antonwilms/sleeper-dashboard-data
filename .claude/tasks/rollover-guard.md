# Task: snapshots, KTC and snap counts survive Sleeper's move to 2027 (data)

Review depth: full — changes the snapshot commit gate and a validator threshold; CR-01, CR-17, CR-22.
Source: codebase review 2026-12, findings 1, 5, 7. Sibling slice: app `.claude/tasks/college-partial-years.md` (finding 2).
Branch / worktree: `rollover-guard` at `../worktrees/rollover-guard-data`, off `origin/main`.
**Never run an ingest or capture that writes. No workflow dispatch. No `cfbd` run for 2026.** No served file or manifest changes here.

## Problem
1. After rollover the app's `targetSeason` is 2027. Its builder sets `nflDraft.loaded` = "targetSeason has picks", so it is
   `false` until the 1 May ingest, and `evaluateSnapshotRecord` rejects with `nfldraft-not-loaded` before the Jan–Apr
   exception is reached. The existing test passes because its fixture (`loaded: true` with the target year missing) cannot
   occur. Independently, `college.loaded` is false because college/2026 has no automatic load.
2. `fetchKtcSnapshot` stops at the first failed page; `validateKtc` accepts ≥ 250 rows, and an accepted run cancels the
   Tue/Wed retries. All 29 committed lists hold 499–500 rows.
3. `updateSnaps` with no `--year` uses Sleeper's current season. On 15 February that may already be 2027: 404, nothing
   written, green run.

## Design (settled)
**Draft gate.** Judge on `detail.years` (years with ≥ 1 pick), in this order:
- `years` empty or not an array → `nfldraft-not-loaded`.
- `years` lacks `targetSeason` → accepted only when `now` is Jan–Apr UTC AND `years` includes `targetSeason − 1` (the store
  file loaded and is current up to last year's class); else `nfldraft-target-year-missing`.
- `years` has `targetSeason` but `loaded !== true` → `nfldraft-not-loaded` (contradiction; fail closed).
The 1 May boundary stays.

**College gate.** `loaded === true` passes. Otherwise accept only when ALL hold; else `college-not-loaded`:
- `detail.years` is exactly `[targetSeason − 1]` (every older year loaded; the pre-slice app's total failure reads `[]`
  and still rejects);
- this repo's manifest has NO entry for any of `college/{receiving,rushing,passing}/<targetSeason−1>.json`.
The manifest check separates "nobody has loaded that season yet" (excused, retrying cannot help) from a failed fetch of a
stored file (rejected, so a later slot retries). It has no month window: a missing-by-operator year must not cost
days. If the file set is half there (any category present), it is an operator defect → reject.
Default when the caller supplies no check: strict (treated as stored).

**Visibility.** An accepted snapshot with that gap logs one `::warning title=college data::…` line. Non-fatal, same pattern
as `provenanceWarningLine`. The snapshot itself carries `college.loaded:false` + `detail.years`, so grading can exclude rookies.

**KTC count.** 250 stays the hard throw (broken selector). 250–449 rows → **quarantine**, the existing path for a doubtful
scrape: list kept in `ktc/quarantine/`, not registered, not served, week not marked captured (Tue/Wed retries run), job red.
A throw instead would discard a list that proves legitimate if KTC ever shortens its board. Floor `KTC_MIN_COUNT = 450` in `lib/validate.mjs`.

**Snaps season.** Default (no `--year`, no `--all`) = `Math.min(currentSeason, now.getUTCFullYear() − 1)`, the last completed season.
15 Feb 2027 gives 2026 whether or not Sleeper has moved. `--year` and `--all` unchanged; `currentSeason` still feeds `isPast`.
Default mode, not dry-run, and upstream returns null or zero skill rows → throw (red run) instead of a green no-op.

## Changes
### `lib/snapshot-capture.mjs`
- `evaluateSnapshotRecord(record, { now = new Date(), isCollegeYearStored = () => true } = {})` per the rules above. Order of
  checks otherwise unchanged (college, draft, ktc, depth chart, players). Return shape unchanged.
- New exports: `collegeYearStored(manifest, year)` → boolean (pure; any of the three paths in `manifest?.files`);
  `collegeGapWarningLine(snapshot, dateKey)` → string|null, never throws: when `college.loaded !== true` and `detail.years`
  is non-empty, `::warning title=college data::<dateKey>: college season(s) <years> not loaded — rookies are projected without them`, through `escapeData`.
- Update the `PRE_DRAFT_LAST_UTC_MONTH` doc comment and the function's doc: `loaded` is false in that window.
### `scripts/capture-snapshot.mjs`
- `import { readManifest } from '../lib/manifest.mjs'`; read once before evaluating;
  `evaluateSnapshotRecord(record, { isCollegeYearStored: y => collegeYearStored(manifest, y) })`. The workflow's sparse checkout already has
  `manifest.json`. If `readManifest` throws or returns a value without `files` holding any `college/` key, use the strict default.
- Log `collegeGapWarningLine` beside the provenance warning, in the same try/catch style. Exit codes, step outputs, file bytes unchanged.
### `lib/validate.mjs` / `scripts/update-ktc.mjs`
- `KTC_MIN_COUNT = 450` with rationale; `checkKtcCount(players)` → `{ ok, count, reason? }`, never throws.
- `updateKtc`: push `count: <reason>` first into `reasons`. Quarantine path otherwise unchanged; update the header comment
  (three → four checks) and dry-run message flows through the existing branch.
### `scripts/update-snaps.mjs`
- Export pure `lastCompletedSnapsSeason(currentSeason, now)`; `updateSnaps` takes `now = new Date()`. The throw lives in `derive`
  (`runSeasonKeyedIngest` stays untouched). Header `opts.year` doc and the workflow comment in `nflverse-snaps.yml` updated (comment only).
### Docs (same change)
`snapshot-workflow.md` reason table (`college-not-loaded`, `nfldraft-*`) + a "college gap warning" paragraph; `data-catalog.md`
KTC, snapshots and snaps rows; README lines on the KTC count (≈245), the commit gate (≈326), the snaps job (≈1020, ≈1742); `bin/update.mjs`
help for `snaps`. CLAUDE.md is 24,715 of 25,000 bytes: change only if a statement there becomes false.
CR-01 index text is edited by the app slice.

## Tests (each shown red)
`test/snapshot-capture.test.mjs` — first replace the impossible fixture `recordMissingTargetYear` with the builder's real shape
(`loaded:false`, years 2017–2025 for target 2026) and keep the four boundary tests on it. New, using the rollover literals the app's T6 pins
(target 2027; college `{ loaded:false, count:0, detail:{ years:[2026] } }`; draft `loaded:false`, years 2017–2026):
- **G1** rollover record, 2027-02-20, 2026 not stored → accepted. Fails if either half still blocks. Red: today's gate.
- **G2** same, 2026 IS stored → `college-not-loaded`. Fails if a failed fetch of a stored file is excused. Red: ignore the check.
- **G3** `detail.years` `[2025, 2026]`, `[2025]` and `[]` → each `college-not-loaded`. Red: excuse any gap that includes the newest year; separately any non-empty gap.
- **G4** same as G1 with draft years `[]` → `nfldraft-not-loaded`; with years 2017–2025 only (target−1 missing) in February →
  `nfldraft-target-year-missing`. Fails if the window excuses a failed or stale draft load. Red: skip the draft check Jan–Apr.
- **G5** G1 with college loaded, on 2027-05-01 → `nfldraft-target-year-missing`; with 2027 in years and draft loaded, college gap still
  excused on 2027-06-01 → accepted. Red: month-limit the college excuse; separately drop the May boundary.
- **G6** no `isCollegeYearStored` passed → G1's record rejected. Red: default `() => false`.
- **G7** `collegeYearStored`: none → false; one category → true; null / no files → false. Red: `every` instead of `some`.
- **G8** `collegeGapWarningLine`: exact line for `[2026]`; null when loaded; null on garbage input. Red: drop the loaded check.
`test/update-ktc.test.mjs` — grow `validBase` to 500 rows (464 players + 36 picks; this is the real board's size) and fix comments.
- **K1** `checkKtcCount`: 449 → not ok, 450 → ok. Red: floor 449.
- **K2** `updateKtc` on a 300-row otherwise valid board (picks included, prior snapshot present) → nothing in `ktc/snapshot-*`, quarantine
  written, `last-checked` `quarantined:true`, no manifest update, `quarantined` output `true`; then `ktcCapturedThisWeek(last-checked)` is false.
  Fails if a cut-off list is accepted or cancels retries. Red: remove the reason push.
- **K3** every committed `ktc/snapshot-*.json` dated ≤ 2026-12-21 has ≥ `KTC_MIN_COUNT` rows. Invariant 10 forbids reading `ktc/` live, so pin the
  29 observed counts as a literal array in the test with their date range. Red: floor 500.
`test/update-snaps.test.mjs`:
- **S1** `lastCompletedSnapsSeason`: (2027, 15 Feb 2027) 2026; (2026, 15 Feb 2027) 2026; (2026, 1 Oct 2026) 2025. Red: return currentSeason.
- **S2** default run, Sleeper 2027, `now` 2027-02-15 → fetches 2026 only, writes `nflverse/snaps/2026.json`, `season` output 2026. Red: today's code.
- **S3** default run, fetch null → rejects; `dryRun:true` → does not; `--year 2016` null → still a quiet skip. Red: remove the throw.

## Proof
The rollover rehearsal and today-parity runs are specified in the app task file (P1, P2). Also: feed the newest 3 committed snapshots
through the old and the new gate with the live manifest → same verdict (accepted) for all.
`npm test` in full; `npm run smoke` is dry-run only and is allowed.

## Out of scope
Loading college/2026 or automating it; `SNAPSHOT_LEAGUE_ID` (D-93); KTC page retries; the 1 May boundary; other nflverse jobs.
## Follow-ups Session 1 records at sign-off (parent `planning/calendar.md`)
Load college/2026 before 1 May 2027 (first day the 2027 class is projected); the January CFBD clean-up must keep the manifest check meaningful.
## Done
Data CLAUDE.md done-definition. Commit on the branch; do not push. No `## Verification` section (Session 1 writes it).

## Revision 1 (plan review)
Overrides the body above where they differ. Decision (Anton 2026-12-24): a missing 2026 college season keeps snapshots saving, with a warning, also from May on.
- `KTC_MIN_COUNT = 475`, not 450. A failure on the last of ten pages returns 450 rows, which must not pass; all 29 lists hold 499-500. K1 becomes 474 not ok / 475 ok. K2 runs with BOTH a 300-row and a 450-row board (picks included in each). K3: literal counts >= 475. Lists of roughly 250-300 rows may still hard-throw in `validateKtc` for missing pick rounds (red run, retries still run); say so in the docs and do not reorder the checks.
- Capture wiring: new pure export `collegeStoredCheck(readManifestFn)` in `lib/snapshot-capture.mjs` returns the `year => boolean` function: strict `() => true` if `readManifestFn` throws or its `files` has no key starting `college/`, else `year => collegeYearStored(manifest, year)`. `capture-snapshot.mjs` passes `isCollegeYearStored: collegeStoredCheck(readManifest)`. Test G9: the three cases (throws, no college key, normal). Test G10: source-reading assertion like PW-5 that `capture-snapshot.mjs` passes `isCollegeYearStored` into `evaluateSnapshotRecord` and calls `collegeGapWarningLine` after the write. Red: remove each.
- Test #17 in `update-ktc.test.mjs`: with 500 rows the mutated-position count must become >= 251 so it still exceeds 50%. A setup change forced by the larger fixture, not a weakened assertion.
- Add G11: draft years include `targetSeason` but `loaded` is false -> `nfldraft-not-loaded` (red: drop that branch). Add S4: default snaps run with a header-only CSV (zero skill rows) -> rejects (red: check only null).
- Docs also: README lines 1026, 1287, 1732, 1750 (check each), data-catalog.md:313, CLAUDE.md:77 and :99 (name the count check; stay under 25,000 bytes).
- `test/registry.test.mjs` is red in this worktree before any change (2 tests, sibling path missing). Do not edit that test. Run it for real through a temporary, untracked symlink `worktrees/sleeper-dashboard` -> `worktrees/rollover-guard-app`, removed afterwards.
- Add a backlog line (this repo's usual backlog file): grading does not read `inputStatus.college`; before 2027 rookies are graded, exclude or label rookies from snapshots whose `college.detail.years` is non-empty.

## Fix pass 1
From the app implementation review's cross-repo flag. Change only what is named here.
- **d. `snapshot-workflow.md`, about line 45** (the sentence on the season the provenance warning does not cover): the citation "(CR-01)" for that rollover limit points at `nonDataStoreSeasons` in `lib/snapshot-capture.mjs` instead, whose doc comment states the limit.
- Leave alone: everything else. No test change.

## Verification

Verification — rollover-guard: snapshots, KTC and snap counts survive the move to 2027 (data)
Task file: .claude/tasks/rollover-guard.md
Unpushed commits: 864758f Task file: rollover-guard, 176c1d1 Task file: plan review revision 1, ee5856d rollover-guard: snapshots, KTC and snap counts survive the move to 2027, cea1627 rollover-guard: fix pass 1
Rebased onto origin/main: 62293a1 at 2026-12-24 10:50 CET — 0 commits taken in (no new captures); origin/main unchanged at 11:10 CET
What changed for the product: Daily snapshots keep saving after Sleeper moves to 2027, with a warning while the 2026 college season is not stored. A cut-off KTC list is quarantined and retried. The snap-count job targets the last completed season and goes red if it finds nothing.
Review: depth full; rounds 2 (plan review, implementation review), plus the fix re-review; flags 9 — plan 1 floor 450 accepted a lost page: fixed (475); 2 very short lists still hard-throw: fixed (documented); 3 capture wiring untested: fixed (G9, G10); 4 test #17 broken by larger fixture: fixed; 5 two branches untested: fixed (G11, S4); 6 missed doc lines: fixed; 7 registry test red in worktrees: fixed (temporary symlink); 8 grading ignores the college gap: deferred (backlog line); implementation 9 npm test red without the symlink: accepted (environment only). The app review's CR-01 flag also had a data half (snapshot-workflow.md citation): fixed
Fix-pass re-review: light depth on ee5856d..cea1627 — no flag on the fix; one environment flag (registry tests red without the symlink)
Checks: npm test 2179 pass, 0 fail, 1 skipped, of 2180 (with the temporary symlink, removed) · lint none in this repo · build none in this repo · smoke dry-runs pass except cfbd (not run: no key, and cfbd commands were excluded)
Tests new/changed:
- snapshot-capture.test.mjs four pre-draft boundary tests (new fixture) — red shown: yes
- snapshot-capture.test.mjs G1 — red shown: yes
- snapshot-capture.test.mjs G2 — red shown: yes
- snapshot-capture.test.mjs G3 — red shown: yes (two mutations)
- snapshot-capture.test.mjs G4 — red shown: yes
- snapshot-capture.test.mjs G5 — red shown: yes (two mutations)
- snapshot-capture.test.mjs G6 — red shown: yes
- snapshot-capture.test.mjs G7 — red shown: yes
- snapshot-capture.test.mjs G8 — red shown: yes
- snapshot-capture.test.mjs G9 — red shown: yes (three mutations)
- snapshot-capture.test.mjs G10 — red shown: yes (two mutations)
- snapshot-capture.test.mjs G11 — red shown: yes
- update-ktc.test.mjs #6, #9, #12 (500-row fixture, comments only) — red shown: yes
- update-ktc.test.mjs #17 (500-row fixture) — red shown: yes
- update-ktc.test.mjs K1 — red shown: yes
- update-ktc.test.mjs K2 — red shown: yes
- update-ktc.test.mjs K3 — red shown: yes
- update-snaps.test.mjs S1 — red shown: yes
- update-snaps.test.mjs S2 — red shown: yes
- update-snaps.test.mjs S3 — red shown: yes
- update-snaps.test.mjs S4 — red shown: yes
Deviations from the task file: built in the planning thread rather than a separate Session 2; the grading backlog line went into app-repo-backlog.md though the work is data-side; `npm run smoke` was run once in full and stopped at the cfbd dry-run for lack of a key (no request made), then the other steps were run one by one. Proofs: newest 3 committed snapshots (2026-12-21, 22, 23) accepted by the old and new gate; P1 and P2 numbers are in the app task file's record.
Touches scoring / snapshot / cross-repo index: yes — entry ids: CR-01 (snapshot gate; index text edited by the app slice), CR-17, CR-22 (named by the task file; text unchanged). No scoring change
Backlog lines added: app-repo-backlog.md "Grading does not read `inputStatus.college`"
What to check in the app (visual changes only):
  - none (data repo)
Open items: push data first, then app, in one session. Record in planning/calendar.md at sign-off: load college/2026 before 1 May 2027; the January CFBD clean-up must keep the manifest check meaningful; handle the college gap before grading 2027 rookies.

Signed off by Anton 2026-12-24
