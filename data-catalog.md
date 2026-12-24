# Data catalog

The storage registry of every served data family in this repo: what it is, where it lives, how it
refreshes, what joins it, and what's honestly missing. One section per family; `manifest.json`
stays the machine-readable index — this doc adds the semantics. The *signal* registry (how the app
consumes fields) lives in the app repo at `docs/signal-registry.md`; link, don't merge.

**Doctrine:** all banked data is capture-only/view-only unless an entry in the Cross-repo contract
registry ([cross-repo index](../sleeper-dashboard/docs/cross-repo-registry.md)) says otherwise — it never silently feeds projection/scoring/grading. Gaps are honest: an
upstream-absent year stays absent and documented; nothing is zero-filled, fabricated, or
back-dated. Served paths follow the ad-blocker-safe naming rule (no `adv`/`ad`/`ads`/`analytics`/
`tracking` tokens; the legacy `nflverse/advstats/` path is a known parked violation — do not
propagate the pattern).

**Append convention:** every slice that adds or changes a served family MUST add/update its row
here in the same commit (CLAUDE.md Done-definition). Coverage cells must match `manifest.json`.

**Provenance note (B1, 2026-07-03):** `lib/nflverse.mjs`'s `STATS_BASE` constant switched from the
nflverse legacy `player_stats` release tag (frozen 2025-05-06; missing a valid 2019 asset and all
2025+ assets) to the current `stats_player` tag on **2026-07-03**. This affects the two families
that share `fetchPlayerStatsCsv` — advstats (§10) and gamelogs (§12). Their pre-B1 shipped seasons
(2012–2018, 2020–2024) were fetched from the frozen legacy tag before the switch; the 2019 and 2025
seasons added by B1 were fetched from the live `stats_player` tag after it. Both eras are
header-compatible (column lookup by name; 2025 adds one additive `game_id` column) so the split
does not affect served shape — it is recorded here so provenance stays honest, not silent. See each
family's Source + provenance field below for the per-family detail.

_Reconciled against manifest.json by `test/manifest.test.mjs` on every `npm test` run — see Catalog-vs-manifest reconcile below._

---

