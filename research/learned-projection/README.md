# research/learned-projection — LP-1a scoreboard (research only)

Offline research into whether a learned projection beats the app's hand-tuned one. **Not served, not run by `npm test`, `npm run smoke`
or any workflow; nothing in `bin/`, `lib/` or `scripts/` imports this folder.** Task: `.claude/tasks/learned-projection-1a-harness.md`.

```
node bin/learned.mjs export                                            # Node: the research panel -> .cache/panel/ (git-ignored)
python3 research/learned-projection/fetch_sleeper_projections.py       # Benchmark 4 fetch -> .cache/sleeper-proj/ (the one sanctioned network call besides smoke)
python3 -m unittest discover -s research/learned-projection/tests -t research/learned-projection
python3 research/learned-projection/run_benchmarks.py [--write]        # backtests/<date>-learned-s1a-panel.json + grading/<date>-learned-s1a-verdict.md
```

Python 3.9 with the pins in `requirements.txt`. `lp/score.py` is the only copy of an app/Node definition (the scoring dot-product, task §6);
`lp/asof.py` is the only way baselines read the panel. The `lines` and `oracle-*` arms are enforced there and tested but not run in LP-1a.
`.cache/` is git-ignored and must never be committed. 

## LP-2a — season-layer learned models (H partial pooling, G gradient-boosted trees)

Task: `.claude/tasks/learned-projection-2a-season-models.md`. Python only; needs the LP-1a cache plus `nflverse/gamelogs/` (read-only).

```
python3 research/learned-projection/run_season_models.py --smoke      # 2018 only, nothing registered, nothing written
python3 research/learned-projection/run_season_models.py --register   # stamp candidates/H.json and G.json (season layer); then commit the two files
python3 research/learned-projection/run_season_models.py --dev --write   # development folds 2019-2024 only; the 2025 fold is held (R1)
```

`candidates/<name>.json` holds the machine-readable spec and, once stamped, the code / harness / data hashes (`lp/registry.py`); a test-fold fit
refuses to start unless the file is tracked, identical to `HEAD` and every hash recomputes. `append_layer` adds LP-2b's weekly layer without
touching the season section. `.cache/models/` (git-ignored) holds `season-preds.jsonl` and `run-log.jsonl`. Outputs (unregistered, aggregates only):
`backtests/<date>-learned-s2a-dev-panel.json`, `grading/<date>-learned-s2a-dev-verdict.md`. `lp/spec.py` only builds the spec once; it is not hashed.

## LP-2b-1a — weekly inputs (trim, season prior, rows, targets, features, era blend)

Task: `.claude/tasks/learned-projection-2b1a-weekly-inputs.md`. Python only; the inputs every LP-2b weekly candidate is later registered on. **No model is fitted,
nothing is registered, no forecast is compared with an outcome.**

```
python3 research/learned-projection/run_weekly_inputs.py --check [--write] [--date YYYY-MM-DD]
```

`--check` first trims the held 2025 season out of every table (`lp/weekly_data.py` `trim` / `assert_trimmed`; `LAST_SEASON = 2024` is the single source),
re-derives both candidates' season-layer prediction for 2018–2024 through `season_models.fold` plus a copy of `refit`'s body (`lp/season_prior.py`; a hard check
proves it composes to `fold`'s own rows and is checked against `.cache/models/season-preds.jsonl`: H exactly, G within the stated limit), then builds the weekly rows, outcome targets, as-of features (form, usage,
availability, teammate absence, opponent, team, game, gamelogs, bio) and the in-season era blend (`lp/era_w.py`, `lp/spec_w.py`). It writes
`.cache/models/season-prior.jsonl` and `weekly-inputs.pkl` (git-ignored) and, with `--write`, `backtests/<date>-learned-s2b1a-inputs.json` (facts only, ≤ 1 MB).
A player outside the season universe gets a fallback prior from earlier seasons only. Weekly targets are outcomes by design: `targets_at` is never called by an
input builder.

**The 2025 hold.** `registry.require(·, 2025)` holds 2025 only until both layers of both candidates are registered. After LP-2b-1b's registration it no longer holds
2025 by itself: `weekly_data.guard` (every input builder refuses a season above `LAST_SEASON`) and LP-2b-2's start marker do. Nothing in `lp/` or `run_*.py`
passes the confirm flag.

