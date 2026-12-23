# Daily snapshot: stop losing dates to late cron starts

Review depth: light — CI workflow, monitoring script, tests and docs only. No served file, emitted shape, `schemaVersion`, validator threshold or cross-repo index site changes. `scripts/capture-snapshot.mjs` (CR-22 Data site) is deliberately not edited.

**Approval:** Anton picked "Yes, fix the schedule" (2026-12-23 18:25 UTC): run the capture earlier and add a missed-date check in the workflow; build in a worktree; nothing pushes until he signs off.
**Hard limits:** never run, dispatch or trigger any workflow. Never run `node bin/deadman.mjs` (it opens real GitHub issues) or a writing `bin/update.mjs` command.
**Next date at risk:** Monday 2026-12-28.

## 1. Root cause (measured 2026-12-23 on `origin/main` `6fc582a`)

- Missing dates since the cron went live: 2026-09-18 (Fri: the 19:06 UTC run was rejected at the commit gate, `college-not-loaded`; retries would have given it more chances) and five Mondays: 11-09, 11-16, 11-23, 11-30, 12-07.
- Run history confirms the five Monday runs all succeeded but were created after 00:00 UTC (11-10 00:20, 11-17 00:21, 11-24 02:58, 12-01 07:08, 12-08 05:17). Median job 4.3 min, longest 15.5 min, so a 30-minute timeout is safe.
- The only cron is `29 16 * * *`. Commit times show GitHub starting it 2–22 h late. A delay over 7.5 h crosses 00:00 UTC.
- `scripts/capture-snapshot.mjs` keys the file by the UTC date at capture start. That is correct (a snapshot must not claim an earlier day) and stays. So Monday's late run writes Tuesday's file, and Monday has none. Example: 11-08 20:43 (Sun), then 11-10 00:24 stamped 11-10.
- Weekend runs start sooner than weekday runs, so Monday is where the slip begins. Tuesday to Friday slipped too, but each of those dates was filled by the previous day's late run, which hid it.
- `cron-deadman.yml` cannot see this: each run is recent and green. It checks runs, not dates.

**Why "earlier" alone is not enough.** With one start a day, any increase in delay across midnight can empty a date. Replaying 2026-10-17…12-21 with the delay of the nearest observed scheduled commit (approximation: runs that committed nothing are invisible in git):

| Slots (UTC) | Dates lost | Longest gap between starts | Dates with a single start |
|---|---|---|---|
| 16:29 (today) | the same 5 Mondays | 32.4 h | – |
| 06:47 | 3 | 31.6 h | – |
| 00:41 | 0 | 31.1 h | 66 of 66 |
| 06:47, 16:47 | 0 | 21.1 h | 9 |
| **06:47, 11:47, 16:47** | **0** | **21.1 h** | **2** |

A date is safe when no gap between starts reaches 24 h. Chosen: three slots. The first is after Monday Night Football and after the 06:13 / 06:23 captures; the later two are retries that stop in seconds once the date exists. Same pattern as `weekly-ktc.yml`'s Tue/Wed retries.

**Accepted consequence:** the first good capture of a UTC day wins, so captures typically land around midday UTC instead of the evening, before that day's weekly ingests (they are picked up the next day). `capturedAt` stays truthful, and `lib/seasonGrade.mjs` selects by `capturedAt`, not by cron time. The app's frozen prior (CR-26) picks the latest date key before kickoff; that rule is unchanged, but the eve-of-kickoff capture may be some hours older.

## 2. Changes