## Sleeper season totals
- **Served path / subcommand / refresh:** `nfl/season-totals/<year>.json`; `bin/update.mjs nfl` (`--year` optional, defaults to the live season); **`.github/workflows/nfl-season-totals.yml`, Fri/Mon/Tue 06:13 UTC (season-totals-cadence.md, 2026-10; was Tuesday weekly)** — in-season files (`inProgress: true`) are re-exported on every run; between Friday and Tuesday the current week is partly played, a week-1 run with < 16 teams played exits cleanly, and any failed Sleeper week fails the run without writing; the validator's full-season floor is self-calibrating (`lib/validate.mjs` `validateNflSeason`, §2.1) so a partial in-season file no longer fails it; a completed season on the scheduled path SKIPS rather than writes (§2.3 — the old manifest-based refusal could still write a sealing regression on the very first run after the season closes; `--force` remains for a deliberate interactive correction)
- **Source + provenance:** Sleeper stats API, aggregated server-side (`lib/sleeper.mjs`)
- **Grain:** player-season + `weeklyPoints`/`weeklyStatus` arrays + (non-`TEAM_*`, `gamesPlayed > 0` rows) per-week `weeklyStats: { [week]: { [key]: number } }` — that `'P'` week's non-zero stat values, a denylist (every `stats` key except `idp_*`/`punt*`, `RATE_KEYS`/`*_lng`, `pts_half_ppr`/`pts_ppr`/`pts_std`/`pts_idp`, `pos_rank_*`, `fan_pts_allow*`, `gp`/`gs`/`gms_active`/`snp`, `*_snp`, `rec_ypt`); weeks sum to the season `stats` value; a played week with no kept value is omitted; absent field = not covered (the app ratio-scales that row). View-only: displayed weeks and ±SD, no projection input; `weeklyPoints`/`scoringBasis` stay half-PPR. No `schemaVersion` bump (still 4). Added ≈ +0.9–1.4 MB raw / +140–225 KB gz per season file
- **Join id(s):** sleeper_id (native key)
- **Coverage:** 2012–2025; snap/RZ usage keys ≈2020/2021+ only; per-season `team` (schemaVersion 3); Market Efficiency-set keys (`pass_sack`, `pass_air_yd`, `rush_yac`, `rec_drop`) 2012+, `rush_btkl` 2015+ (zero finite rows 2012–2014) — app-side contract CR-19, view-only; forward bye inference (`weeklyStatus` code `'B'`, D-1) applies **only** to the current/future season's ingest from 2026-08-24 on — every completed 2012–2025 file keeps `'X'` at every bye, permanently (Invariant 1: no re-derivation)
- **`'D'` semantics (CR-28, absence-classification + absence-role D-76, effective 2016+):** `'D'` marks a played team-week the player did not play. For a non-`TEAM_*` row from 2016, with `pairs` = the weekly-roster (team, status) pairs `nflverse/rosterweekly/<year>.json` lists for the player that week: if some pair has a status in `MISSED_ROSTER_STATUSES` (`ACT`/`INA`/`RES`/`PUP`) on a team whose `TEAM_*` row is `'P'` that week, the slot is `'D'` — an omitted `'X'` is promoted, a Sleeper `'D'` kept; if pairs exist and none is such a pair (a role state: `DEV` practice squad, `CUT`, `EXE`, `E01`, `E14`, `TRC`, `TRD`), the slot is `'X'` — a Sleeper `'D'` is demoted; with no listing that week the slot stays as Sleeper wrote it, in both directions (a week missing from the file is not evidence). `'P'` and `'B'` are never touched. `dnpWeeks` counts the `'D'` slots and `availability` follows. Every `update-nfl.mjs` run classifies (a missing roster file throws, except a new in-progress season's first file); 2012–2015 stay Sleeper-only (season-level status). **Correction note: Invariant-1 rewrite #3 (absence-classification, `c7cfcc7`)** rewrote 2016–2025 in place (`scripts/migrate-absence-roster.mjs`; only `'X'` → `'D'`, `dnpWeeks`, `availability`) — one-way: the Sleeper-only baseline is not kept. **Correction note: Invariant-1 rewrite #5 (absence-role, `76b5ddf`)** — 2017, 2018, 2020–2025 in place (`scripts/migrate-absence-role.mjs`; only `'D'` → `'X'`, `dnpWeeks`, `availability`). In-season a week's gameday inactives reach `'D'` one run after the games (roster refresh 06:23 UTC, after the 06:13 run), and a role week reads `'D'` until that refresh lists it
- **`weeklyStats` coverage (weekly-scoring-keys, D-47):** 2012–2025 on every played non-`TEAM_*` row (28,151/28,151, 0 omitted; verdict `wire`, `grading/2026-10-15-weekly-basis-verdict.md`), forward from 2026 via `update-nfl.mjs` (`validateNflSeason` `requireWeeklyStats`). **Correction note: Invariant-1 rewrite #4 (weekly-scoring-keys, `1cef699`)** rewrote 2012–2025 in place (`scripts/migrate-weekly-stats.mjs`; adds `weeklyStats` **only** — every other field deep-equal; a row whose fresh Sleeper re-fetch disagrees with the stored row gets no field) — an enrichment, not an error correction; `recordCount`/`schemaVersion: 4` unchanged, `lastModified` moved. Reconstructable (re-fetchable from Sleeper); contracts CR-02/CR-14 in the [cross-repo index](../sleeper-dashboard/docs/cross-repo-registry.md).
- **`weeklyStats` keys and exclusion rule (CR-02/CR-14):** a played (`'P'`) week carries that week's non-zero values of every key except the denylist applied by `isWeeklyStatsExcluded` in `lib/sleeper.mjs` (exact keys in `WEEKLY_STATS_EXCLUDED_EXACT`, incl. its frozen `RATE_KEYS` copy, plus the prefix/suffix rules: `idp_*`/`punt*`, `*_lng`, `pts_half_ppr`/`pts_ppr`/`pts_std`/`pts_idp`, `pos_rank_*`, `fan_pts_allow*`, `gp`/`gs`/`gms_active`/`snp`, `*_snp`, `rec_ypt`; `weeklyScoringStats` keeps the finite non-zero values); a played week with no such value is omitted; every kept key's weeks sum to the season `stats` value; the app scores each week with `scoreSeasonStats` under the season's first-down emission flag. Adding a key to the denylist, or dropping or zero-filling one, silently reverts that row's displayed weeks and ±SD to ratio scaling.
- **schemaVersion:** 4 (app `MAX_SUPPORTED_SCHEMA=4`) — F-24 (2026-08-24) bumped 3→4: `idp_*` (17 keys) and `punt*` (6 keys) dropped from every non-`TEAM_*` row's `stats`; files also minified (`nfl/season-totals/` only — every other served family stays pretty-printed)
- **Sparsity gate:** none — sentinel validation (`NFL_SENTINELS`) + finiteness sweep instead
- **Null semantics:** keys preserved as-is from Sleeper; `pass_rtg`/`cmp_pct` are weekly sums, never season-valid (rate-trap note)
- **`gamesPlayed` definition:** Sleeper `gp` (count of `'P'` weeks); ~2.5% of skill player-seasons 2020–2025 include a game with no snap per nflverse (D-77, fix scheduled — any-snap definition decided 2026-10-28, `.claude/tasks/d77-games-played-definition.md`)
- **Consumption:** app-consumed (`src/api/dataStore.js`)
- **Keep-rationale:** the canonical outcome/actuals store
- **Row composition:** each season-totals file's entries are not uniformly player rows — numeric `sleeper_id` player rows; one `TEAM_<abbr>` whole-team aggregate pseudo-row per team (full stat keys, `gamesPlayed`, per-season `team` field; present since 2026-05-19, commit `135d8ac`); `<abbr>` DEF entries (team defenses; no offensive stat keys); and rare legacy suffixed ids (e.g. `1339z`, seen in 2021). **Contract: consumers must exclude `TEAM_*` rows from any cross-player summation** (the app does this via `teamContext.isTeamAggregateId`). The `TEAM_` prefix is a cross-repo contract — renaming or reformatting it is a breaking change to the app's denominator filter. Analysis consumers (`lib/panel.mjs`) exclude `TEAM_*` via `isTeamAggregateId` (mirrored in `lib/backtest.mjs`, 2026-08-08). `TEAM_*` rows are exempt from the F-24 prune (preserved entire, including a `punts` key some of them carry).
- **`team` (v3+, per-season):** scoring-load-bearing in the app since the R2 flip (2026-07-11) — projection attribution consumes it; the `aggregateWeeks` dominant-team rule is a silent-scoring-change surface (CR-02 in the [cross-repo index](../sleeper-dashboard/docs/cross-repo-registry.md); the rule: most played weeks, ties → later stint, zero played → last seen, then schedule-domain normalization — any edit changes app projections with no app-side diff). F-24's in-place field delete never moves `team` (verified empty diff across all 14 seasons at migration time); D-1's bye inference reads `team` but never writes it.

## CFBD college stats
- **Served path / subcommand / refresh:** `college/{passing,receiving,rushing}/<year>.json`; `bin/update.mjs cfbd --year [--category]`; no Action
- **Source + provenance:** CFBD API (key required)
- **Grain:** player-season, one record per player (**pivoted envelope, schemaVersion 2, E2 Phase B, 2026-09-03** — previously one row per `(player, statType)`)
- **Join id(s):** `players` keyed by `playerId`; app-side matching via `normalizeCollegeStats`/`collegeMatch.js` (statType keys are a cross-repo contract, CR-05)
- **Coverage:** 2017–2025; pre-2017 exists upstream, unbackfilled (audit B18)
- **schemaVersion:** 2 (E2 Phase B, 2026-09-03 — bumped from 1; an incompatible layout change, under the app's `MAX_SUPPORTED_SCHEMA=4`)
- **Sparsity gate:** per-category distinct-player floor — passing ≥230, rushing ≥700, receiving ≥950 (`lib/validate.mjs` `validateCfbdCategory`, replacing a single `distinctPlayers < 200` floor that was too loose for the two larger families) — plus exact statType-set equality per player and a finite-number check on every stat value
- **Null semantics:** every player carries the category's full statType set (dense — §below); `conference` is never null in the stored data despite the pivot's defensive `?? null`
- **Consumption:** app-consumed (`src/api/dataStore.js` `isValidCFBDRows`, `src/api/cfbd.js` `normalizeCollegeStats`)
- **Keep-rationale:** prospect college drill-down
- **Served shape (schemaVersion 2):** `{ schemaVersion: 2, season, category, generatedAt, rowCount, playerCount, players }` — `players` keyed by `playerId` → `{ playerId, player, team, position, conference, ...statTypes }`, stat values numeric (`parseFloat`d, previously strings). **`rowCount` is the original long-form row count** (this repo's convention: `rowCount` always means source rows, paired with a family-specific `*Count` for the map size — matches gamelogs/teamcontext/oline); **`playerCount`** is `Object.keys(players).length`. Confirmed stable statType sets, dense in every file: passing `ATT, COMPLETIONS, INT, PCT, TD, YDS, YPA` (7); receiving `LONG, REC, TD, YDS, YPR` (5); rushing `CAR, LONG, TD, YDS, YPC` (5).
- **E2 Phase B migration (2026-09-03) — Invariant-1 justification:** this is a **shape migration**, not a correction, rewriting 27 completed-season files — the same class of exception F-24 used, stated with the same rigor. `scripts/migrate-college-pivot.mjs` pivoted all 27 files in place (no re-ingest — the live CFBD API is not re-queried, so this migration cannot be conflated with any upstream revision). **The transform is provably value-preserving, not byte-preserving**: reconstructing long-form rows from each pivoted file and comparing to the original as a set, with `stat` compared **numerically** (`parseFloat` both sides — a raw string comparison fails on all 314,871 rows, not zero, since `stat` was stored as a string and the pivot emits a number), matches on all 314,871 rows across all 27 files with zero missing/mismatched rows. **24,065 of those 314,871 values (7.6%) changed textual form** in the process (`"1.000"`→`1`, `"10.0"`→`10`, `"0.500"`→`0.5`, concentrated in the rate stats `PCT`/`YPA`/`YPC`/`YPR`) — the decimal formatting is not recoverable from the pivoted file. The audit trail is git history plus the retained `rowCount`, which preserves the original row count as provenance. Verification output committed at `verification/college-pivot-phase-b-roundtrip-proof.txt`.

## KTC dynasty values
- **Served path / subcommand / refresh:** `ktc/snapshot-<date>.json`; `bin/update.mjs ktc`; Monday Action
- **Source + provenance:** KeepTradeCut scrape
- **Grain:** player, dated snapshot
- **Join id(s):** name-based app-side, matched to Sleeper IDs at runtime via `src/utils/ktcMatch.js` (app repo)
- **Coverage:** 2026-05-18 → present, weekly; no pre-history exists or can be backfilled (audit DEFER)
- **schemaVersion:** 1
- **Sparsity gate:** per-row validation (finite int 0–9999, non-empty name, known-or-null position, count 250–600) + Spearman ordering guard (ρ < 0.90) QB-count landscape check (< 8 QBs in the top 50) and row-count check (< `KTC_MIN_COUNT` = 475) → `ktc/quarantine/`, unregistered, app-ignored
- **Manifest registration:** every snapshot registers `inProgress: true` (deliberate "current-value" marker — `scripts/update-ktc.mjs`); snapshots remain append-only and permanent regardless (the marker does not mean re-exportable).
- **Null semantics:** position null permitted for rookie picks; rejected otherwise
- **Consumption:** app-consumed
- **Keep-rationale:** market-value time series

## Projection snapshots
- **Served path / subcommand / refresh:** `snapshots/<date>.json`; `.github/workflows/daily-snapshot.yml` (D1b — crons `47 6`, `47 11`, `47 16 * * *` UTC, CR-22 landed in both registries) — headless build+run of the app, gated on `lib/snapshot-capture.mjs` before commit. `bin/import-snapshot.mjs` + `bin/update.mjs snapshots` is now the manual fallback for when the Action is broken
- **Source + provenance:** app-side export (`src/utils/projectionSnapshot.js` writer) — either `daily-snapshot.yml`'s headless Playwright run of the app code, or a human's manual browser export (`bin/import-snapshot.mjs`) as fallback, imported verbatim either way
- **Grain:** player, dated
- **Join id(s):** sleeper_id
- **Coverage:** 2026-05-19 → present. **Gap:** five Monday snapshots are missing — 2026-11-09, 11-16, 11-23, 11-30, 12-07. Cause: GitHub's scheduler started the 16:29 UTC `daily-snapshot.yml` run late, past midnight UTC, so the run stamped the next date. Not backfillable (a snapshot records what the app projected at capture time)
- **schemaVersion:** 3 (D1a — envelope: `targetSeason`, `currentSeason`, `scoringSettings`, `inputStatus`; additive `projectionModelFrom` since D-50, the app's `PRIOR_MODEL_FROM` at capture, absent on earlier captures, no bump; additive per-player `dynasty` (final dynasty score at capture), no bump). The D1b commit gate (`lib/snapshot-capture.mjs`) rejects anything below schemaVersion 3 outright — a v2 snapshot has no `inputStatus` to gate on
- **Sparsity gate:** the D1b commit gate — rejects (does not commit) when `inputStatus.college.loaded` is not `true` (excused only when `detail.years` is exactly `targetSeason − 1` and the manifest holds no college file for that season), when `inputStatus.nflDraft.detail.years` is empty, when `inputStatus.ktc.loaded` is not `true`, when `inputStatus.ktc.count`/`inputStatus.depthChart.count`/player count fall below their observed-run floors, or when `inputStatus.nflDraft.detail.years` omits `targetSeason` (excused Jan–Apr, the pre-draft window, if it holds `targetSeason − 1`). Manual imports via `bin/import-snapshot.mjs` are **not** gated this way — registration there validates shape only, same as before
- **Null semantics:** `projection` field is verbatim app output; no null-handling policy at this layer
- **Consumption:** capture-only (grading input; never re-fed to projection)
- **Keep-rationale:** the graded record of what the app predicted
- **Mechanism-version segmentation (D-15, D-18):** a projection row can come from one of four successive app mechanisms depending on capture date — three on the rookie path (calibration, games ladder, ceiling) and one on the veteran path (the Step 4 up-side gate, app `7b5b055`) — see [grading/anchor-policy.md](grading/anchor-policy.md) for the per-path row-level detection rule and the `capturedAt` cross-check before pooling rows across capture dates in any grading run.

## Grading reports
- **Served path / subcommand / refresh:** `grading/<date>.json`; `bin/grade.mjs --write`; on demand
- **Source + provenance:** derived internally — joins a snapshot to its outcome season-totals file (`lib/grade.mjs`); no external upstream. **Outcome basis is routed per capture (D-44, `resolveOutcomeBasis`):** `projectionBasis: 'league'` captures (from 2026-09-25) grade against league-rescored outcomes; half-PPR captures against half-PPR; mixed-provenance / unknown captures are skipped. `meta` adds `outcomeModel`, `basisClassification`, `provenance`, `positionSource` (additive; `schemaVersion` stays 1)
- **Grain:** snapshot-date
- **Join id(s):** snapshot date ↔ outcome season-totals via sleeper_id
- **Coverage:** on-demand set
- **schemaVersion:** 1
- **Sparsity gate:** none — GradeReport is fully determined by inputs at read time
- **Null semantics:** n/a — derived report, not a sourced dataset
- **Consumption:** banked
- **Keep-rationale:** projection-quality audit trail
- **Note:** `grading/` also holds unregistered `<date>-e0a-verdict.md` and `<date>-r2flip-verdict.md` analysis reports (see Non-served artifacts) — not part of this family. The January season grade (`bin/season-grade.mjs --write`) writes the registered per-capture `grading/<captureDate>.json` for K and the first capture of each veteran segment, plus the unregistered `grading/<runDate>-season-grade-verdict.md` and `backtests/<runDate>-season-grade.json` (aggregates only). Its `rookie` step (P3 Slice B) also writes the unregistered `backtests/<runDate>-rookie-panel.json` and `backtests/<runDate>-rookie-league-panel.json` (the 2013–2026 rookie panels, `half_ppr` and `league`; no verdict md).

## Enrichment overlay
- **Served path / subcommand / refresh:** `enrichment/{coaching,scheme,injuries,notes}.json`; `bin/enrich.mjs`; hand-authored (the one non-script family)
- **Source + provenance:** hand-authored; no upstream API
- **Grain:** entry per natural key
- **Join id(s):** natural key (player id or team abbr + year); orphans (no matching season-totals player/team) flagged by `validate`, app silently ignores
- **Coverage (honest):** coaching 95 entries; scheme/injuries/notes **0 entries** — the manual path demonstrably doesn't fill them (audit B5 supersedes injuries)
- **schemaVersion:** 1
- **Sparsity gate:** `validate:enrichment`
- **Null semantics:** required fields per entry enforced by `validate`; missing required fields reject at write
- **Consumption:** app-consumed
- **Keep-rationale:** context the APIs can't provide

## nflverse rosters
- **Served path / subcommand / refresh:** `nflverse/roster/<year>.json`; `bin/update.mjs roster [--year]`; Tuesday Action (current season)
- **Source + provenance:** nflverse `rosters` release, `roster_<year>.csv`
- **Grain:** player-season
- **Join id(s):** sleeper_id (native column upstream)
- **Coverage:** **2016–2026**; **2012–2015 absent and documented** — upstream files exist but carry only 602–1,158 distinct sleeper_ids, under the shared `MIN_ROSTER_IDS` gate (see backlog slice §6 of `.claude/tasks/data-gapfill-and-catalog.md`)
- **schemaVersion:** 1
- **Sparsity gate:** `MIN_ROSTER_IDS = 1500` (cross-repo)
- **Null semantics:** rows without sleeper_id skipped
- **Consumption:** app-consumed (`src/api/nflRoster.js`)
- **Keep-rationale:** era-accurate team/status for join sanity + drill-down

## nflverse draft picks
- **Served path / subcommand / refresh:** `nflverse/draft/draft_picks.json`; `bin/update.mjs draft`; May 1 Action
- **Source + provenance:** nflverse `draft_picks` release
- **Grain:** pick
- **Join id(s):** name/team/year (app `matchNflDraftToSleeper`)
- **Coverage:** 2010 → present (`MIN_DRAFT_YEAR`)
- **schemaVersion:** 1
- **Sparsity gate:** none — `validateDraft` shape checks
- **Null semantics:** n/a — required fields enforced by shape validation
- **Consumption:** app-consumed (`src/api/nflDraft.js`)
- **Keep-rationale:** draft-capital prior

## gsis↔sleeper crosswalk
- **Served path / subcommand / refresh:** `nflverse/playerids.json`; `bin/update.mjs playerids`; Wednesday Action
- **Source + provenance:** DynastyProcess `db_playerids.csv`
- **Grain:** player
- **Join id(s):** `ids` IS the join (gsis_id → sleeperId, forward map, unchanged since v1). D2 (2026-09-05) adds a
  **reverse** index, `bySleeper` (sleeper_id → gsisId + external ids + draft capital) — no longer forward-only.
- **Coverage:** all-history. `ids`: ~6.2k of ~12.5k source rows (rows lacking `gsis_id` or `sleeper_id` skipped);
  exact count = manifest `recordCount`. `bySleeper`: ~6.4k rows (every row with a `sleeper_id`, including the ~199
  with no `gsis_id`) = manifest-adjacent `sleeperRowCount` in the file (not itself a manifest field). Both refreshed
  by the Wednesday Action.
- **schemaVersion:** 2 (D2 — additive: `bySleeper` added, `ids` unchanged in shape/population; file is now minified)
- **Sparsity gate:** `MIN_PLAYERID_ROWS = 5000` (internal, on `ids`/`rowCount` — unchanged). Two new fill-rate floors
  on `bySleeper`, both internal, deliberately **not** gated by `MIN_PLAYERID_ROWS`'s row-count logic:
  `birthdate` ≥ 0.95 (measured 0.998, 2026-09-05) and `pfr_id` ≥ 0.85 (measured 0.944, 2026-09-05). A third gate is a
  **ceiling**, not a floor — undrafted rate ≤ 0.75 (measured 0.417, 2026-09-05) — the counterpart check for
  `draft_round`/`draft_pick`/`draft_ovr`, which are deliberately never floor-gated (see *Null semantics* below); it
  catches an upstream format break that would mark every row undrafted, without firing on the real ~42% share.
- **Null semantics:** `ids` — rows lacking either id skipped (unchanged). `bySleeper` — `gsisId` is `null` for the
  ~199 rows with a `sleeper_id` and no `gsis_id`; `draft_round`/`draft_pick`/`draft_ovr` are `null` for undrafted
  players (42% of `bySleeper`, verified against `nflverse/draft/draft_picks.json` — this is the *undrafted*
  population, not missing data, so it is **never** fill-rate gated) and the row instead carries `undrafted: true`.
  `ktc_id` is served but only **7% populated** (measured 2026-09-05) — real upstream sparsity, not a parser fault;
  do not plan a join on `ktc_id` without independent backfill.
- **Consumption:** server-side re-key for advstats/gamelogs, **and** read by the app's `loadPlayerIds`
  (`src/api/playerIds.js`) to join KTC (`ids[gsisId].name` = KTC's spelling), the NFL draft (`draftYear` +
  `draftOvr`) and CFBD college stats (`espnId`) — CR-31 in the cross-repo index.
- **Keep-rationale:** the id substrate every gsis-keyed ingest depends on. D2 widens the parse to also serve
  `pfr_id`/`ktc_id`/`cfbref_id`/`birthdate`/draft capital/`espn_id`/`college`/`team` — all eight, plus `undrafted`,
  already present unparsed in the source file — `birthdate` is the precondition for age-curve grading. (Fix pass 1
  item 1: `espn_id`/`college`/`team` were dropped from the first D2 implementation and are restored in `bySleeper`;
  Audit B6's espn map is unaffected — this is the crosswalk's own `espnId`, not a separate map.)
- **D-10 (rookie-mirror.md §1.1, §9.1b):** `bySleeper.undrafted` (derived `draftRound === null`, `parsePlayerIdsCsv` in `lib/nflverse.mjs` (`:573`),
  ceiling-gated by `MAX_UNDRAFTED_RATE = 0.75` in `lib/validate.mjs`) is the population the app's shipped rookie
  realisation-calibration constants (undrafted: QB 0.67 · RB 0.33 · WR 0.36 · TE 0.28) were **fitted** on. No code
  on the live path reads the flag — `lib/rookieMirror.mjs`'s mirror takes `draftCapitalStatus` as a parameter and
  does not depend on it — but a change to the derivation invalidates the fitted constants even though nothing
  fails. Record only; the never-join warning (`bySleeper.draftPick` is within-round, `draft_picks.json`'s `pick`
  is overall) lives in `lib/rookieMirror.mjs`'s own docstring instead, since that one is genuinely about joins.

## nflverse advanced receiving
- **Served path / subcommand / refresh:** `nflverse/advstats/<year>.json`; `bin/update.mjs advstats --year`; Tuesday 10:47 + Saturday 13:47 UTC Action (`nflverse-playerstats.yml`) — as of playerstats-single-fetch.md (2026-08-31), this family and gamelogs are derived from a **single fetch** of `stats_player_week_<year>.csv` by the `playerstats` orchestrator (`bin/update.mjs playerstats`), so the two families can no longer diverge across a day boundary within the same week; the standalone `advstats` subcommand above still exists (manual runs/backfill/smoke test) and fetches independently when invoked directly
- **Source + provenance:** nflverse **`stats_player`** release (current tag), `stats_player_week_<year>.csv` (weekly rows aggregated season-level; ratios recomputed from components, never summed weekly). **All 14 seasons (2012–2025) now come from the current tag as of the 2026-08-31 re-ingest** — the provenance split that used to exist here (legacy `player_stats` tag for most seasons, current tag for 2019/2025/2016) is retired; every season was re-fetched from the current tag as a side effect of the grain fix below. Historical note, kept for the audit trail: 2019's legacy-tag asset was a permanently broken "starter" upload and 2025 was never mirrored to the legacy tag at all (both filled from the current tag by B1, 2026-07-03); 2016's legacy-tag asset was corrupted (Σ airYards ÷ Σ targets read 3.96 against a 7.80–9.07 archive range) and was re-ingested from the current tag on 2026-08-30, reading 8.48 (advstats-2016-gate.md / reingest-2016.md). Both eras are header-compatible (2025 adds one additive `game_id` column; parsers resolve columns by name).
- **Grain:** player-season, **regular season only** (WR/TE/RB). `aggregateAdvReceiving` filters to `season_type === 'REG'` at ingest (advstats-grain-and-share.md, 2026-08-31) — postseason rows are excluded from both the player totals and the team-share denominators, so a player whose entire season in this file was playoff games is not emitted at all. Postseason is deliberately not served as a `components` sibling block (no consumer exists on either side) but remains one `season_type` filter away in the same source CSV for anyone who later needs it.
- **Join id(s):** sleeper_id (re-keyed via crosswalk)
- **Coverage:** **2012–2025 complete** (2019/2025 filled by B1 after the frozen legacy-tag fix)
- **schemaVersion:** 1 (unchanged by the 2026-08-31 grain/weight re-ingest — layout is byte-identical, only values and row membership moved)
- **Sparsity gate:** `MIN_ADVSTATS_ROWS = 250` (cross-repo). `lib/validate.mjs` `validateAdvStats` also asserts a season-level air-yards plausibility band, Σ`airYards` ÷ Σ`targets` ∈ `[AY_PER_TARGET_MIN, AY_PER_TARGET_MAX]` = `[6, 11]` (`lib/nflverse.mjs`, **regular season only** as of 2026-08-31) — a forward guard against the legacy-tag corruption above, not a coverage floor.
- **Null semantics:** ratios null on zero denominators; RB negatives emitted.
- **Consumption:** app-consumed (`src/api/advStats.js`; capture-only factors)
- **Keep-rationale:** opportunity-share truth (targetShare/WOPR/RACR). Path-naming: known ad-blocker-rule violation, parked.

## nflverse schedules
- **Served path / subcommand / refresh:** `nflverse/schedule/<year>.json`; `bin/update.mjs schedule [--year|--all]`; Friday Action
- **Source + provenance:** nfldata `games.csv`
- **Grain:** game
- **Join id(s):** `gameId`, team abbrs (+ season-totals per-season `team`)
- **Coverage:** 1999–2026
- **schemaVersion:** 1
- **Sparsity gate:** `MIN_SCHEDULE_GAMES = 200` (cross-repo)
- **Null semantics:** numOrNull; temp/wind honestly null indoors
- **Consumption:** app loader (`src/api/nflSchedule.js` pattern)
- **Keep-rationale:** game context (lines, roof/surface/weather) for every player-game join

## nflverse per-game stats
- **Served path / subcommand / refresh:** `nflverse/gamelogs/<year>.json`; `bin/update.mjs gamelogs [--year|--all]`; Tuesday 10:47 + Saturday 13:47 UTC Action (`nflverse-playerstats.yml`) — as of playerstats-single-fetch.md (2026-08-31), this family and advstats are derived from a **single fetch** of `stats_player_week_<year>.csv` by the `playerstats` orchestrator (`bin/update.mjs playerstats`), so the two families can no longer diverge across a day boundary within the same week; the standalone `gamelogs` subcommand above still exists (manual runs/`--all` backfill/smoke test) and fetches independently when invoked directly — `--all` is unaffected by the orchestrator and always fetches per season
- **Source + provenance:** same `stats_player` weekly asset as advstats, mined per-game. **Provenance split** (same mechanism as advstats above): seasons 2012–2015, 2017–2018 and 2020–2024 originate from the frozen legacy `player_stats` tag (used by this repo's `STATS_BASE` until 2026-07-03); seasons 2019 and 2025 were added by B1 on 2026-07-03 from the live `stats_player` tag. **2016 was re-ingested on 2026-08-30** from the current tag, correcting the same corrupt legacy-tag asset as the advstats family (REG-only Σ airYards ÷ Σ targets moved from 3.90 to 8.38; advstats-2016-gate.md / reingest-2016.md).
- **Grain:** player-game (QB/RB/WR/TE/FB)
- **Join id(s):** sleeper_id
- **Coverage:** **2012–2025 complete** (2019/2025 filled by B1)
- **schemaVersion:** 1
- **Sparsity gate:** `MIN_PLAYERGAME_ROWS = 3000` (cross-repo). `lib/validate.mjs` `validateGameLogs` also asserts the same season-level air-yards plausibility band as advstats, Σ`receivingAirYards` ÷ Σ`targets` (all rows, REG+POST) ∈ `[AY_PER_TARGET_MIN, AY_PER_TARGET_MAX]` = `[6, 11]` (`lib/nflverse.mjs`) — a forward guard against the legacy-tag corruption above, not a coverage floor. **As of the 2026-08-31 advstats grain fix, this basis is no longer shared with advstats** — gamelogs stays REG+POST (unfiltered `parsePlayerGameLogs`), while advstats became regular-season-only; the two families now use the *same* `AY_PER_TARGET_MIN`/`MAX` constants against *different* underlying row sets, not a shared basis (advstats-grain-and-share.md §3.4). Deliberately does NOT also carry advstats' `|airYardsShare| ≤ 1` bound: five per-game rows legitimately exceed it (team net air yards near zero on behind-the-line passes; gamelogs-airyards-gate.md §1.3).
- **Null semantics:** omit-on-null (absent key = null, never 0); per-game rate fields verbatim, never summed; `fantasyPoints*` are nflverse scoring, never grading input
- **Consumption:** app loader `src/api/nflGameLogs.js` — **view-only contract** (must never feed projection/scoring/grading)
- **Keep-rationale:** per-game drill-down grain

## nflverse team-context
- **Served path / subcommand / refresh:** `nflverse/teamcontext/<year>.json`; `bin/update.mjs teamcontext [--year|--all]`; Sunday Action
- **Source + provenance:** nflverse **`pbp`** release, `play_by_play_<year>.csv.gz` — derive-and-discard (the ~140MB decompressed CSV is never committed; only the derived team-week rows are). **Era-remap provenance note:** pbp's `posteam`/`defteam`/`home_team`/`away_team` columns are normalized to **current**-franchise codes in every season; this pack remaps them to the era-accurate domain (`LA→STL` ≤2015, `LAC→SD` ≤2016, `LV→OAK` ≤2019) via `eraTeam()` so keys match this repo's schedule/season-totals join domain. **This is the INVERSE of the `nflverse/gamelogs` per-season `team` decision**, which deliberately keeps the nflverse (current-franchise) domain — the two families have different join targets; do not "fix" one to match the other.
- **Grain:** **team-week — TEAM-keyed, the first non-player family** (every other served family is `sleeper_id`-keyed)
- **Join id(s):** era-accurate team abbr → season-totals per-season `team` / gamelogs `games[].team` / schedule teams; `gameId` → schedule (verbatim, no remap needed)
- **Coverage:** 2012–2025 backfill + current (`MIN_TEAMCONTEXT_SEASON`); xpass/PROE upstream boundary 2006 — moot at this family's 2012 floor, documented for any future widening; era remap LA/LAC/LV boundaries documented above
- **schemaVersion:** 1
- **Sparsity gate:** `MIN_TEAMCONTEXT_ROWS = 60` (cross-repo)
- **Null semantics:** rates null on zero denominator (never fabricated); a bye week is an absent row (no placeholder); components + rate both stored — rates never summable, only recomputed from summed components (season-figure recipes documented alongside the served family in README.md)
- **Consumption:** banked view-only until the app loader ships; the projection-engine refactor consumes it later under its own task
- **Keep-rationale:** cross-position context substrate — PROE (pass-tilt), pace, red-zone tendencies (kicker/TD-scorer equity), and defense-faced EPA splits (pass-funnel/run-funnel) condition every position's projection, not just one

## nflverse oline (OL composition, ESPN depth charts)
- **Served path / subcommand / refresh:** `nflverse/oline/<year>.json`; `bin/update.mjs oline [--year|--all]`; Saturday Action
- **Source + provenance:** nflverse `depth_charts` release (ESPN feed), `depth_charts_<year>.csv`. Pre-2025 assets (`depth_charts_2024.csv` and earlier) use a different legacy NFL-feed schema entirely (`season,club_code,week,…,depth_position`) and are deliberately unparsed
- **Grain:** team × ISO-week × slot-rank — one state per (team, ISO-week), reduced from upstream's near-daily cadence by keeping only the week's max-`dt` chart (loss-free; upstream retains the full daily history)
- **Join id(s):** team abbr (schedule-domain, current 32 codes only — ESPN era needs no historical era remap); `gsisId`/`espnId` verbatim per OL entry, no sleeper_id re-key (OL are largely absent from the DynastyProcess crosswalk)
- **Coverage:** 2025 → present (`MIN_OLINE_SEASON`); pre-2025 exists upstream in the legacy schema, unparsed, reconstructable later
- **schemaVersion:** 1
- **Sparsity gate:** `MIN_OLINE_ROWS = 160` (internal — not a cross-repo contract; the app has no floor)
- **Null semantics:** absent week = no chart published that week (honest-null, never fabricated); `gsisId`/`espnId` null when upstream empty; placeholder ids (e.g. `"WIL597533"`) kept verbatim, format not validated
- **Consumption:** the app's team depth view (`/teams/:abbr?view=depth`) reads the latest `states[]` entry per team via `src/api/nflOline.js`; CR-35 pins the `teams[abbr].states[].{dt, date, ol[].{slot, rank, name, gsisId, espnId}}` shape (D-91). No projection, grading, or backtest path reads this family
- **Keep-rationale:** forward-capture insurance for OL composition/depth signal; Sleeper cannot express OL slots (0 of 510 OL records carry a depth-chart slot), so this is the only mechanical source for this signal

## nflverse snap counts (PFR-sourced offensive snap shares)
- **Served path / subcommand / refresh:** `nflverse/snaps/<year>.json`; `bin/update.mjs snaps [--year|--all]`; yearly Action (`nflverse-snaps.yml`, mid-February — post-season, in-season weekly refresh out of scope for this family). Default season = last completed; a real default run with no file or no skill rows fails
- **Source + provenance:** nflverse `snap_counts` release (PFR-sourced), `snap_counts_<year>.csv`. **R1-SNAPS (this family) exists to widen the panel/backtest's snap-share predictor past Sleeper's own `off_snp`/`tm_off_snp`, which are only populated 2020+** — see `nfl/season-totals`'s coverage row
- **Grain:** player-season, aggregated from player-game rows; REG only (same rule as advstats/gamelogs)
- **Join id(s):** `pfr_player_id` → `sleeper_id` via the D2 crosswalk (`nflverse/playerids.json` `.bySleeper[*].pfrId`, reversed in-memory — there is no natural pfrId-keyed index on disk)
- **Coverage:** 2013–2025 (`MIN_SNAPS_SEASON = 2013`, **not** the 2012 floor the other four nflverse families share — measured live 2026-09-06: `snap_counts_2012.csv` exists upstream [HTTP 200] but is header-only with zero data rows; 2013 is the first season with real rows)
- **schemaVersion:** 1
- **Sparsity gate:** `MIN_SNAPS_ROWS = 3000`, enforced **post-crosswalk** — `validateSnaps` sums `games` over the joined `players` map only, not the pre-join `byPfrId` population. `aggregateSnapCounts`'s own `rowCount` (the number this constant's rationale was originally measured against — 2016 = 6,464 rows, 2022 = 7,033 rows, pre-crosswalk) is close but not identical to what the floor actually gates: post-crosswalk, 2016 = 6,397 rows and 2022 = 7,024 rows. 3000 is still comfortably the intended ~50% floor of the post-crosswalk counts (mirroring `MIN_PLAYERGAME_ROWS`' own rationale on a population of the same order of magnitude), so the constant needs no change — only this note did. **This is NOT the sparsity threshold `runSeasonKeyedIngest` skips-and-continues on** — `scripts/update-snaps.mjs` deliberately passes the spine a near-inert floor (1), because every season this family backfills is already complete/published, so a shortfall here is a truncated fetch, not an unpublished season; `lib/validate.mjs` `validateSnaps` enforces the real `MIN_SNAPS_ROWS` floor as a hard throw instead. Join-rate floor `SNAPS_JOIN_RATE_MIN = 0.85` over skill-position players — recomputed from the thirteen committed 2013–2025 files, **0.854–0.995**, not the originally-quoted "0.981–0.999" (fix pass 1 item 1). The floor season is **2013 at 0.8537**, clearing `SNAPS_JOIN_RATE_MIN` by only 0.0037 (about two players): the D2 `pfrId` crosswalk is bounded by Sleeper's own player universe, and a 2013 player who retired before Sleeper existed has no id and never will — attrition, not a defect, and the same ~0.853 effect independently measured in D5's depth-chart planning. The margin at 2013 is thin enough that a crosswalk regression would trip it
- **Team-snap denominator (an assumption, not a certainty):** a team's offensive snaps for a game is the **MAX** `offense_snaps` across every player who appears for that team in that game (computed over ALL positions, including OL — not just the emitted skill positions). Holds because an offensive lineman who never leaves the field makes "max" a good proxy for the team's true offensive play count; measured team-game medians 66–67 with a 41–100 range are consistent with real offensive play counts. Team codes pass through **unchanged** — this source is already historically team-coded per season (2016 carries `LA`/`SD`/`OAK`, matching each franchise's real 2016 name) — `eraTeam()` must never be applied here; `validateSnaps` asserts the three era boundaries (`STL`↔`LA` 2015/2016, `SD`↔`LAC` 2016/2017, `OAK`↔`LV` 2019/2020)
- **Null semantics:** `offPct` is Σ `offSnaps` ÷ Σ (per-team-stint, week-restricted) `teamOffSnaps` — a straight ratio of two honestly-summed components, never an average of a stored per-game rate (CR-10); `null` when a needed team denominator is unusable. Traded players get week-restricted per-team-stint denominators (mirrors `aggregateAdvReceiving`'s traded-player treatment) — a stint's denominator sums only the team-game maxima for the weeks the player actually has a row with that team, never the team's season-wide total
- **`byPfr` bucket — a deliberate departure from the advstats/gamelogs house pattern:** those two families drop unmapped rows to a bare `unmapped` count; at this family's ~99% join rate the unmapped residue is small and worth retaining (the rows that fail to join are the interesting ones), so they are kept in `byPfr`, keyed by their original `pfr_player_id`
- **Served shape:** `{ schemaVersion: 1, season, generatedAt, rowCount, playerCount, unmapped, players, byPfr }` — `players` keyed by `sleeper_id` → `{ pfrId, name, position, team, [traded, teams,] games, offSnaps, teamOffSnaps, offPct }`; `byPfr` same shape, keyed by `pfr_player_id`, for unmapped rows only
- **Consumption:** **ENABLED (D6a, 2026-09-06).** `scripts/panel-run.mjs`'s `DEFAULT_LOAD.loadSnapShare` now re-points at `nflverse/snaps/<year>.json`; `PANEL_DEFAULTS.fromYear` flipped 2020→2013 (`lib/panel.mjs`); `resolveSnapCounts` (`lib/panel.mjs`) is the additive fallback consulted by `computeSnapShare`, `buildCohortPools`'s snap pool, and `attachFactorMultipliers`' `snapShare` branch — season-totals' own `off_snp`/`tm_off_snp` win when present, this family fills the pre-2020 gap, never overrides a real 2020+ value. `lib/backtest.mjs:290`/`bin/backtest.mjs:119` (the standalone D3 self-validation tool) were revisited and intentionally left unwidened — that tool has no injectable loader for this family; its own "pre-2020 dropped" comment is still accurate for what it reads. **Cross-validation measured 2026-09-06 over the 2020–2024 overlap** (this family vs. Sleeper's own `off_snp`/`tm_off_snp`, RB/WR/TE — the real `snapShare` cohort scope): n=2,643, Pearson r=0.9995, mean absolute difference=0.0017 (QB/RB/WR/TE panel-position scope: n=3,057, r=0.9993, MAD=0.0019) — cleared the r≥0.95 gate with a wide margin before this enable
- **Keep-rationale:** banks the 2013–2019 snap-share family (plus the 2020–2024 overlap needed to validate it) against Sleeper's `off_snp`/`tm_off_snp`, which only exist from 2020 — the effective grading panel is 2020–2024 today solely because of this gap; this ingest is the prerequisite for eventually widening it

## nflverse historical depth charts (D5)
- **Served path / subcommand / refresh:** `nflverse/depth/<year>.json`; `bin/update.mjs depth [--year|--all]`; Saturday Action (`nflverse-depth.yml`, weekly in-season — not yearly like snaps, since current-season QB1-change capture is the point)
- **Source + provenance:** nflverse `depth_charts` release, `depth_charts_<year>.csv`. **Two schemas share one release, split at `DEPTH_ESPN_FROM_SEASON = 2025`**: legacy (2013–2024, `season,club_code,week,game_type,depth_team,…,depth_position,…`, `aggregateDepthLegacy`) and ESPN (2025+, the same `dt` schema `aggregateOlineStates` reads, `aggregateDepthEspn`). ESPN-era NFL-week derivation reads the **upstream** nfldata `games.csv` directly (`fetchSchedulesCsv` → `buildGamedayIndex`), never the served `nflverse/schedule` family, which carries no date column at all — CR-08 is not touched
- **Grain:** team × NFL-week × position, ordered array = depth order (with one exposed exception — see Null semantics). ESPN rows are reduced from a near-daily snapshot cadence to one chart per (team, NFL week) by keeping only the rows at that bucket's max `dt` (shares `addToLatestDtBucket` with `aggregateOlineStates`); the winning `dt`/`date` is retained per (week, team)
- **Join id(s):** `gsis_id` → `sleeper_id` via the crosswalk's `.ids` map (primary; 100% populated on legacy, 98.6% on ESPN skill rows); ESPN rows whose `gsis_id` is empty fall back to `espn_id` → `sleeper_id` via `crosswalkFromBySleeper(bySleeper, 'espnId')` — generalizes D4's `pfrCrosswalkFromBySleeper` inversion pattern rather than duplicating it. **Prerequisite:** an ESPN-era season hard-errors if the crosswalk's `bySleeper` is absent or empty (finding 3b) — regenerate to schemaVersion 2 first (`node bin/update.mjs playerids`)
- **Coverage:** 2013–present (`MIN_DEPTH_SEASON = 2013`) — a floor chosen for join/gate defensibility, not upstream absence (the `depth_charts` release itself goes back to 2001); a below-floor `--year` is rejected in `scripts/update-depth.mjs` before the spine ever sees it, since (unlike snaps' 2012) pre-2013 assets carry real rows and would not naturally route through the "not published" skip
- **schemaVersion:** 1
- **Sparsity gates (all in `validateDepth`, not the spine — see Null semantics/Risks):** `MIN_DEPTH_ROWS = 3,500` over joined (non-null) skill rows — measured 2026-09-06 post-join: 2013 (floor, legacy) = 7,718; 2024 (legacy) = 8,611; 2025 (ESPN, post-reduction) = 10,411; **completed seasons only** — the in-progress season instead gets `MIN_DEPTH_ROWS_PER_WEEK = 200` × `max(1, weeks − 1)` (latest week may be partial; measured joined rows/full week: legacy 423–483, 2025 ESPN 549–617, 2026 wk1–3 555/558/569; 200 ≈ 50% of the lowest, 423) plus a week-set shrink guard (fewer weeks than the served current-season file ⇒ throw, refuse to overwrite); 30–32 teams present at week 1 (measured exactly 32 in every season **except 2017**, which has 30 — the MIA@TB week-1 game was postponed to week 11 that season for Hurricane Irma, so both teams' legacy depth-chart rows are genuinely absent from week 1 upstream, not a parser fault; the gate mirrors `MIN_DEPTH_QB1_TEAMS`'s own slack rather than special-casing one season); a depth-1 QB present for ≥30 teams at week 1 (`MIN_DEPTH_QB1_TEAMS = 30`, measured 31/2013, 32/2016, 32/2017, 32/2024 — a gate of 32 would fail the floor season on correct data); skill-position join rate ≥ `DEPTH_JOIN_RATE_MIN = 0.80` over **distinct** ids (not row occurrences — see Null semantics), measured 0.8529/2013 (the floor), 0.9948/2024, 0.9760/2025; per-year team-code assertions at the three boundary pairs (`STL`↔`LA` 2015/2016, `SD`↔`LAC` 2016/2017, `OAK`↔`LV` 2019/2020) — this source is already historically team-coded like snaps; `eraTeam()` must never be applied to it. `scripts/update-depth.mjs` passes the spine a near-inert `minRows: 1` (mirrors `scripts/update-snaps.mjs`'s worked pattern exactly) so a legacy filter mistake can never silently skip a backfill season green
- **Null semantics — two departures from the family's own house pattern, both deliberate:**
  - **An unresolved join is kept as `null` at its original array index, never dropped.** Dropping would shift every later entry down a slot, silently promoting a depth-2 player into the depth-1 slot whenever the true depth-1 player fails to join — verified against finding 5's own measured QB1 number: with position preserved, 2013 measures exactly 31 teams with a joined depth-1 QB; a drop-and-reindex implementation measures 32 (it would credit a team whose *backup* QB happens to have joined), silently contradicting the number `MIN_DEPTH_QB1_TEAMS` is calibrated against. This is the one respect in which the served array is `sleeper_id|null`, not the plain `sleeper_id` its sibling families use.
  - **Legacy `depth_team` is not a total order within a position (finding 6).** Measured on 2013: 2,125 of 6,342 `(club, week, position)` groups share a `depth_team` value, because legacy ranks **within `depth_position`** (the slot) while ESPN's `pos_rank` ranks **within `pos_abb`** (the position) — the two eras measure different things, not the same rank on different schemas. The served array is still deterministic (`depth_team asc, depth_position asc, input order`), but a per-team `depthPositions` sibling — parallel-indexed (nulls included) to each position's id array — is emitted **only when at least one entry carries a non-null `depthPosition`**, i.e. only on legacy-era files; ESPN-era files never have it. The field's mere presence, not just its content, is the cross-era signal — a consumer that only reads the plain arrays would otherwise read the 2024→2025 boundary as a real change in the world rather than a change in what's being measured.
  - Otherwise standard: `unmapped`/`outOfWindow` are honest counts, never fabricated; `week1Qb1[team]` is `null` for a team with no resolved depth-1 QB; `qb1Changed` is `null` at `MIN_DEPTH_SEASON` (no prior season exists) and **throws** (does not silently yield `null`) if a later season's prior-year served file is missing — a silent `null` there would be indistinguishable from the floor season's legitimate one
- **Served shape:** `{ schemaVersion: 1, season, generatedAt, rowCount, playerCount, unmapped, outOfWindow, weeks, week1Qb1, qb1Changed }` — `rowCount`/`playerCount` count resolved (non-null) entries only; `weeks: { [week]: { [team]: { QB: [sleeperId|null,…], RB: […], WR: […], TE: […], [depthPositions], [dt, date] } } }`; `week1Qb1: { [team]: sleeperId|null }` is the depth-1 QB at week 1 REG (index 0, not "any QB present"); `qb1Changed: { [team]: boolean } | null`. `dt`/`date` are present only on ESPN-era team entries (the winning snapshot moment for that team-week's reduction)
- **A later correction to season Y−1 can never propagate into Y**, because Y is completed and `--force`-gated under Invariant 1, so `qb1Changed` for Y goes stale with nothing to detect it — the same limitation `qb1Changed`'s own design accepts by reading a prior *served file* rather than recomputing. A relocation year (e.g. 2016's `STL`→`LA`) also reads as `qb1Changed: true` for the new team code even when the same QB started both seasons, since the comparison is keyed by team code with no era-remap — a known, documented limitation, not a bug
- **Consumption:** **Wired (D6a, 2026-09-06).** `lib/panel.mjs`'s `attachFactorMultipliers` reads `weeks`' latest-available-week depth order for the `depth` factor branch (Step 8 reconstruction) and for QB1 identity (Step 7b `qbQuality`'s `resolveQb1`) — capture-and-measure only, no app/served-family change. Still no app path reads this family
- **Snapshot parity (a measurement, not a gate; task §E):** the app's `snapshots/2026-09-05.json` `teamDepthCharts` targets season 2026, but nflverse depth_charts_2026.csv has zero REG rows as of this measurement (2026 week 1 REG has not been played yet — correctly reads as "not published" and is skipped) — the design's assumption that 2026 week 1 would already be servable did not hold against live source. Substituted the most recent available data (2025 week 18) as the closest directional comparison: depth-1 agreement per position — QB 22/32 (68.8%), RB 16/32 (50.0%), WR 15/32 (46.9%), TE 23/32 (71.9%). Well under 100%, as expected — Sleeper and ESPN/ nflverse maintain independent depth charts; this is not gated and nothing here is "fixed" toward agreement
- **Keep-rationale:** reclassifies `depth_chart_order`/QB1 identity from "ephemeral, never reconstructable" to reconstructable back to 2013 (CR-18) — the prerequisite for D6's depth-order multiplier and QB-change flag to be gradable at all, neither of which has any history today

## nflverse weekly roster status (internal — absence classification, L5)
- **Served path / subcommand / refresh:** `nflverse/rosterweekly/<year>.json`; `bin/update.mjs rosterweekly [--year|--all]`; daily Action 06:23 UTC (`nflverse-rosterweekly.yml`; commits only on change)
- **Source + provenance:** nflverse `weekly_rosters` release, `roster_weekly_<year>.csv` (`season`, `team`, `position`, `status`, `gsis_id`, `sleeper_id`, `week`, `game_type`); REG rows only
- **Grain:** player × REG week → array of `[team, status]` pairs (a traded player can carry two in one week; duplicates kept)
- **Join id(s):** the row's own `sleeper_id`, else `gsis_id` → `sleeper_id` via `nflverse/playerids.json` `.ids`. 2012–2015 GSIS team codes (`ARZ`, `BLT`, `CLV`, `HST`, `SL`) are mapped to the schedule domain (`ROSTER_WEEKLY_TEAM_ALIAS`)
- **Coverage:** 2012–present (`MIN_ROSTERWEEKLY_SEASON`). **Caveat:** reserve lists are week-accurate only from 2016; in 2012–2015 `status` is a season-level value copied onto every week, so `lib/absence.mjs` never classifies those seasons (`MIN_ABSENCE_CLASSIFY_SEASON = 2016`)
- **schemaVersion:** 1
- **Gates (`validateRosterWeekly`):** contiguous REG weeks from 1 (17 through 2020, 18 from 2021 for a completed season); every week ≥ `MIN_ROSTERWEEKLY_WEEK_ROWS = 1500` rows and ≥ `MIN_ROSTERWEEKLY_WEEK_TEAMS = 24` teams (an in-progress season's newest week is exempt); every stored team in the schedule domain (no `LAR`, no GSIS alias key); QB/RB/WR/TE join rate ≥ `ROSTERWEEKLY_JOIN_RATE_MIN = 0.70`
- **Served shape:** `{ schemaVersion: 1, season, generatedAt, rowCount, playerCount, unmapped, weeks, players }`, written minified
- **Consumption:** **internal-only — never read by the app; consumed by `scripts/update-nfl.mjs` on every run, by `scripts/migrate-absence-roster.mjs` and by `scripts/migrate-absence-role.mjs`** (a pure classifier, `lib/absence.mjs`, turns an omitted `'X'` week into `'D'` when the roster lists an available status on a team that played, and a Sleeper `'D'` week into `'X'` when the roster lists a role state — practice squad, released, exempt — on a team that played)
- **Keep-rationale:** Sleeper omits some missed games entirely, so `'X'` undercounts absences; the weekly roster status is the only reconstructable source for those weeks, and the same source shows that a Sleeper `gp 0` row can be a practice-squad or other role week rather than a missed game — it is read in both directions

## Sleeper players-state (weekly status/injury/depth capture)
- **Served path / subcommand / refresh:** `nfl/players-state/<date>.json`; `bin/update.mjs playerstate`; Saturday Action
- **Source + provenance:** Sleeper `/v1/players/nfl` (current-state only; no upstream history)
- **Grain:** player-week snapshot, date-keyed
- **Join id(s):** sleeper_id (native)
- **Coverage:** 2026-07 onward — no backfill possible, upstream is current-state only; this is the whole point of the capture
- **schemaVersion:** 1
- **Sparsity gate:** `MIN_PLAYERSTATE_ROWS = 600` + ≥28 distinct teams; per-record defects (empty/null name/team/position, `active !== true`, invalid `depthChartOrder`) are dropped with a warning rather than hard-thrown, so one malformed record never forfeits the whole capture week
- **Null semantics:** all keys explicit, `null` = upstream null/absent; `newsUpdated`/`searchRank` excluded from the dedup hash (both churn continuously) but still written verbatim
- **Consumption:** capture-only — no app, projection, grading, or backtest path reads this family; activation requires a graded gate
- **Keep-rationale:** the only Sleeper-sourced record of `status`/`injury_status`/depth-chart state over time; every uncaptured week is permanently lost (no server-side history exists)

---

## Non-served artifacts

Outside the catalog contract (not app-consumed; unregistered except where noted):

- **`backtests/`** — offline analysis JSONs written by `bin/backtest.mjs --write`; not wired into smoke, not the snapshot grader; also the E-0a panel/fit artifacts (`<date>-e0a-*.json`) from `bin/panel.mjs --write`, the R2 flip-gate artifacts (`<date>-r2flip-{panel,fit}.json`) from `bin/panel.mjs --flip-gate --write`, and the R3-FIT fitted-exponent artifacts (`<date>-r3fit-{panel,fit}.json`) from `bin/panel.mjs --fit --write`.
- **`grading/<date>-e0a-verdict.md`** — human-readable E-0a verdict written by `bin/panel.mjs --write`; unregistered analysis reports (`<date>-e0a-verdict.md`, `<date>-r2flip-verdict.md`, `<date>-r3fit-verdict.md`) (the registered `grading/<date>.json` family from `bin/grade.mjs` is unchanged). **`grading/<runDate>-season-grade-verdict.md`** and **`backtests/<runDate>-season-grade.json`** — the January season grade (`bin/season-grade.mjs --write`, plan `january-grading-run-a`); unregistered, report-only; `grading/anchor-policy.md` carries the machine-readable veteran segment table.
- **`backtests/<date>-learned-s1a-panel.json`**, **`grading/<date>-learned-s1a-verdict.md`** — LP-1a learned-projection scoreboard (`python3 research/learned-projection/run_benchmarks.py --write`, after `node bin/learned.mjs export`): aggregates only (≤ 5 MB) and the verdict with the pre-registered pass/fail bar and `preregHash`. Unregistered, report-only, app-ignored (Invariant 3 analysis-output exception). The per-player-week research panel and the Sleeper weekly-projection fetch live only in the git-ignored `research/learned-projection/.cache/`.
- **`backtests/<date>-learned-s1b-panel.json`**, **`grading/<date>-learned-s1b-verdict.md`** — LP-1b learned-projection scoreboard with the weekly current-model benchmark (`python3 research/learned-projection/run_benchmarks.py --weekly-bench --write`, after `node bin/learned.mjs export` and `export-weekly`): aggregates only (≤ 5 MB) and the verdict (LP-1a §8 verbatim with `preregHash`, the §9 numbers, the erratum to the LP-1a verdict, stated limits). Unregistered, report-only, app-ignored (Invariant 3 analysis-output exception). `benchw.jsonl` / `benchw.meta.json` live only in the git-ignored `research/learned-projection/.cache/panel/`.
- **`backtests/<date>-learned-s2a-dev-panel.json`**, **`grading/<date>-learned-s2a-dev-verdict.md`** — LP-2a learned season-model run on development folds 2019–2024 (`python3 research/learned-projection/run_season_models.py --dev --write`): aggregates only (≤ 5 MB) and the verdict (every label unconfirmed — the 2025 fold is held; LP-1a §8 verbatim with `preregHash`). Unregistered, report-only, app-ignored (Invariant 3 analysis-output exception). `season-preds.jsonl` / `run-log.jsonl` live only in the git-ignored `research/learned-projection/.cache/models/`.
- **`backtests/<date>-learned-s2b1a-inputs.json`** — LP-2b-1a learned weekly-inputs facts (`python3 research/learned-projection/run_weekly_inputs.py --check --write`): a facts file only (≤ 1 MB) — the trim check per table, scoring parity, each candidate's season-prior reconstruction against `season-preds.jsonl`, fallback priors, weekly row counts, NaN shares, in-season league-mean ratios, run times and SHA-256s; no model, no forecast-versus-outcome metric, no commit id. Unregistered, report-only, app-ignored (Invariant 3 analysis-output exception). `season-prior.jsonl` / `weekly-inputs.pkl` live only in the git-ignored `research/learned-projection/.cache/models/`.
- **`backtests/<date>-learned-s2b1b-dev-panel.json`**, **`grading/<date>-learned-s2b1b-dev-verdict.md`** — LP-2b-1b learned weekly-model run on development folds 2019–2024 (`python3 research/learned-projection/run_weekly_models.py --dev --write`): aggregates only (≤ 5 MB, no commit id) and the verdict (the progression rule first, labels per LP-1a §8 unconfirmed — the 2025 fold is held, hashes only). Unregistered, report-only, app-ignored (Invariant 3 analysis-output exception). The git-ignored caches `research/learned-projection/.cache/models/weekly-preds.jsonl` and `weekly-fits.pkl` (plus the 2b-1a `season-prior.jsonl` and `weekly-inputs.pkl`, read by SHA-256 only) are never committed or served.
- **`backtests/<date>-learned-s2b1c1-analysis.json`**, **`grading/<date>-learned-s2b1c1-report.md`** — LP-2b-1c-i learned weekly-layer analysis on development folds 2019–2024 (`python3 research/learned-projection/run_weekly_analysis.py --write`): aggregates only (≤ 5 MB, no commit id) and the report (rule outcomes first, grid edges, error surfaces, override speeds, bands, exploratory arms — no label, no gate; hashes only). Unregistered, report-only, app-ignored (Invariant 3 analysis-output exception); reads the git-ignored 2b-1a / 2b-1b caches by SHA-256 only and writes none.
- **`backtests/<date>-learned-s2b2a-rehearsal.json`** — LP-2b-2a rehearsal of the held-season confirmation path on 2024 (`python3 research/learned-projection/run_confirm.py --rehearse --write`): per-check maxima (R1–R7, R4c), side-by-side fit settings and one-fold numbers, seconds, threads, hashes; ≤ 1 MB, no commit id, labelled "not a result", no label or gate. Unregistered, report-only, app-ignored (Invariant 3 analysis-output exception); reads the git-ignored caches by SHA-256 only and writes none.
- **`backtests/<date>-learned-s2b2b-ridge-check.json`** — LP-2b-2b real 2024 RIDGE check (`python3 research/learned-projection/run_confirm.py --ridge-check --write`): per position and candidate, RIDGE's `d` and MAE from the held-season path beside the s2a development run's and LP-1a's values, input SHA-256s, threads. Unregistered, report-only, app-ignored (Invariant 3 analysis-output exception); reads the git-ignored caches and writes none.
- **`backtests/<date>-learned-s2b2b-confirm.json`**, **`grading/<date>-learned-s2b2b-confirm-verdict.md`**, **`backtests/<date>-learned-s2b2b-confirm-stop.json`** — LP-2b-2b one-shot 2025 confirmation (`run_confirm.py --confirm --write`; **not yet run**): aggregates only (≤ 1 MB; the start marker's commit, which is on origin) and the verdict (plain words first, readiness, RIDGE report-only, stated limits); the stop record replaces both after a failure past the marker push. Unregistered, report-only, app-ignored (Invariant 3 analysis-output exception). The marker `research/learned-projection/confirm-2025-marker.json` is committed by the runner itself; the per-row `confirm-2025-{season,weekly}.jsonl` live only in the git-ignored `research/learned-projection/.cache/models/`.
- **`raw/`** — legacy one-time dumps (league/roster/user/player-state Sleeper snapshots, 6 files). These 6 are registered in `manifest.json` (the only entries in this section that are) but are not a served family. The earlier 252 `raw/stats-*.json` dumps referenced by `.claude/tasks/retire-raw-stats.md` have already been retired and removed from disk. The eight `raw/cfbd-players-<year>.json` dumps (2017–2024) have likewise been retired and removed (`.claude/tasks/repo-weight.md`, E1) — nothing read them, and they remain recoverable from commit `82235d2`.
- **`ktc/quarantine/`** — script-produced when a KTC scrape trips the row-count check, the Spearman ordering guard or the QB-count landscape check; unregistered, app-ignored; does not exist yet — created on demand by `scripts/update-ktc.mjs` on the first guard trip (no scrape has been quarantined).
- **`ktc/last-checked.json`** + **`nflverse/last-checked-roster.json`** — run markers, not data.

---

## Catalog-vs-manifest reconcile

`npm test` (`test/manifest.test.mjs`) is the live check — a hand-refreshed output block goes stale
by construction (that is exactly how C7's oline gap survived undetected). It asserts, network-free,
against the real `manifest.json` on every run:

- **Contiguity** — for each of ten season-keyed families (the four nflverse families gated by an
  imported `MIN_*_SEASON` constant, plus `nflverse/advstats`, `nflverse/roster`,
  `nfl/season-totals`, and the three `college/*` families, whose floors are documented here rather
  than enforced in ingest), the years present are contiguous from the family's floor to its own
  maximum — a family simply not having reached a later year yet is not a failure, a gap inside the
  range is.
- **Field completeness** — every `manifest.files` entry carries `lastModified`, `schemaVersion`,
  `recordCount`, and `inProgress`.
- **`nfl/season-totals` flag truth** — every year strictly below the family's max year has
  `inProgress: false` (the D-5 tripwire).

## Drift prevention

Three anchors, no new machinery: (1) the header's append convention line; (2) a CLAUDE.md
Done-definition step so no slice completes without its catalog row; (3) `npm test`
(`test/manifest.test.mjs`), which compares coverage against `manifest.json` on every run — cheap
enough to run in any session that touches served data, and CI-enforced rather than run by hand. An
automated reconciliation script is a possible later nicety; out of scope for now.
