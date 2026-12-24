# sleeper-dashboard-data

Script-driven longitudinal data store consumed by the sleeper-dashboard React app via jsDelivr. See [README.md](README.md) for full context.

---

## Commands

**Requires Node ≥ 20** (native fetch). `npm install`; `cp .env.example .env` and set `CFBD_API_KEY` — needed only by the `cfbd` subcommand, everything else runs unauthenticated.

| CLI | Entry | Subcommands / modes |
|---|---|---|
| Update | `bin/update.mjs` | `nfl`, `cfbd`, `ktc`, `snapshots`, `roster`, `draft`, `playerids`, `advstats`, `schedule`, `gamelogs`, `playerstats`, `teamcontext`, `playerstate`, `oline`, `snaps`, `depth`, `rosterweekly` |
| Enrichment | `bin/enrich.mjs` | `coaching`/`scheme`/`injuries`/`notes` `add`, `validate`, `list`, `remove` |
| Grading | `bin/grade.mjs` | `<snapshotDate>`, `--self-test` |
| Season grade | `bin/season-grade.mjs` | `--rehearse`, `--write`, `--json`, `--only <steps>` (January run, Fri 2027-01-15 ≥ 14:00 UTC) |
| Backtest | `bin/backtest.mjs` | offline analysis over advstats + season-totals; `--inseason [--dynasty] [--basis league]`, `--league-basis`, `--qb-takeover`, `--qb-rookie-level [--basis league]`, `--absence`, `--age-curve-gap`, `--dynasty-history`, `--dynasty-rework [--probe]`, `--games-calibration [--cause/--short]`, `--rookie-total [--basis league]`, `--rookie-basis` (D-45), `--weekly-basis` |
| Panel | `bin/panel.mjs` | E-0a baseline, `--flip-gate` (R2), `--fit` (R3-FIT), `--rookie`/`--fullpipeline` (admit `--basis league`) |
| Learned (research) | `bin/learned.mjs` | `export [--from 2014] [--to 2025]` — LP-1a research panel + season benchmarks into the git-ignored `research/learned-projection/.cache/`; `export-weekly` — LP-1b `benchw.jsonl` + `benchw.meta.json` beside it; offline, never run by `npm test`/smoke/CI |
| Dead-man | `bin/deadman.mjs` | needs `GITHUB_REPOSITORY` + `GITHUB_TOKEN` |
| Purge | `bin/purge-cdn.mjs` | `<path>…` — jsDelivr family purge + verify; exit 1 if stale |