### 2.1 `.github/workflows/daily-snapshot.yml`
1. `schedule`: replace the one cron with `"47 6 * * *"`, `"47 11 * * *"`, `"47 16 * * *"`. Rewrite the header comment: why three slots (late starts, §1), first capture of the UTC day wins, adding a cron line is what makes the detector discover the workflow. Drop the "PHASE 2" history and the 16:29 claim.
2. Top-level `concurrency: { group: daily-snapshot, cancel-in-progress: false }`. Late slots can start together; both would capture and the second push would hit an add/add conflict.
3. Job `timeout-minutes: 30`, so a hung run cannot block the queued retries (default is 6 h).
4. "Checkout data repo" gains `ref: ${{ github.ref_name }}`. Without `ref`, checkout uses the commit from when the event fired, so a queued retry would not see the snapshot the previous run just pushed. Say so in a comment.
5. New step directly after that checkout:
   ```yaml
      - name: Skip if today is captured
        id: today
        run: |
          TODAY="snapshots/$(date -u +%F).json"
          if [[ -f "$TODAY" ]]; then
            echo "$TODAY already committed: nothing to do."
            echo "captured=true" >> "$GITHUB_OUTPUT"
          else
            echo "captured=false" >> "$GITHUB_OUTPUT"
          fi
   ```
6. Every later step gets `if: steps.today.outputs.captured != 'true'`. The capture script's own skip-if-committed check stays as the authority; this step only avoids the app build and browser install.

Nothing else in the steps changes.