**Stated limit and the one-thread rule.** LP-2a's G (gradient-boosted) development predictions in `season-preds.jsonl` came from an unrecorded thread count and differ from one-thread refits by up to about 2% on RB (2022 `c`, 2024 `kv_bonus_fd_rb`). `run_weekly_inputs.py` therefore runs every G fit with `OMP_NUM_THREADS=1` (set before sklearn is imported) and `PYTHONHASHSEED=0` (a G fit also varies across processes with the hash seed; the CLI re-executes itself once), records both in the artifact and the run-log, keeps H's check against the file exact, and for G requires the same chosen entry per position and fold with every numeric field within 5% relative difference (a stop beyond). The runner also pins `VECLIB_MAXIMUM_THREADS`, `OPENBLAS_NUM_THREADS` and `MKL_NUM_THREADS` to 1 before numpy or sklearn is imported and records all four thread variables and the hash seed. **G is reproducible only approximately, even with every thread pool pinned and `PYTHONHASHSEED=0`. In three pinned real runs on 2026-11-17, G's re-derived prior matched LP-2a's `season-preds.jsonl` exactly in two and differed in one by up to 4.84% relative (2024 RB; 2022 RB 1.10%). This artifact's own gaps are in `vsSeasonPreds` and `composeGap`; H is exact. G's comparison with `season-preds.jsonl` allows 5% relative difference, |d| / (1 + |x|), anything beyond is a stop; its same-run compose check (copy against `fold`) is exact.** Later runners (LP-2b-1b, LP-2b-2) carry the same rule.

## LP-2b-1b — weekly models, registration, development-fold labels

Task: `.claude/tasks/learned-projection-2b1b-weekly-models.md` (Revision 3). Python only; the weekly layer of the two learned candidates, H (partial pooling) and G
(gradient-boosted trees): per row (pid, season, week) the points if he plays (`cond`) and the chance he plays (`p`), `uncond = p x cond`. It reads the two 2b-1a caches by SHA-256
(a mismatch returns 2 before any pickle is read; nothing here writes either cache).

```
python3 research/learned-projection/run_weekly_models.py --init-weekly        # the UNSTAMPED weekly layer (the spec) into candidates/H.json and G.json
python3 research/learned-projection/run_weekly_models.py --smoke              # 2018 only (weeks 1-9 -> 10+), unregistered, prints the label arithmetic
python3 research/learned-projection/run_weekly_models.py --register-weekly    # stamp the weekly layer of both candidates atomically; then commit the two files
python3 research/learned-projection/run_weekly_models.py --dev --write        # folds 2019-2024 only, single use; the 2025 fold is held
```

- **Layout.** `lp/spec_wm.py` (the weekly spec, not hashed), `weekly_h.py` (evidence blend toward the prior with (k, rho) fitted by weighted squared error, then a context ridge whose alpha is chosen
  by leave-one-season-out over a grid that includes `"off"`; `"off"` is also the default with fewer than two training seasons), `weekly_g.py`, `pplays.py` (P(plays) and the horizon decay),
  `weekly_models.py` (composition, cross-fitting, the calibration `c_w`, `fit_w` / `predict_w` / `fold_w`, and the two hooks LP-2b-1c depends on: `Fits` persistence and the `variant` switch),
  `registry_w.py`, `evaluate_w.py` (LP-1a §8 labels through `lp/metrics.py` unchanged), `report_s2b.py` (the verdict).
- **Labels.** RB and WR are labelled; QB and TE are report-only (Anton, 2026-11-16). The overall 3-of-4 weekly gate is printed and is expected to fail by construction. Every label is unconfirmed.
- **Registration.** `registry_w.register_weekly` stamps via `registry.append_layer` (the season sections stay byte-identical). There is NO re-registration path: after the registration commit a change to
  weekly code, harness, data or spec makes `registry.require(..., "weekly", ...)` raise. A second `--dev` is refused (one `weekly-dev` run-log entry).
- **The 2025 hold.** After this registration `registry.require(·, 2025)` no longer holds 2025 by itself: `weekly_data.guard` and LP-2b-2's marker do.
- **Outputs (unregistered, report-only).** `backtests/<date>-learned-s2b1b-dev-panel.json` (<= 5 MB, no commit id), `grading/<date>-learned-s2b1b-dev-verdict.md`; git-ignored
  `.cache/models/weekly-preds.jsonl` and `weekly-fits.pkl` (a pickled `{(cand, T): Fits}`, read back only after a SHA check).
- Every G fit runs on one thread with `PYTHONHASHSEED=0` (the runner pins and re-executes itself); G is reproducible only approximately, H exactly.


## LP-2b-1c-i — why the weekly layer ties B1c (report-only)

Task: `.claude/tasks/learned-projection-2b1c1-weekly-analyses.md` (Rev 1.1). Python only; **report-only**: nothing is registered, labelled or gated, nothing feeds LP-2b-2, 2025 stays out of every frame,
no G model and no season-layer model is fitted, and no cache, candidate file or run-log entry is written. It reads the 2b-1a / 2b-1b caches and artifacts by SHA-256 only (a mismatch returns 2 before any
JSON, pickle or registry read).