Update subcommands: `node bin/update.mjs <subcommand> [--year YYYY]`. Flags: `--dry-run` (fetch + validate, no writes); `--force` (overwrite a completed-season file — nfl/cfbd/roster/advstats/schedule/gamelogs/playerstats/teamcontext/oline/snaps/depth/rosterweekly); `--all` (backfill; schedule/gamelogs/teamcontext/oline/snaps/depth/rosterweekly only). Semantics, analysis-CLI flags, coverage floors: README → [Update scripts](README.md#update-scripts), [Module notes](README.md#module-notes).

```sh
npm run smoke               # all dry-runs + validate:enrichment + grade --self-test
npm test                    # node --test — unit validators under test/
```

Other shortcuts: `update:{nfl,cfbd,ktc}`, `import:snapshot`, `enrich`, `grade`, `backtest`, `backtest:{inseason,qb-takeover,qb-rookie-level,absence,games-calibration}`, `panel`, `panel:{flip,fit}`, `validate:enrichment`.

`bin/backtest.mjs`, `bin/panel.mjs` and `bin/season-grade.mjs` are **offline analysis, not the snapshot grader** (`bin/grade.mjs`). `--fit` defaults `--basis` to `half_ppr` (`league` is report-only) and pins `--attribution per-season-team`, rejecting an explicit `--attribution`.

**Poisoned-snapshot window (2026-07-16 → 2026-07-18):** app snapshots in this window carry ~½-scale `teamRzShare` and `shareVolatility`. Exclude or correct them in the 2026 grading run — README → [Module notes](README.md#module-notes).

---

## Navigation map

One row per module, one row per *group* of served data. Deep per-file behaviour is in README →
[Module notes](README.md#module-notes) and [File schemas](README.md#file-schemas); per-family
path/source/grain/join/coverage/gate is [data-catalog.md](data-catalog.md).

| Path | Purpose |
|---|---|
| `bin/*.mjs` | Thin CLIs — parse flags, dispatch to a `scripts/` adapter; no logic of their own. Entry points and modes: [Commands](#commands) |
| `bin/import-snapshot.mjs` | Projection-snapshot import (newest ~/Downloads export ZIP → manifest → commit + push); see [snapshot-workflow.md](snapshot-workflow.md) |
| `lib/args.mjs` | `bin/update.mjs` arg validation. `MIN_CLI_YEAR = 1999` is a typo bound, **not** a coverage floor (CR-18); `ALL_SUBCOMMANDS` = the `--all` families |
| `lib/absence.mjs` | Pure weekly-roster absence classifier (`classifyAbsences`) for season-totals `weeklyStatus` — `'X'`↔`'D'` by roster status |
| `lib/validate.mjs` | Schema validators + `findNonFinite`; holds `NFL_SENTINELS` (Invariant 7), `checkKtcLandscape`. |
| `lib/fantasyPoints.mjs` | Scoring dot-product (`calculateFantasyPoints`, `RATE_KEYS`); drives the grading in-basis path (CR-14) |
| `lib/cfbd.mjs` | CFBD fetch helpers; `pivotCfbdRows` is the long-form→pivoted-envelope transform, shared by `update-cfbd.mjs` and `migrate-college-pivot.mjs` |
| `lib/io.mjs` | JSON I/O, step output, hashing, key-sort helpers (exports: README → Module notes) |
| `lib/{enrichment,ktc,manifest,sleeper}.mjs` | Helpers — enrichment validation, KTC scraping, manifest I/O, Sleeper fetch |
| `lib/seasonIngest.mjs` | `runSeasonKeyedIngest` — shared manifest-registration adapter for the eight season-keyed family ingests (`schedule`, `teamcontext`, `oline`, `gamelogs`, `advstats`, `snaps`, `depth`, `rosterweekly`); hard-codes `inProgress: false`, `schemaVersion: 1` (CR-04 data-side trigger) |
| `scripts/update-nfl.mjs` | NFL season-totals ingest. `--year` omitted resolves via `fetchCurrentNflSeason()` + `setStepOutput('season', …)`. Guards `hasNoData` / `isOpeningWeekPartial` / `shouldSkipCompletedSeason`; `DEFAULT_DEPS` is the injectable I/O+fetch seam |
| `scripts/migrate-*.mjs` | One-shot historical rewrites, `--dry-run` capable — the Invariant 1 exceptions: `migrate-f24-prune.mjs`, `migrate-college-pivot.mjs`, `migrate-absence-roster.mjs`, `migrate-absence-role.mjs` (#5, `'D'`→`'X'`), `migrate-weekly-stats.mjs` (#4, `weeklyStats`). An in-place rewrite of a completed `nfl/season-totals` file triggers CR-30 (bump the app's `SEASON_TOTALS_CACHE_REVISION`, push after purge verifies and raw GitHub serves the new bytes; a new one adds itself to CR-30's Data field) |
| `scripts/update-cfbd.mjs` | CFBD ingest — fetch long-form, pivot, validate, write the pivoted envelope; dedup hashes the pivoted form on both sides |
| `scripts/update-ktc.mjs` | KTC snapshot capture; the Spearman ordering guard lives here — `ktcOrderingGuard`, `KTC_ORDERING_THRESHOLD` |
| `scripts/register-snapshots.mjs` | Snapshot manifest registration |
| `scripts/update-{roster,draft,playerids,advstats,schedule,gamelogs,teamcontext,playerstate,oline,snaps,depth,rosterweekly}.mjs` | Uniform family ingests — fetch, parse, dedup, write; re-keying: README → Module notes |
| `scripts/update-playerstats.mjs` | Single-fetch orchestrator — one `stats_player_week_<year>.csv` drives `updateAdvStats` + `updateGameLogs` under per-family throw isolation; emits `advstats_ok`/`gamelogs_ok` |
| `lib/nflverse.mjs` | nflverse fetch + CSV-parse helpers. **Coverage floors** (CR-18 trigger sites): `MIN_ROSTER_IDS`, `MIN_DRAFT_YEAR`, `MIN_PLAYERID_ROWS`, `MIN_ADVSTATS_ROWS`, `MIN_SCHEDULE_SEASON`, `MIN_SCHEDULE_GAMES`, `MIN_PLAYERGAME_ROWS`, `MIN_GAMELOG_SEASON`, `MIN_TEAMCONTEXT_ROWS`, `MIN_TEAMCONTEXT_SEASON`, `MIN_OLINE_ROWS`, `MIN_OLINE_SEASON`, `MIN_SNAPS_ROWS`, `MIN_SNAPS_SEASON` (2013 — the 2012 upstream file is header-only), `MIN_DEPTH_ROWS`, `MIN_DEPTH_SEASON`, `DEPTH_ESPN_FROM_SEASON` (2025 — legacy/ESPN schema split), `DEPTH_JOIN_RATE_MIN`, `MIN_DEPTH_QB1_TEAMS`, `MIN_ROSTERWEEKLY_SEASON`, `MIN_ROSTERWEEKLY_WEEK_ROWS`, `MIN_ROSTERWEEKLY_WEEK_TEAMS`, `ROSTERWEEKLY_JOIN_RATE_MIN`. `AY_PER_TARGET_MIN`/`MAX` is a plausibility **band**, not a floor |
| `scripts/grade-snapshot.mjs` | Grading adapter — loads snapshot + outcomes, builds GradeInput, orchestrates `lib/grade.mjs`. `resolveOutcomeBasis` routes each capture's outcomes half-PPR / league / skip (D-44; CR-01 consumer) |
| `scripts/season-grade-run.mjs`, `lib/seasonGrade.mjs`, `lib/vetReplay.mjs` | January season grade: step registry `STEPS` + per-step isolation; pure segment table / metrics / labels; the veteran replay R, its gates and drift Q. `lib/vetReplay.mjs` mirrors the app's veteran composition (CR-15). `VETERAN_SEGMENTS` is mirrored in `grading/anchor-policy.md`; README → January season grade |
| `scripts/backtest-run.mjs` | Backtest adapters (injectable loaders): this file (advstats); per-mode adapters (`*-run.mjs`) are listed in README → Module notes — several reach `lib/rookieMirror.mjs` outside `bin/panel.mjs`'s closure |
| `scripts/update-enrichment.mjs` | Enrichment upsert/validate/remove logic |
| `lib/grade.mjs` | Pure scorer — `scoreProjections(GradeInput) → GradeReport`; no I/O |
| `lib/backtest.mjs` | Pure backtest stats; no I/O. `isTeamAggregateId` is the `TEAM_*` pseudo-row filter; `lib/inSeasonEvidence.mjs` is `--inseason`'s pure k-fit; `lib/qbTakeover.mjs` is `--qb-takeover`'s pure fit, `lib/qbRookieLevel.mjs` `--qb-rookie-level`'s; `lib/durabilityMirror.mjs` `--absence`'s mirror of the app's durability rules (CR-28); `lib/gamesCalibration.mjs` `--games-calibration`'s pure fit; `lib/dynastyMirror.mjs` the mirror of the app's dynasty score (CR-32), fed by `scripts/dynasty-asof.mjs`; `lib/ageCurveVariants.mjs` S3b's guarded and within-player age curves; `lib/dynastyRework.mjs` S4a's candidate scores, grid fit and folds; `lib/dynastyBacktest.mjs` the dynasty backtests' shared statistics (S3b/S4a/S5) and the S3 definitions the app copies (CR-33) |
| `scripts/panel-run.mjs` | Panel adapter (injectable loaders); owns the attribution-mode seam — `runFlipGate`, `runFit`, `runFullPipeline` (D6b), `assemblePanel`, `runRookiePanels` (D-8/D-9/D-12/D-13 — debut/ungated/total-points rookie panels) |
| `lib/panel.mjs` | Pure panel/fit logic — feature builders, forward-chain CV, ridge, spearman; no I/O. `buildTeamTotalsForSeason` **must** exclude `TEAM_<abbr>` pseudo-rows (mirror of app `isTeamAggregateId`), now also accumulates `fantasyPts` (team-offense rank input). D6a dispatch lists: README → Module notes. `predictFullPipeline` (D6b) is the real composed 13-factor product. `assembleRookiePanel` takes two enumerators (`season-presence`, `entry-cohort`) sharing one predicate, `rookiePathStateAt`; the uncorrected-fit-predictor guard (CR-15 re-fit trap) throws on any declared `appliedCorrections` |
| `lib/learnedPanel.mjs`, `lib/learnedBench.mjs`, `scripts/learned-panel-run.mjs`, `test-support/lp-scenario.mjs`, `research/learned-projection/` | LP-1a/1b/2a/2b-1a/2b-1b/2b-1c-i/2b-2a research only (tasks `.claude/tasks/learned-projection-1a-harness.md`, `-1b-weekly-bench.md`, `-2a-season-models.md`, `-2b1a-weekly-inputs.md`, `-2b1b-weekly-models.md`, `-2b1c1-weekly-analyses.md` — H/G candidates, registry locks, 2025 held; 2b-1a = `lp/{spec_w,weekly_data,season_prior,era_w}.py` + `run_weekly_inputs.py`, the 2025 trim and weekly inputs, no model; 2b-1b = `lp/{spec_wm,weekly_h,weekly_g,pplays,weekly_models,registry_w,evaluate_w,report_s2b}.py` + `run_weekly_models.py`, the registered weekly layer, labels RB/WR; 2b-1c-i = `lp/{analysis_w,report_s2b1c}.py` + `run_weekly_analysis.py`, report-only (no label, no gate, no fit of G), reads the caches by SHA only; 2b-2a = `lp/confirm.py` + `run_confirm.py`, rehearsal only; 2b-2b = `lp/{confirm25,report_s2b2b}.py` + `run_confirm.py --confirm/--ridge-check`, the one-shot 2025 run; 1b's weekly replay copies app in-season logic, CR-25/CR-27, pinned by a parity fixture whose scenario is `test-support/lp-scenario.mjs`): pure panel/benchmark builders, the exporter adapter (`yearGuard` over every season-keyed loader; `LEARNED_LOAD`) and the first Python in the repo — baselines, as-of guards, clustered bootstrap, Sleeper weekly-projection fetch (`fetch_sleeper_projections.py`, the one sanctioned network call besides smoke; `run_confirm.py --confirm` also runs git fetch/push for its start marker). Never imported by `bin/update.mjs`, a workflow or a served path; cache `.cache/` is git-ignored. README → Module notes |
| `lib/projectionFactors.mjs` | Pure app-factor-multiplier reconstruction for R3-FIT — mirrors the app's leaf factor transforms and their input pipelines. **Cross-repo mirror contract (CR-15)**, now thirteen factors (D6a adds age/depth/teamOffense/qbQuality/efficiency/compBlend) |
| `scripts/check-crons.mjs` | Dead-man detector for the scheduled workflows; reads only `manifest.json`; a capture-only miss or a missing snapshot date opens an issue |
| `.github/workflows/` | Eleven uniform ingest jobs (mostly weekly; `nflverse-snaps` yearly, `nflverse-rosterweekly` daily) delegate to the reusable `_ingest.yml` (`workflow_call`) template. Five are deliberately **not** callers (`nflverse-playerstats`, `weekly-ktc`, `cron-deadman`, `smoke-test`, `daily-snapshot` — a browser capture `_ingest.yml` cannot express). Triggers and per-job detail: README → [GitHub Actions](README.md#github-actions). Purge: `bin/purge-cdn.mjs`; URLs: Invariant 8 |
| `nfl/`, `college/`, `ktc/`, `nflverse/`, `snapshots/` | Served data families — a section each in [data-catalog.md](data-catalog.md), schemas in README → [File schemas](README.md#file-schemas) |
| `ktc/quarantine/` | Scrapes rejected by the Spearman ordering / QB-count / row-count guard — script-produced, **not** manifest-registered, **not** app-read; review and promote manually |
| `nflverse/playerids.json` | gsis_id→sleeper_id crosswalk — read server-side by `update-advstats.mjs`/`update-gamelogs.mjs` **and** by the app's `loadPlayerIds` (KTC / draft / college joins, CR-31) |
| `enrichment/` | The only hand-authored tree: coaching / scheme / injuries / notes, edited **only** via `bin/enrich.mjs` (Invariant 2) |
| `backtests/`, `grading/`, `verification/` | Analysis output from `--write`, and the dated computed-stats verification reports (app `scripts/verify/`, read-only). The `<date>-*-verdict.md` reports, `<date>-age-curve-gap.md` and `verification/` outputs are deliberately **unregistered** — a documented Invariant 3 exception |
| `manifest.json` | Index of every script-written file (Invariant 3) |
| `data-catalog.md` | Living dataset index — every ingest slice updates its family's row (Done-definition) |
| `raw/` | Unprocessed Sleeper API responses |

---

## Invariants

1. **Append-only for historical data.** Completed past seasons are never overwritten except to correct an error (requires a committed diff explaining why). Files with `inProgress: true` in manifest.json are in-season and may be re-exported (exception: KTC snapshots always register `inProgress: true` as a "current-value" marker yet remain append-only and are never re-exported — see Invariant 5).

   *Each rewrite under this invariant records what, why and the proof in `git log` and in the family's row in [data-catalog.md](data-catalog.md).*

2. **Never hand-edit primary data files** (`nfl/`, `college/`, `ktc/`, `snapshots/`). They are script-produced. Only `enrichment/` is hand-authored, and only via `bin/enrich.mjs`—direct JSON edits bypass validation.

3. **manifest.json is the index.** Every script-written file must be registered with `recordCount`, `schemaVersion`, `lastModified`, and `inProgress` maintained. Treat manifest field names as a public API (CR-04 in the cross-repo index).

4. **schemaVersion discipline.** Current versions: NFL season-totals **v4**, CFBD college stats **v2**, projection snapshots **v3** (D1a — adds `inputStatus`; the D1b commit gate rejects anything below v3), KTC snapshots **v1**. Bump `schemaVersion` only on an incompatible layout change, raising the app's `MAX_SUPPORTED_SCHEMA` first. The ceiling covers every family the app reads through `tryDataStore`, snapshots included (CR-26).

5. **Snapshots are permanent.** Keyed by UTC date; never overwritten within a day (first-league-of-the-day-wins). KTC snapshots are append-only with content-hash dedup — no commit when content is unchanged. A scrape that fails the Spearman ordering, QB-count or row-count guard is written to `ktc/quarantine/` (script-produced, unregistered, app-ignored) rather than `ktc/`, so a false trip never loses data; it is not "primary data" under Invariant 2.

   `nfl/players-state/<date>.json` is date-keyed, append-only and content-hash-deduped like KTC (dedup excludes the churning `newsUpdated`/`searchRank`), but registers `inProgress: false` — each dated file is a completed, immutable capture. KTC's `inProgress: true` "current-value marker" is legacy; do not propagate it. A same-day re-run against changed upstream overwrites that day's file (dedup is the only check).

   **All `nflverse/` families are script-produced primary data and must never be hand-edited.** They register **`inProgress: false` even while the current-season file mutates weekly** — deliberately unlike `nfl/season-totals`: the app has no live fallback for them. Weekly mutability is handled by content-hash dedup here plus `lastModified`-driven cache invalidation app-side. Do not change this to `inProgress: true`.

6. **Enrichment schemas are contracts.** Each file has required fields per entry. `injuries.segmentStartWeek` must match an absence segment in the matching season-totals file. `add` is an upsert keyed by natural key. Orphaned entries (no matching season-totals player/team) are flagged by `validate`; the app silently ignores them.

7. **Yearly maintenance.** At each season start, update `NFL_SENTINELS` in `lib/validate.mjs` to reflect the current player landscape.

8. **CDN purge URLs for season-keyed files (`nflverse/roster`, `nflverse/advstats`, `nflverse/schedule`, `nflverse/gamelogs`, `nflverse/teamcontext`, `nflverse/oline`, `nflverse/snaps`, `nflverse/depth`, `nflverse/rosterweekly`) must be built from the NFL season surfaced by the node step (`setStepOutput('season', …)` → `${{ steps.fetch.outputs.season }}`), never `date -u +%Y`. Calendar year and resolved season diverge Jan–Feb; KTC is exempt (date-keyed).**

9. **Grading reads are never recomputed.** `bin/grade.mjs` joins captured projections to captured outcomes — it never re-runs the projection pipeline. The GradeReport is fully determined by the snapshot and outcome files at read time. *Grading MAY recompute actual fantasy points from stored `stats` under the snapshot's `scoringSettings` (a deterministic dot-product).*

10. **Tests never read paths a scheduled workflow writes** — `ktc/`, current-season `nfl/`/`nflverse/` files, `playerids.json`, the newest `snapshots/` capture. Pin to `test/fixtures/` or a completed-season/dated file. Only store-integrity invariants that hold under any valid write (`test/manifest.test.mjs`) read the live store.

---

## Cross-repo contracts (with sleeper-dashboard)

Contracts shared with the app are indexed in the app repo at [`../sleeper-dashboard/docs/cross-repo-registry.md`](../sleeper-dashboard/docs/cross-repo-registry.md); `test/registry.test.mjs` checks its Data sites resolve here. The rule for changing one is `../CLAUDE.md` → *Cross-repo rule*.

---

## Sibling repo

`sleeper-dashboard` is the React app that consumes this repo's files and produces the snapshots imported here; its README documents the projection pipeline and data-store consumption.

The canonical signal/feature registry — classifying every raw source, computed factor, and ephemeral capture by layer, coverage, and reconstructable-vs-ephemeral status — lives in the app repo at `docs/signal-registry.md`.

---

## Workflow convention

Workflow convention, review loop, how to talk to Anton, and model routing live in the parent folder's CLAUDE.md (`../CLAUDE.md`), which loads automatically for sessions started in this repo. Repo-specific rules (done-definition, git workflow) stay below.

---

## Done-definition

Before reporting a task complete:
1. Run `npm run smoke` — fix any red. Each new or changed test in `test/` must be shown to fail: temporarily break the behaviour it guards (or revert the change), confirm red, restore. A test that stays green is rewritten before commit. For each test the task file specifies, check every assertion it names is actually made. For each new or changed test, apply the task file's named red-step mutation, show the test fail on it, then revert. A substitute red step must say why it still triggers the named defect, or the test counts as not shown red.
2. For enrichment changes, run `npm run validate:enrichment` — fix any red.
3. For any change touching a data file, confirm `manifest.json` is updated.
4. Plan review: invoke the plan-reviewer subagent on the task file at the end of Session 1, before Session 2 — see [Workflow convention](#workflow-convention) (see ../CLAUDE.md).
5. For any change that adds a served family or alters a family's coverage/schema/gate, update its `data-catalog.md` row in the same change.
6. Hand back to Session 1 for verification — the hand-back contract is in [Workflow convention](#workflow-convention) (see ../CLAUDE.md).

---

## Session git workflow

Data captures (snapshots, nflverse/ktc/season-totals files, the manifest updates they bring) are committed and pushed promptly — capture-only, and the cron pushes to the same branch — see [git-workflow.md](git-workflow.md) for why.

Code and task-file changes (`.claude/tasks/`, `src/`, `lib/`, `scripts/`, `bin/`) push only after sign-off: the task file holds a committed `## Verification` section plus a line `Signed off by Anton YYYY-MM-DD`, and Anton replied "signed off" in Session 1. Until then the slice stays local; `git pull --rebase origin main` before the eventual push, as below. Enforced by `.claude/hooks/push-guard.sh` (PreToolUse on `git push`; tests: `push-guard.test.sh`). Code-only fixes without a task file may instead carry `Signed off by Anton YYYY-MM-DD` in every code commit message; edits to existing task files are not gated.

**Pre-verification rebase.** For any slice with unpushed commits of its own — code, task file, agent, config or docs — Session 1 runs `git pull --rebase origin main` **before writing the `## Verification` section**, and again before sending the sign-off ask if new captures landed. Every commit ID the slice cites about itself (task file, verdict, grading/backtest artifacts, sign-off ask) is taken after that rebase. An artifact that prints its own commit ID is generated after the pre-verification rebase, or cites file/registration hashes instead where the slice has them (LP registry pattern).

- `git pull --rebase origin main` **before** any push — the scheduled Actions push to main on cron and will reject a stale push.
- `manifest.json` conflicts resolve as a **union** — every entry from both sides, never one side wholesale.
- A session whose purpose is *removing* entries resolves as **union minus its own deletions**; the plain union rule would resurrect a deletion landing in the same rebase window.
- A conflict that is not a clean union: stop and report for a human decision, do not guess.
- Plain `git push origin main` — **never `--force`**, including after a rejected push.
- **Cross-repo commit IDs.** Before writing a commit ID from the other repo, run `git pull --rebase` there and cite the IDs it has afterwards. If a push-time rebase still changes cited IDs, fix the citations in the same push session, before reporting done.

Full sequence, conflict verification commands, and the post-push CDN purge: [git-workflow.md](git-workflow.md).

---

## Self-maintenance

**This file has a hard ceiling of 25,000 bytes, enforced by `test/claudeMdSize.test.mjs`.**
It is a navigation-and-rules layer, not a second README. A change that would breach the ceiling
**prunes in the same commit** — it does not raise the ceiling. Per-file detail belongs in README →
[Module notes](README.md#module-notes); per-family coverage in [data-catalog.md](data-catalog.md).
Nothing here records history — rows state what is true now, and `git log` holds the rest.

Keep this file current as part of every task's done-definition. If a change adds or renames a `bin/` subcommand, a `package.json` script, a data folder, a manifest field, or an enrichment/snapshot schema, update the relevant section in the same change.

When a change adds, removes, or alters the historical coverage of an ingested field, stat key, data source, or enrichment entry, update the family's row in [data-catalog.md](data-catalog.md) (this repo's storage registry) and note the change (Source / Historical coverage / Reconstructable-vs-ephemeral) in your task summary so the app repo can update the canonical signal registry at `docs/signal-registry.md`.

Contract changes follow `../CLAUDE.md` → *Cross-repo rule*, including the index entry for a new coupling.