### 2.2 `scripts/check-crons.mjs`
Add, exported, with JSDoc in the file's style:
- `SNAPSHOT_GAP_LOOKBACK_DAYS = 7`.
- `missingSnapshotDates({ files, now, lookbackDays = SNAPSHOT_GAP_LOOKBACK_DAYS })` → ascending `string[]`. Pure. `files` is `manifest.files`. The newest date checked is the UTC date of `now − 25 h` (a day is judged only once it has been over for an hour, so a capture committing just after midnight is no false alarm); check that date and the `lookbackDays − 1` before it. A date is missing when `files` has no own key `snapshots/<date>.json`. Throws if `files` is not a plain non-null object, or holds no key matching `^snapshots/\d{4}-\d{2}-\d{2}\.json$` (a broken manifest must not become seven false gaps).
- `snapshotGapIssueTitle(date)` → `` `Snapshot missed: ${date}` ``.
- `fileSnapshotGapIssues({ missing, repoFullName, token, fetchImpl = fetch })` → `{ opened, alreadyFiled }` (date arrays). No API call when `missing` is empty. One GET `/issues?state=all&per_page=100` (GitHub's default order is newest first), then one POST per date whose title is not present. `state=all`, unlike `fileCaptureIssues`: a date stays in the look-back for 7 days, so a closed issue must not reopen the next morning. Non-OK GET or POST throws, as in `fileCaptureIssues`. Body: the date has no `snapshots/<date>.json`; it cannot be recaptured (a snapshot records what the app projected that day), but a browser that had the app open that day may still hold it, see `snapshot-workflow.md`; check that day's `daily-snapshot.yml` runs; then close. Log `::error::Opened issue "<title>"` per opened issue.
- Reuse: factor the shared headers / list / POST code out of `fileCaptureIssues` into unexported helpers rather than copying it. `fileCaptureIssues` behaviour and its existing tests stay unchanged.
- File header: "writes no data file, touches no manifest" becomes "writes no data file; reads manifest.json only", and names the second side effect.

`CAPTURE_ONLY_WORKFLOWS` stays `{weekly-ktc.yml}`: a failed slot that a later slot repairs loses nothing, and a date nobody captured is caught by the date check.

### 2.3 `bin/deadman.mjs`
After `fileCaptureIssues`: `const { files } = readManifest()` (`lib/manifest.mjs`), compute `missing`, call `fileSnapshotGapIssues`. Print one line: `Snapshot dates: last 7 complete` or `Snapshot dates missing: <list>`. Exit 1 when `failures.length || opened.length`. An already-filed gap does not keep the detector red (a permanently red run is how the 2026-10-05 KTC loss went unseen). Update the header comment.

### 2.4 `.github/workflows/cron-deadman.yml`
Add `manifest.json` to `sparse-checkout`, and correct the comment's "no manifest.json needed" and the `issues: write` comment. No trigger change.

### 2.5 Docs (state what is true now, no history)
- `README.md`: "Two capture paths" paragraph (drop "phase 1: workflow_dispatch only"); the `daily-snapshot.yml` and `cron-deadman.yml` rows of the GitHub Actions table; detector section: the date check, its 7-day look-back, one issue per date ever, exit rule; correct "Out of scope" (a missing daily date is now covered).
- `snapshot-workflow.md`: the "Phase 2 status" paragraph → the three slots and why.
- `data-catalog.md`: only the cron text in the Projection snapshots "Served path" line. Leave the Coverage line alone: branch `docs-batch-2026-12-23` is editing it.
- `grading/anchor-policy.md`: "trigger at 16:29 UTC against app `main` but can start hours late" → 16:29 UTC until this change, three daily slots after it; keep the rest of the paragraph.
- `CLAUDE.md`: the `scripts/check-crons.mjs` row ("no data-file I/O; a capture-only miss opens an issue") also names a missing snapshot date. The file has a 25,000-byte ceiling and is at 24,678.
- `lib/snapshot-capture.mjs`: comment on `PRE_DRAFT_LAST_UTC_MONTH` only. On 1 May the first slots can run before the 12:00 UTC draft ingest and are rejected with `nfldraft-target-year-missing`; a later slot repairs it. The constant and the gate do not change.

## 3. Tests

**`test/daily-snapshot-workflow.test.mjs`** (new; reads the YAML as text, uses `extractCrons`):
- DS-1: at least 3 daily crons, and the first is at or before 08:00 UTC. Fails if the workflow goes back to one evening slot. Red: restore `29 16 * * *` alone.
- DS-2: every step after the `id: today` step has `if: steps.today.outputs.captured != 'true'`, and the `today` step comes directly after the data-repo checkout. Fails if an unguarded step is added. Red: remove one `if`.
- DS-3: `concurrency` group present with `cancel-in-progress: false`, and the data-repo checkout has `ref: ${{ github.ref_name }}`. Fails if a queued retry could work from a stale commit or run in parallel. Red: remove `ref`; separately remove `concurrency`.

**`test/deadman.test.mjs`** (added; fixture `files` objects only, never the live manifest, Invariant 10):
- MS-1: a gap on Monday 2026-12-07 with `now` 2026-12-10T05:19Z, every other checked date present, gives exactly `['2026-12-07']`. Fails if the check looks only at the latest date. Red: check only the newest date.
- MS-2: at 00:30Z the day that just ended is not judged; at 01:00Z it is. Fails if the grace hour is lost. Red: 25 h → 24 h.
- MS-3: 7 dates checked; a gap 8 days back is ignored. Red: look-back + 1.
- MS-4: throws on `null` files and on files with no snapshot key. Red: remove the guard.
- MS-5: `fileSnapshotGapIssues` opens one issue per new date; a date whose issue exists but is **closed** is not reopened, and the GET asks for `state=all`. Red: `state=open`. The fake must honour the `state` parameter, so the mutation really fails.
- MS-6: no missing dates → no API call; a refused POST rejects with the status. Red: drop the early return; drop the `ok` check.
- MS-7: `cron-deadman.yml`'s sparse-checkout lists `manifest.json`. Red: remove the line.

## 4. Verify
`npm test` green: for the run, make a temporary symlink `worktrees/sleeper-dashboard -> ../sleeper-dashboard` if nothing exists at that path (so `test/registry.test.mjs` resolves), and remove it when done. Do not copy any `.env`. Do not run `npm run smoke` as a chain: run its sub-commands one by one (all `--dry-run` / validate / self-test), skip only the `cfbd` one and record it as "not run: needs CFBD_API_KEY; this slice touches no CFBD code". `git status` after. Parse both workflow files with any YAML parser available on the machine. `wc -c CLAUDE.md` under 25,000.
Not verifiable before the push: GitHub's own start times. After the push, look at the first runs, and on 2026-12-29 confirm `snapshots/2026-12-28.json` exists.

## 5. Out of scope
Recovering the lost dates: the job cannot recapture them, but Anton's browser may still hold snapshots for days he opened the app (`projection-snapshots/<date>`, ~1.9-year lifetime; `npm run import:snapshot`). That is his call, separate from this slice. The commit-message date in "Register and commit" (cosmetic: the file name comes from `SNAPSHOT_PATH`). Other workflows' slots.
The "16:29 UTC" comment at `scripts/capture-snapshot.mjs:95` is knowingly left stale: the file is a CR-22 site and stays unedited.
Copied definitions: none. Cross-repo: no index site changes, CR-22 unaffected.

## Fix pass 1
Flag 3 (skip step logic untested). In test/daily-snapshot-workflow.test.mjs add DS-4: extract the `run:` script of the `id: today` step from .github/workflows/daily-snapshot.yml, dedent it, and execute it with `bash -e` in a temp directory, with GITHUB_OUTPUT pointing at a temp file and a stub `date` first on PATH that prints 2026-12-28 only when called with exactly `-u +%F` and exits 1 otherwise. Assert: with snapshots/2026-12-28.json present the output file holds exactly `captured=true`; with only snapshots/2026-12-27.json present it holds exactly `captured=false`. Fails if the condition is inverted or the path is wrong, which would skip every capture with a green run. Red steps: invert the condition; separately change the path to `snapshot/`. Clean up the temp directory. Touch no other file.
Flag 4 accepted: bin/deadman.mjs wiring is glue over tested functions. Flags 1 and 2: environment only.

## Verification

Verification — snapshot-schedule (sleeper-dashboard-data)
Task file: .claude/tasks/snapshot-schedule.md
Unpushed commits: ff132d8 Task: daily snapshot schedule and missed-date check, 6ea7062 Daily snapshot: three daily slots, skip once captured, queued retries, a2e53aa Dead-man detector: open an issue for a missing snapshot date, 60d802a Docs: three daily snapshot slots and the missed-date check, 0e6219b Test: run the daily-snapshot skip check (DS-4, fix pass 1)
Rebased onto origin/main: 7626452 at 2026-12-23 22:36 UTC — 2 commits taken in (data repo: capture commits)
What changed for the product: The daily projection snapshot now runs at 06:47, 11:47 and 16:47 UTC instead of once at 16:29, so a late GitHub start no longer leaves a date empty. A date that still has no snapshot opens a GitHub issue.
Review: depth light; rounds 2; flags: plan 3 (all fixed in the plan); implementation 4 — skip-step logic untested: fixed (fix pass 1); deadman.mjs wiring untested: accepted; npm test red without the sibling repo: environmental; smoke stops at cfbd without a key: environmental
Fix-pass re-review: no fidelity or scope flags; it repeated only the two environmental flags
Checks: npm test 2161 pass, 0 fail, 1 skipped (temporary sibling symlink) · lint none in this repo · build none in this repo; smoke 16 of 17 sub-commands pass, cfbd not run (needs CFBD_API_KEY; this slice touches no CFBD code)
Tests new/changed:
  DS-1 three daily slots, first by 08:00 UTC — red shown: yes
  DS-2 skip check placement and guards — red shown: yes
  DS-3 queued runs, branch-tip checkout — red shown: yes
  DS-4 skip check script, file present and absent — red shown: yes
  MS-1 older gap reported — red shown: yes
  MS-2 one-hour grace after the day ends — red shown: yes
  MS-3 seven-day look-back — red shown: yes
  MS-4 broken manifest throws — red shown: yes (two mutations, one per guard)
  MS-5 closed issue not reopened — red shown: yes
  MS-6 no API call without a gap; refused POST rejects — red shown: yes
  MS-7 detector checks out manifest.json — red shown: yes
Deviations from the task file: none in behaviour; the docs commit was amended once before any push to rewrap a comment line
Touches scoring / snapshot / cross-repo index: snapshot: capture timing and monitoring only, no shape change; no index site changed; CR-22 and CR-26 read, unaffected
Backlog lines added: none
What to check in the app (visual changes only):
  - none, no visual change
Open items: confirm snapshots/2026-12-28.json exists on 2026-12-29; optional recovery of the five Mondays from Anton's browser

Signed off by Anton 2026-12-23