```
python3 research/learned-projection/run_weekly_analysis.py [--write] [--date YYYY-MM-DD] [--resamples 2000]   # without --write: prints the §0a rule outcomes and the report, writes nothing
```

- **Layout.** `lp/analysis_w.py` (pure: grid edges, error surfaces and the season-edge rule R-S, override speeds, the `paired` copy of `evaluate_w.labels` without `M.label`, week bands, the exploratory H arms,
  the rule outcomes), `lp/report_s2b1c.py` (the report), `run_weekly_analysis.py` (imports `run_weekly_models` first, for the thread pins and the hash-seed re-exec); all new and unhashed.
- **What it answers.** Grid-edge tables for both layers and both candidates; the error surface at the weekly H edges and the season λ surface (the season α / k-multiple / δ surfaces are not recorded —
  reported as a gap); H's override speed against the app's `K_ROS_*` constants and B1's analytic weight; H and G against STD and B1c by week band (origin n = w − 1), per fold, with drift and H − G; three
  exploratory H arms — the k sweep (predict-only, deep copy of the cached fits), a widened k grid refitted through the registered `fold_w` under the cached calibration (`fixedCalib`), and no context.
- **Outputs (unregistered, report-only).** `backtests/<date>-learned-s2b1c1-analysis.json` (<= 5 MB, no commit id) and `grading/<date>-learned-s2b1c1-report.md`. Every arm and band carries
  `exploratory: true` and its spec hash; there is no label anywhere. Runtime checks (a) `scale_k(1.0)`, (b) the no-change `fixedCalib` refit and (c) `paired` against the 2b-1b artifact must reproduce the cached
  results to 1e-9 or the run returns 2.

**Stated limits carried into LP-2b-2** (Anton, 2026-11-19). LP-2b-2 proceeds with the registered H and G.
- **RB season λ edge.** At RB, H's season-layer λ sits at its grid top in 6 of 6 development folds, and its inner-season MAE was still falling there (mean 1.19% over the last step). This is a training-error drop, not a test result.
- **Season α / k-multiple / δ edges.** Their training errors are not recorded, and many RB and WR choices sit at a grid edge (H α: 88% RB, 90% WR), so whether those edges cost accuracy is unknown.

Wider season grids belong to the off-season model work and are tested on the 2026 season.


## LP-2b-2a — the confirmation path, rehearsed on 2024

Task: `.claude/tasks/learned-projection-2b2a-confirm-path.md` (Rev 2.2, Fix passes 1–2). Python only. Builds and proves the code that LP-2b-2b will run once on 2025; **no 2025 row is read, no marker and no verdict is written.** The held season is a setting (`lp/confirm.boundary`), never a CLI option.

```
python3 research/learned-projection/run_confirm.py --rehearse [--write] [--date YYYY-MM-DD] [--resamples N] [--again "<reason>"]
```

- **Path.** `lp/confirm.run_held` derives the season prior, builds the held season's weekly inputs (`held_inputs`, a pinned copy of the 2b-1a step), fits H and G weekly on seasons before it and scores the one fold. `boundary(held)` is the only writer of `weekly_data.LAST_SEASON`; both locks (`require`, `guard`) and the trim are checked before any row is read.
- **Rehearsal (held = 2024).** `--rehearse` re-runs 2024 through that path and compares with the locked development outputs: R1–R3 (season composed values, prior, weekly inputs) H exact, G within 5% with the same chosen settings; R4 weekly predictions H exact, G report-only; R4c re-fits G on the cached season inputs and must match `weekly-preds.jsonl` exactly; R5 fit facts, R6 season and R7 weekly one-fold numbers (H exact, G report-only). A second `--rehearse` needs `--again "<reason>"` after Anton's ruling.
- **Result (2026-11-20).** The first rehearsal stopped on R4 G RB (16.6% relative; G's season prior at RB was already 4.84% off). Anton ruled 2026-11-20 (Fix pass 1: R4 G split into the report-only end-to-end gap and the exact R4c). The re-run (`--again "Anton ruling 2026-11-20"`) passed every check: H at most 8.3e-15, G exact everywhere that run, 1252 s, one thread with `PYTHONHASHSEED=0`. Artifact: `backtests/2026-11-20-learned-s2b2a-rehearsal.json` (unregistered, no commit id; wiring check — no label, no gate).
- **Stated limits.** G is reproducible only approximately, H exactly. **G's weekly forecasts inherit its season-forecast variation (up to 16.6% at RB in the first rehearsal); a same-input re-fit is exact** (Anton, 2026-11-20). The two season-grid limits above carry unchanged.
- **Tests.** `tests/test_confirm.py` with `tests/e2e_c.py` (synthetic stand-in: season 2021 is the held season past the last training season, L0 = 2020).

## LP-2b-2b — the one-shot 2025 confirmation

Task: `.claude/tasks/learned-projection-2b2b-confirm-2025.md` (Rev 1.2). Python only (`lp/confirm25.py`, `lp/report_s2b2b.py`, new functions in `run_confirm.py`); `lp/confirm.py` and the rehearsal path are unchanged. **This slice built and tested the machinery on synthetic data and 2024; no 2025 row reached a table, fit or score (the 2024 check, like the rehearsal, loads the panel file and trims it to 2024), and no marker was written to this repository.** The real run is a separate step on Anton's explicit go-ahead, after sign-off and the push of the code.

```
python3 research/learned-projection/run_confirm.py --ridge-check [--write] [--date YYYY-MM-DD]
python3 research/learned-projection/run_confirm.py --confirm --write
```

- **`--ridge-check`** (before any marker): runs the held path's two season calls on the development totals at 2024 and requires RIDGE's `d` (against H and G) to equal the s2a development run's `dByFold["2024"]` and RIDGE's own MAE to equal LP-1a's `maeByFold["2024"]`, exactly, at all four positions. A miss returns 2, prints every value and is a stop for Anton. It writes a run-log entry `confirm-ridge-check` and, with `--write`, `backtests/<date>-learned-s2b2b-ridge-check.json`.
- **Result of the real check (2026-11-27).** Passed: at all four positions, both candidates, `d` and RIDGE's MAE equal the development values exactly (81,226 / 81,226 played rows exact on the trimmed tables, about 40 s). Artifact: `backtests/2026-11-27-learned-s2b2b-ridge-check.json`.
- **`--confirm`** (once, ever): needs `--write`, takes no `--again`, runs 2,000 resamples. Order: prereg hash; thread and hash-seed pins; git sync and the one-shot refusals; anchors by SHA-256; locks (the held season is registered, still held by `weekly_data.guard`); hashed paths clean; **start marker** written, committed alone, pushed and verified on origin; only then run-log entry, load and trim, `confirm.run_held`, products, rescore, RIDGE identity, G spread, readiness, artifact and verdict.
- **Marker rule** (Anton, 2026-11-19). `confirm-2025-marker.json` (in this folder) records the code head, the SHA-256 of every research `*.py` outside `tests/`, the candidates, the requirements and the LP-1a task file, the caches, data hashes, registration, threads and versions. Its push is the only push the runner makes (never `--force`; at most three attempts, rebasing over capture commits only: a rebased-in change to a hashed path or to this folder stops it). No 2025 row is read before the push is verified. The runner refuses (return 2, naming the check) if a marker or its trace exists: a `confirm-2025` run-log entry, the file in the working tree, the products files, or the path in the remote or local history (every ref and reflog entry). **No code change after the marker; a defect after it is a stop for Anton, never a rerun.**
- **Return codes.** 0 complete. 2 refused before the marker (nothing written, nothing of the held season read). 3 complete with a discrepancy (rescore, RIDGE identity, hash re-check or an artifact over 1 MB): everything written, a stop for Anton. 4 marker committed but not pushed or not verified (nothing of the held season read), a stop for Anton. 5 failure after the push: `backtests/<date>-learned-s2b2b-confirm-stop.json` and a `confirm-2025-stop` run-log entry, a stop for Anton. After 3, 4 or 5 nothing is rerun.
- **Outputs.** `backtests/<date>-learned-s2b2b-confirm.json`, `grading/<date>-learned-s2b2b-confirm-verdict.md` (unregistered); per-row products `confirm-2025-{season,weekly}.jsonl` in the git-ignored `.cache/models/`, from which every printed score is recomputed (`confirm25.rescore`).
- **Readiness** (Anton, 2026-11-19): a candidate and position is ready to shadow only if it beats both benchmarks on 2019–2024 (season B2 and B1c; weekly STD and B1c, RB and WR only) and `d < 0` against both on 2025. No new threshold. The LP-1a §8 gates are printed and are not the decision. RIDGE is report-only and never enters readiness.
- **Limits.** G is reproducible only approximately, H exactly. The G season spread bound is `0.05 / 0.95 · mean(1 + |g|)` over the rows `d` was computed on, report-only; weekly G carries the 16.6% season-forecast variation (Anton, 2026-11-20). 2025 week-1 depth charts were stamped after week 1's games, which favours the weekly B1c benchmark (LP-1a F3). B1c is outcome-conditioned; positions are a static 2026 capture; one fold of one season is a single draw.
- **Tests.** `tests/test_confirm25.py` with `tests/e2e_c25.py` (`e2e_c`'s stand-ins built on a larger synthetic panel, so that RIDGE has values at all four positions — task §14 ruling; season 2021 held; a temporary git repository with a bare remote; the real store is only read, to prove it did not change).
