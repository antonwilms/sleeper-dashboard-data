# LP-2b-2b · Learned projection research — the one-shot 2025 confirmation (H and G, both layers)

**Status:** plan, Rev 1.2 (Session 1, data repo, 2026-11-26). **Approved by Anton 2026-11-26 (Rev 1.2).** Slice 2 of 2 of LP-2b-2 (2a §3.2, §16). Two full reviews; Rev 1.2 applies round 2's four flags without a third review (Anton, 2026-11-26) (§15).

Size waiver: Anton 2026-11-27 — over 40,000 bytes only through the post-approval §14 rulings and Fix pass 1; the plan was 39,782 bytes at approval.

**Review depth: full** — it unlocks the held season, writes and pushes the one-shot start marker, and prints the confirmation labels the pre-registered bar (LP-1a §8) has been waiting for.

**Session 2:** **sonnet**, effort **high**, inside `sleeper-dashboard-data/`; read its CLAUDE.md first. Python only. Paths are relative to `research/learned-projection/` unless they start with a repo folder. Session 2 implements, runs the suite (which includes the synthetic dry run, T-C-3) and the real `--ridge-check` once, commits, and **stops before the marker** (§13). The real 2025 run is a separate step on Anton's explicit go-ahead (§13.4).

**Anchors (2026-11-26):**
- data `main` @ `3b52655`; `lp/confirm.py` SHA-256 `467092553b3cbe478a254125a1f34da013b4b221a4aa4e45e012332c1655e733` (last changed `31d8895`, 2a Fix pass 1);
- LP-1a §8 `preregHash` `7ff9087fc4848b0df90383fc5e4397d3d4b085466c228b430211a63ad6e24e5a`; `registry_w.SECTION_SHA` (H `572792a2…087301c`, G `12bd9025…1090500`);
- the five caches and two dev artifacts of `run_confirm.SHAS`, `DEV_S2A_SHA`, `DEV_S2B1B_SHA` (`run_confirm.py:55-61`), unchanged;
- new anchors: `backtests/2026-11-13-learned-s1a-panel.json` `f7d434d1bdb59fe2198506ad0b1e427dcf1166ca978fca58497ff44da3ef7ae6`; `backtests/2026-11-20-learned-s2b2a-rehearsal.json` `ed52f99c5d52812a85deb8d25e2a5476eb9406586f80ad4a7b452c5fcc81b962`.

**Series:** LP-2b-2a → **LP-2b-2b** → LP-3.

---

## 0. What this is, for Anton

The one run that scores H and G on 2025, the unseen season; it can happen once. Before reading any 2025 row it commits a start marker and pushes it to GitHub; the runner refuses to start if a marker exists anywhere (disk, any history, GitHub, run log). The verdict says, per position and candidate, whether 2019–2024 held up on 2025 and which positions are ready to shadow off-season (your rule: beat both benchmarks on 2019–2024 *and* on 2025). RIDGE is printed for reference only. This slice builds and proves the machinery on synthetic data and 2024; it does not touch 2025.

## 1. Scope

**In:** §4–§14. `run_confirm.py` gains `--confirm` and `--ridge-check`, new `Deps` fields and new functions; new `lp/confirm25.py`, `lp/report_s2b2b.py`, `tests/e2e_c25.py`, `tests/test_confirm25.py`.

**Frozen (any need to change one is a §12 stop):** `lp/confirm.py` (byte-identical, SHA pinned); in `run_confirm.py` the pin block (`:13-33`), every existing `Deps` field (`:84-117`), the parser lines `:139`, `:141-146` and the `--rehearse` body (`:147-298`) — the **one** sanctioned edit is the argparse line `:140` (§5.1); every 2a test and fixture (`tests/test_confirm.py`, `tests/e2e_c.py`); everything in 2a §1 **Out** (registered paths, `lp/spec*.py`, 2b-1a/1c files, the other runners, `candidates/`, existing tests and fixtures, existing `backtests/`/`grading/` files, `lp/metrics.py`, LP-1a §8).

**Out:** reading real 2025 rows (the real `--confirm` run is §13.4, not Session 2's work); any fetch; app, Node, index or served files; `manifest.json`; any new library; a re-registration.

## 2. Facts (2026-11-26, from live source)

- **F1 · RIDGE is already on the held path.** `run_held` step 9 (`confirm.py:167-168`) → `build_frame` takes `ridge` from `baselines.season_forecasts` (`baselines.py:119-121`); `evaluate` writes `season[pos][cand]["reportOnly"]["headline"]["RIDGE"]` on headline rows with `ridge` non-null (`evaluate.py:97-107`). With one fold there is no `dByFold` (`evaluate.py:57`); `d.value` and `benchMae.value` are the plain fold means (`bootstrap.py:44`, 2a F6). **No frozen or registered file needs an edit for RIDGE.**
- **F2 · RIDGE's development values.** s2a: `results[pos][cand]["reportOnly"]["headline"]["RIDGE"]["dByFold"]["2024"]` (candidate − RIDGE). s1a: `results["season"][pos]["headline"]["RIDGE"]["maeByFold"]` holds RIDGE's own MAE for 2019–**2025** (`run_benchmarks.py:76`). Checked 2026-11-26: the mean of s1a's 2019–2024 `maeByFold` equals s2a's RIDGE `benchMae.value` exactly at all four positions, both candidates. s1a's published 2025 RIDGE MAE: QB 80.52, RB 56.56, WR 40.78, TE 31.52.
- **F3 · Dev labels.** Season: s2a `results[pos][cand]["labels"][B2|B1c]` (`label`, `d`, `dByFold`); weekly: s2b1b `results[cand][pos][STD|B1c]` (`label`, `d`; `status` labelled/report-only, `evaluate_w.py:63-65`). The held path returns the same shapes for fold (held,). `metrics.confirm(lbl, d_2025)` keeps `beats` only if `d_2025 < 0` (`metrics.py:73-77`); `None < 0` raises — pass NaN.
- **F4 · The holds.** `require(·, 2025)` passes (all four layers stamped, `registry.py:179-186`); the hold is `weekly_data.guard` (`weekly_data.py:31-34`), lifted only inside `confirm.boundary(LAST_SEASON + 1)` (`confirm.py:41-55`).
- **F5 · `--rehearse` is `required=True`** (`run_confirm.py:140`) — a second mode needs that one line changed.
- **F6 · Loaders read 2025 bytes:** `load_cache` parses every panel row; `extra.build_extras(last=2025)` parses `nflverse/gamelogs/2025.json` (`extra.py:11,55`); `require` only hashes files (2b-1a F8). In `--confirm` no loader runs before the verified push (§6).
- **F7 · The push-guard does not see a script's push** (`.claude/hooks/push-guard.sh` hooks Claude's Bash only; `.git/hooks/` has no active hook), so the marker push is guarded in code (§7.3).
- **F8 · The run-log** is git-ignored (2a F1) and holds two `confirm-rehearsal` entries.
- **F9 · Cost.** The 2a rehearsal re-run took 1252 s, 305 s of it the rehearsal-only `fit G cached`; `--confirm` ≈ 16 min plus git.
- **F10 · `CLAUDE.md` is 24,504 bytes** (ceiling 25,000; 496 bytes headroom).

## 3. Rulings

### 3.1 Binding (Anton's LP-2b-2b brief, verbatim)

> - Anton 2026-11-16 — weekly labels RB/WR, QB/TE report-only; season labels per LP-1a §8.
> - Anton 2026-11-17 — G pins (threads = 1 before numpy/sklearn import, PYTHONHASHSEED=0); G reproducible only approximately, H exact.
> - Anton 2026-11-19 — proceed with the registered candidates, no re-registration; stated limits: RB season-λ grid edge under H (training-error drop 1.19%, not a test result); season α / k-multiple / δ edges unrecorded; wider grids go to the off-season work, tested on 2026.
> - Anton 2026-11-19 — marker commit pushed to origin before the first 2025 fit (pre-approved for that single push; 2b's code pushed first); refusal if a marker exists in the working tree, any local or remote history, or the run-log, or any hashed path differs from HEAD; no code change after the marker; a defect after it is a stop for Anton, never a rerun.
> - Anton 2026-11-19 — readiness: a candidate+position is ready to shadow only if it beats both benchmarks (B2, B1c) at that position on 2019–2024 (LP-1a §8 labels) AND on 2025 d < 0 against both (metrics.confirm). Weekly likewise vs STD and B1c, RB/WR only. No new threshold.
> - Anton 2026-11-20 — G weekly forecasts inherit its season-forecast variation (up to 16.6% at RB in the rehearsal); a same-input re-fit is exact. Carry as a stated limit.
> - 2026-11-26 (delegated) — RIDGE is also scored on the 2025 fold, season layer, all four positions, REPORT-ONLY: printed beside H and G as "vs RIDGE" with 2019–2024 alongside; it never enters readiness. Before the marker, the same code path must reproduce RIDGE's 2024 dev row exactly (synthetic + a real 2024 check through the 2a rehearsal machinery, frozen files unchanged). If adding RIDGE to the held path needs an edit to a frozen or registered file, stop and report — do not work around it.

### 3.2 Carried
2a §3.3 (caches by SHA, module-import rule, G rules) and 2a's definitions of **exact** (|a − b| ≤ 1e-9 · (1 + |b|), NaN = NaN, identical NaN patterns) — used for every check in this file. **No tolerance here is placed on a G-derived quantity** (the 2a lesson): the G spread (§8.4) is a derived, report-only bound; RIDGE checks are exact; readiness uses no tolerance.

## 4. Layout (all new)

```
lp/confirm25.py       Git, hashed_paths, marker, refusals, ridge_report, readiness, g_spread, products, rescore   (§6-§8)
lp/report_s2b2b.py    artifact assembly and verdict markdown                                                    (§10)
run_confirm.py        + --confirm, --ridge-check, new Deps fields, _confirm, _ridge_check, _preflight, _load_trim (§5, §6, §9)
tests/e2e_c25.py      fixture on top of tests/e2e_c.py (import only): temp git repo + bare remote, stand-in s1a and rehearsal artifacts
tests/test_confirm25.py
```
Modules import each other as modules (`import lp.confirm25 as confirm25`), never `from … import <fn>` (2b-1b §4). **Neither `lp/confirm25.py` nor `lp/report_s2b2b.py` imports `run_confirm`** (under the CLI it is `__main__`; a second import would report `setBeforeSklearnImport: False` and be circular): `_confirm` passes `_threads()` and `STATED_LIMITS[:-1]` in as arguments.

## 5. Runner changes (`run_confirm.py`)

### 5.1 The one edit to existing lines
`:140` becomes a required mutually exclusive group `--rehearse | --confirm | --ridge-check` (each `store_true`); nothing else in the parser changes. Directly after `:146` (`deps = deps or Deps()`) two new lines dispatch: `if args.confirm: return _confirm(args, deps)` / `if args.ridge_check: return _ridge_check(args, deps)`. Lines `:147-298` stay byte-identical (T-C-1).

### 5.2 New `Deps` fields (appended after `runlog`; every field patchable)
`dev_s1a_path`, `dev_s1a_sha` (anchor); `rehearsal_path`, `rehearsal_sha` (anchor); `confirm_path` (`lp/confirm.py`), `confirm_sha` (anchor); `confirm_held` = `splits.CONFIRM_FOLD` (2025); `confirm_resamples` = 2000; `repo_dir` = `REPO`; `git` = `lambda d: confirm25.Git(d)`; `marker_rel` = `"research/learned-projection/confirm-2025-marker.json"`; `hashed_paths` = `confirm25.hashed_paths`; `products_dir` = `MODELS_DIR`; `verdict_dir` = `REPO/grading`; `push_attempts` = 3; `synthetic` = False; `require_pins` = True.

### 5.3 Copies (§11)
`_preflight(args, deps)` — a copy of the rehearse steps 1–3 (`:151-195`) without the `confirm-rehearsal` refusal (`:196-197`), plus §6's additions (called by both new modes; §6 step 5 runs between its step-1 and step-2 parts). `_load_trim(deps, held)` — a copy of steps 4–5 (`:201-217`), returning `(tables, meta, benchw, cache, specs_s, store)`.

## 6. `--confirm` (`_confirm`), in this order

Return codes: **0** complete; **2** refused before the marker (nothing written; nothing of the held season read); **3** complete with a discrepancy (§8.2/§8.3; everything written; a stop for Anton); **4** marker committed but not pushed or not verified (nothing of the held season read; a stop for Anton); **5** failure after the push (stop record written, §10.3; a stop for Anton, never a rerun).

1. **Arguments.** Return 2 unless `--write` is given, `--again` is absent and `--resamples == deps.confirm_resamples`; before any other call.
2. **Prereg hash** of the LP-1a file (copy of step 1, `:151-155`).
3. **Pins.** With `require_pins`: return 2 unless `_threads()` shows every `THREAD_VARS` entry `"1"`, `PYTHONHASHSEED == "0"`, `setBeforeSklearnImport` true.
4. **Synthetic guard.** `synthetic` True: return 2 unless `repo_dir`, `env_w.runlog`, `out_dir`, `verdict_dir`, `products_dir` and every read path (`inputs/prior/preds/fits/season_preds`, `dev_s2a/s2b1b/s1a`, `rehearsal`) lie outside `REPO`, and no loader is a real one, looked up at call time: `deps.load_cache is not io.load_cache`, likewise `load_teamctx`/`io.load_teamctx` and `load_benchw`/`io.load_benchw`, and `deps.load_extras is not Deps.__dataclass_fields__["load_extras"].default`. `synthetic` False: return 2 unless `repo_dir == REPO` and `confirm_held == splits.CONFIRM_FOLD == registry.CONFIRM_SEASON`. Before any git call.
5. **Git sync and one-shot refusals** (`g = deps.git(deps.repo_dir)`), in this order: `fetch`; `confirm25.refusals` (§7.2) → return 2 naming the first hit; tracked tree clean (`g.tracked_clean_all()`); `g.is_ancestor("HEAD", "origin/main")` (nothing unpushed — 2b's code is pushed); if HEAD is behind, `g.range_paths("HEAD", "origin/main")` must meet none of `hashed_paths` ∪ `research/learned-projection/` ∪ `marker_rel`, and only then `g.ff()`. Any git failure returns 2.
6. **Anchors** (copy of step 2) plus `dev_s1a`, `rehearsal` and `confirm_path` SHAs. Each is a file hash — no row is parsed.
7. **Locks** (copy of step 3): `section_hash`; `require` season and weekly for every dev fold ≤ `LAST_SEASON`; specs' `lastSeason == LAST_SEASON == expected_last`, `trainFrom`. Then `held = weekly_data.LAST_SEASON + 1`; return 2 unless `held == deps.confirm_held`; `registry.require(n, held, layer)` for both names and layers; `weekly_data.guard(held)` must raise `ConfirmationHeld` (else return 2); `confirm._ACTIVE` empty.
8. (in step 5.)
9. **Hashed paths** (`confirm25.check_paths`, defence in depth behind step 5's clean-tree check): every path of `deps.hashed_paths(repo_dir)` tracked (`g.is_tracked`) and identical to HEAD (`g.diff_clean`); return 2 otherwise.
10. **Marker** (§7.3): write → commit → push (with rebase retries) → verify on origin. A failure here returns 4.
11. **Run-log entry** `{mode: "confirm-2025", at, date, held, markerCommit, markerSha256, threads}` — `markerCommit` the final, verified SHA (§7.3).
12. **Load and trim at held:** `_load_trim(deps, held)`; also `assert cache[n]["S"].max() < held`.
13. **`confirm.run_held(tables, store, cache, specs_s, specs_w, held, benchw, env, env_w, deps.confirm_resamples)`.**
14. **After the run** (§8): rebuild `sf`; products and rescore; RIDGE identity; G spread; readiness; hashed paths and the seven cache/artifact SHAs re-checked unchanged; seconds (over 2 h is printed, not a stop — the results exist). A hash-recheck miss is a `discrepancies` entry.
15. **Write** artifact and verdict (§10); an artifact over 1 MB is written anyway with a `discrepancies` entry. Return 0, or 3 if `discrepancies` is non-empty.

Steps 11–15 run inside one `try … except BaseException` that writes the stop record and a `confirm-2025-stop` run-log entry, then returns 5 (re-raises a `KeyboardInterrupt`/`SystemExit` after writing). Steps 1–9 write no file of this slice and no run-log entry (step 5's fast-forward only brings in origin's capture commits).

## 7. Marker and git (`lp/confirm25.py`)

### 7.1 `Git(repo_dir, remote="origin", branch="main")`
Every method is one `subprocess.run(["git", "-C", repo_dir, …])`; a non-zero exit raises `GitError` (except the boolean queries). Methods: `fetch()`, `head()`, `rev(ref)`, `ls_files(prefix)`, `is_tracked(path)` (`ls-files --error-unmatch`), `tracked_clean_all()` (`status --porcelain --untracked-files=no` empty), `diff_clean(path)`, `range_paths(a, b)` (`diff --name-only a b`), `history(path)` (`log --all --reflog --format=%H -- path`), `remote_history(path)` (`log <remote>/<branch> --format=%H -- path`), `commit_one(path, msg)` (`add -- path`; `commit -m msg -- path`; asserts `diff --name-only HEAD~1 HEAD == [path]`), `push()` (`push <remote> HEAD:<branch>` — never `--force`), `pull_rebase()` (on failure runs `rebase --abort` only if `.git/rebase-merge` or `.git/rebase-apply` exists, then re-raises the original `GitError`), `status()` (`status --short`), `ff()` (`merge --ff-only`), `is_ancestor(a, b)`, `show(ref, path)` (bytes). `lp/confirm25.py` and `run_confirm.py` run no other git command (tests may).

### 7.2 `refusals(deps, g)` — checked in this order; the first hit refuses with its name
- **"run-log"**: `registry.runlog_entries(env_w)` holds a mode starting `"confirm-2025"`;
- **"working tree"**: `os.path.exists(<repo_dir>/<marker_rel>)` (tracked, untracked or ignored);
- **"products"**: `<products_dir>/confirm-2025-{season,weekly}.jsonl` exists;
- **"remote history"**: `g.remote_history(marker_rel)` non-empty (after the step-5 `fetch`; checked before local history, whose `--all` also sees the fetched ref);
- **"local history"**: `g.history(marker_rel)` non-empty (every local branch, remote-tracking ref and reflog entry).

### 7.3 Writing and pushing the marker
- **Body** (`marker_body`, sorted keys, `indent=1`): `slice`, `held`, `at` (UTC), `codeHead` (HEAD before the marker commit, an origin commit by step 5), `preregHash`, `confirmSha256`, `hashes` {repo-relative path: SHA-256} of `hashed_paths`, `caches` {the seven anchors, s1a, rehearsal}, `data` = `registry_w.weekly_data_hashes()` (synthetic: `env_w.data_fn()`), `registration` (`rwm._registration`), `threads`, `versions`, `rule` ("Anton 2026-11-19: pushed before the first 2025 fit; no code change after it; a defect is a stop, never a rerun").
- **`hashed_paths(repo_dir)`** = `git ls-files research/learned-projection` filtered to `*.py` outside `tests/`, plus `research/learned-projection/candidates/*.json`, `research/learned-projection/requirements.txt` and `.claude/tasks/learned-projection-1a-harness.md`; it must contain every path of `registry.season_code(n)`, `SEASON_HARNESS`, `registry_w.WEEKLY_CODE(n)`, `WEEKLY_HARNESS` (T-C-1).
- **Commit:** `g.commit_one(marker_rel, "LP-2b-2b: 2025 start marker (pushed before the first 2025 fit; Anton 2026-11-19)")`; `markerCommit = g.head()`. A failed commit returns 4 "marker not committed" (the written file then refuses any later run — "working tree").
- **Push loop** (≤ `push_attempts`): `g.push()`; on `GitError`: `old = g.rev("origin/main")`, `g.pull_rebase()`, `new = g.rev("origin/main")`; refuse (return 4) if `g.range_paths(old, new)` meets `hashed_paths` or `research/learned-projection/`; re-run `registry.require(n, held, layer)` for both names and layers (the data hashes); `markerCommit = g.head()` (the rebase rewrote it); push again. A failed rebase returns 4 with `g.status()` printed. The committed body's `codeHead` stays the pre-rebase origin commit; the artifact also records the marker's actual parent `g.rev(markerCommit + "^")`. This is the only push the runner makes; it carries exactly one commit whose diff is the marker (F7 — the code guards what the hook cannot see).
- **Verify:** `g.fetch()`; `g.is_ancestor(markerCommit, "origin/main")` with the final `markerCommit`; `g.show("origin/main", marker_rel)` equals the local file's bytes. A miss returns 4.

## 8. After the run (`lp/confirm25.py`)

### 8.1 Products and rescore
`sf = evaluate.build_frame(tables, [held], {"h": res.derived["H"], "g": res.derived["G"]})` (the step-9 call, repeated). `write_products(sf, res.wk, products_dir)` writes `confirm-2025-season.jsonl` (`pid, T, position, headline, stratum, b1_covered, actual, b1, b1c, b2, ridge, h, g`) and `confirm-2025-weekly.jsonl` (`pid, S, w, position, T, relevant, played, pts, std, b1cw, h, g, h_p, g_p`), sorted keys, non-finite → null; SHA-256 of both into the artifact. `rescore(paths, held, B)` re-reads them and recomputes `evaluate.evaluate(·, (held,), B)` and `evaluate_w.labels(·, (held,), B)`; every `n`, `d.value`, `d.ci`, `candMae`, `benchMae`, `label` of §10's tables must equal the run's exactly, else a `discrepancies` entry `rescore <pos> <cand> <bench>`. Every printed number is then reproducible from recorded files: the scoring exactly for all three; the forecasts H and RIDGE exactly, G only approximately (§3.1).

### 8.2 RIDGE (report-only; never enters readiness)
`ridge_report(season)` → {pos: {cand: {`n`, `d`, `ci`, `benchMae`}}} from `season[pos][cand]["reportOnly"]["headline"]["RIDGE"]`. **Identity:** at held, `benchMae` (both cands) equals s1a `maeByFold[str(held)]` exactly (F2); a miss is a `discrepancies` entry `RIDGE identity <pos>` (the season frame differs from LP-1a's). Printed beside it: s2a's RIDGE `d` and `dByFold` 2019–2024 per candidate.

### 8.3 Readiness (`readiness(dev_s, dev_w, season, weekly)`)
Per candidate c and position P:
- **season:** for b in (B2, B1c): `dev = dev_s[P][c]["labels"][b]["label"]`, `d25 = season[P][c]["labels"][b]["d"]["value"]` (None → NaN, flagged), `conf = metrics.confirm(dev, d25)`; `ready = all(conf == "beats")`.
- **weekly:** the same with `dev_w[c][P][b]` and `weekly[c][P][b]`, b in (STD, B1c); `ready` only for P in (RB, WR), `None` (report-only) for QB, TE.
- **§8 gates, printed, not the readiness decision:** `metrics.gate` on the confirmed season labels per candidate; the weekly 3-of-4 gate on the confirmed weekly labels, printed "expected to fail by construction".

### 8.4 G's season spread (report-only)
`g_spread(sf, season, held)`: for G, each P and b in (B2, B1c, RIDGE), the rows d was computed on — `evaluate._rows(sf_P, b)` for B2/B1c (imported), and for RIDGE headline ∧ `ridge` non-null (a copy of `evaluate.py:97-103`'s selection, §11) — give `bound = G_LIMIT / (1 − G_LIMIT) · mean(1 + |g_i|)` and `signStable = |d| > bound`. Derivation (printed): the 5% limit is relative to the other run's value (|Δg_i| ≤ 0.05 · (1 + |g_ref,i|), the `Checker` convention; rehearsal maximum 4.84%), which in this run's terms is |Δg_i| ≤ 0.05 / 0.95 · (1 + |g_i|); then |Δd| ≤ mean |Δg_i| ≤ bound, because ||a| − |b|| ≤ |a − b|. Weekly G d carries the 2026-11-20 limit text, no number.

## 9. `--ridge-check` (`_ridge_check`) — the real 2024 RIDGE check, before any marker
1. Prereg hash; anchors (step 6's list); locks for dev folds (step 7 up to `trainFrom`; no `held` 2025 check). `held = weekly_data.LAST_SEASON`; return 2 unless `== expected_last`.
2. `_load_trim(deps, held)` (the rehearsal machinery's load and trim, at 2024).
3. Candidate totals = `season-preds.jsonl` rows `cand` h/g, `T == held`, no `arm` (`rwm._read_prior`) → frames `pid, T, total`.
4. `sf = evaluate.build_frame(tables, [held], {"h": H, "g": G})`; `season = evaluate.evaluate(sf, (held,), B)` — run_held step 9's two calls; `r = confirm25.ridge_report(season)`.
5. **Exact**, every position: `r[P][c]["d"]` equals s2a `…RIDGE["dByFold"][str(held)]` for both candidates (both totals are the dev run's own); `r[P][c]["benchMae"]` equals s1a `maeByFold[str(held)]`. A miss returns 2 and prints every value.
6. Run-log entry `{mode: "confirm-ridge-check", at, date, held}`; with `--write`, `backtests/<date>-learned-s2b2b-ridge-check.json` (values side by side, SHAs, threads). Writes nothing else.

## 10. Artifact, verdict, stop record

### 10.1 `backtests/<date>-learned-s2b2b-confirm.json` (≤ 1 MB, unregistered — Invariant 3 exception)
`slice`, `date`, `preregHash`, `held`, `marker` {commit (final), parent, sha256, at, codeHead}; per position and candidate: season B2/B1c (dev label, dev d + CI, dByFold 2019–2024, d 2025 + CI, n, pct, confirmed label), RIDGE (report-only: dev d, dByFold, d 2025, benchMae 2025, identity pass), G spread; weekly STD/B1c (dev label, dev d, d 2025 + CI, n, confirmed, status); readiness; §8 gates; `discrepancies`; products' SHA-256; seconds; threads; versions; `sha256` of every input; `registration`; `statedLimits` (§10.2); bootstrap {2000, 12345, player}. The cited marker commit is on origin (CLAUDE.md commit-ID rule).

### 10.2 Verdict `grading/<date>-learned-s2b2b-confirm-verdict.md` (`report_s2b2b.verdict(agg)`)
- **Plain language first:** per candidate, which positions are ready to shadow in the off-season batch (season; weekly RB/WR), and one sentence per position on whether 2019–2024 held up on 2025.
- **Season table** per position × candidate × B2/B1c: 2019–2024 d and label beside 2025 d, confirmed / not; G rows carry "± bound (sign stable: yes/no)".
- **vs RIDGE (report-only, never in readiness):** 2019–2024 d beside 2025 d; RIDGE identity result.
- **Weekly table**, RB/WR labelled, QB/TE report-only; G rows carry the 16.6% limit.
- **Readiness** and the two §8 gates (gates printed as not the decision).
- **Stated limits:** `run_confirm.STATED_LIMITS` minus its last (rehearsal-only) item, plus: G season spread bound derivation (§8.4); LP-1a F3 — 2025 week-1 depth charts were stamped after week 1's games, which favours the weekly B1c benchmark on 2025; B1c is outcome-conditioned; positions are a static 2026 capture; RIDGE is report-only; one fold of one season (a single 2025 draw).

### 10.3 Stop record `backtests/<date>-learned-s2b2b-confirm-stop.json`
`stage` (the last step entered), exception type and message, traceback text, marker, seconds so far, threads. No verdict.

## 11. Copied definitions

| Copy | Original | Test |
|---|---|---|
| `run_confirm._preflight` | `run_confirm.py:151-195` (steps 1–3, minus `:196-197`) | T-C-14 |
| `run_confirm._load_trim` | `run_confirm.py:201-217` (steps 4–5) | T-C-14 |
| `confirm25` RIDGE row selection | `evaluate.py:97-103` (headline, `ridge` and cand non-null) | T-C-14 |

Imported, not copied: `evaluate._rows`, `metrics.confirm`, `metrics.gate`, `rwm._clean`, `_read_prior`, `_registration`; `run_confirm._threads()` and `STATED_LIMITS` are used inside `run_confirm` only and passed to the lp modules (§4). No cross-repo copy, no index entry.

## 12. Stops (report to Session 1, never improvise)

- **Scope:** any need to edit a frozen file (§1) or a registered path — including to add RIDGE (§3.1 last bullet); a registered function lacking what §6–§9 need.
- **For Anton:** the real `--ridge-check` misses (§9.5); any anchor off; a 2a test going red.
- **Never in this slice:** running `--confirm` on real data, writing or committing the real marker, any push.
- **Other:** any open design question.

## 13. Done-definition

1. **Commit A** — `lp/confirm25.py`, `lp/report_s2b2b.py`, `run_confirm.py`, `tests/e2e_c25.py`, `tests/test_confirm25.py`, this file. Stage the five new or changed files by name first (`hashed_paths` reads the index). Then the full Python suite (`python3 -m unittest discover -s research/learned-projection/tests -t research/learned-projection`) green, every §14 test shown red with its named step and restored; `tests/test_confirm.py` unchanged and green.
2. **Commit B** — run `python3 research/learned-projection/run_confirm.py --ridge-check --write` **once**; commit its artifact and docs: research README (`--confirm`, `--ridge-check`, the marker rule, return codes, limits); repo README Module notes LP row; `data-catalog.md` Non-served artifacts (ridge-check, confirm, verdict, stop record); `CLAUDE.md` LP row: append `2b-2b = lp/{confirm25,report_s2b2b}.py + run_confirm.py --confirm/--ridge-check, the one-shot 2025 run`, under 25,000 bytes (F10; prune in the same commit if needed). `npm test`, `npm run smoke` green (exit codes captured).
3. Stage by name; no push, no rebase. **Stop.** Hand back: SHAs, files, deviations, `--ridge-check` values, run-log tail, T-C-3 console output; per test: assertion, defect, Fact, red seen.
4. **Later, not Session 2's step (Anton's explicit go-ahead, after sign-off and the normal push of A and B):** `python3 research/learned-projection/run_confirm.py --confirm --write`, once. Then Commit C (artifact, verdict, or the stop record) staged by name; hand back to Session 1, which checks `git diff <markerCommit> HEAD -- <hashed paths>` is empty before the sign-off request. Return code ≠ 0 is a stop for Anton.

## 14. Tests (`tests/test_confirm25.py`; each shown red once, then restored; every Fact asserted in `setUp`/`setUpClass`)

**Fixture `tests/e2e_c25.py`** (imports `tests/e2e_c.py`, never edits it): `L0 = e2e_c.L0` (2020), held = `L0 + 1`.
- **Ruling (Session 1, 2026-11-27, on Session 2's §12 stop — `e2e_c`'s panel leaves RIDGE empty at QB/TE, < 20 training rows, `baselines.py:120`):** `e2e_c25` builds its own stand-ins from `sw.make_weekly_panel(per_pos={"QB": 10, "RB": 7, "WR": 9, "TE": 10})` into its own cache `_C25`, by running `e2e_c.build()` under `mock.patch.dict(e2e_c._C, clear=True)` (restored after), and gets `confirm_deps` by calling `e2e_c.rehearse_deps` under `mock.patch.object(e2e_c, "build", lambda: _C25)`. setUpClass Facts: RIDGE non-null at all four positions for T = L0 and L0 + 1; `e2e_c._C` is the same object with the default panel after `_C25` is built, whatever the test order.
- **Git:** a temp bare repo `remote.git` and a clone `work/` with `origin` = it (local `user.name`/`user.email` set in each clone); one initial commit of `research/learned-projection/lp/dummy.py` and `candidates/H.json` stand-ins; pushed. `hashed_paths` for the fixture returns those two paths. A second clone `other/` simulates a cron.
- **Stand-in s1a:** for T in (L0, L0 + 1), `maeByFold[str(T)]` per position = mean |`ridge` − `actual`| over headline rows with `ridge` non-null of `baselines.season_forecasts(c["full"], T)` (untrimmed tables) — computed directly, not through `evaluate`; written in s1a's shape (F2).
- **Stand-in rehearsal artifact:** any small file with its SHA.
- `confirm_deps(tmp, **over)` = `e2e_c.rehearse_deps(...)` plus §5.2 fields pointed at the temp folders, `synthetic=True`, `require_pins=False`, `confirm_held = L0 + 1`, `confirm_resamples = 60`, `confirm_sha` = the real file's SHA. `run_confirm25(argv, deps, patches)` = `e2e_c.run_rehearse`'s patches (fake `require`, `LAST_SEASON = L0`) plus `patches`.
- **Real-store sentinels** (every test running `--confirm`): `io.load_cache`, `extra.build_extras`, `io.load_benchw` patched to raise, and setUp asserts no `confirm_deps` loader is a `Deps` default (`Deps.__dataclass_fields__[f].default`, bound at class definition, so the patch alone would not reach it); before and after, the real repo's HEAD, the absence of the real `confirm-2025-marker.json` and the real run-log's bytes are recorded and compared.

### T-C-1 · Frozen parts and hashed paths
- **Asserts:** SHA-256 of `lp/confirm.py` equals the anchor; the whitespace-normalised text of `run_confirm.py`'s pin block (`:13-33`), of the `Deps` source from `@dataclass` to `runlog: bool = True`, of the parser lines `:139`, `:141-146` (each old line, under `_norm`, present in order in `inspect.getsource(run_confirm.main)`), and of the rehearse body (from `log = lambda` to its `return 0`) each equal the same text in `git show 461797d:research/learned-projection/run_confirm.py`; `hashed_paths(REPO)` contains every registered path for both names, `lp/confirm.py`, `lp/confirm25.py`, `lp/report_s2b2b.py`, `run_confirm.py`, both candidates and the LP-1a file, and nothing under `tests/`.
- **Fails if** a frozen part drifts or a registered file escapes the marker. **Red:** change one log string in the rehearse body.
- **Fact:** `git show 461797d:…` succeeds and its rehearse body is non-empty.

### T-C-2 · Arguments
- **Asserts:** `main([])`, `main(["--rehearse","--confirm"])` and `main(["--confirm","--held","2025"])` raise `SystemExit(2)`; `--confirm` without `--write`, with `--again x`, or with `--resamples 7` returns 2 with the `git` factory, `load_meta` and `load_cache` never called.
- **Fails if** a one-shot run can start in a form that loses its results or claims a rerun. **Red:** drop the `--write` requirement.
- **Fact:** counters start at 0 and the factory records every call.

### T-C-3 · Synthetic dry run, end to end (held = L0 + 1)
- **Asserts:** `--confirm --write` returns 0; the bare remote's `main` holds exactly one new commit whose diff is the marker; the run-log holds one `confirm-2025` entry with that commit; artifact, verdict and both products exist in the temp folders; `season["folds"] == [L0 + 1]`; readiness covers both candidates × four positions (weekly QB/TE `None`); RIDGE identity passed; rescore passed; `LAST_SEASON == L0` and `guard(L0 + 1)` raises after; the real-store sentinels unchanged.
- **Fails if** the path cannot reach the held season, or runs it without the marker. **Red:** `held = weekly_data.LAST_SEASON` in step 7.
- **Fact:** the fixture panel and benchw hold played rows of S = L0 + 1 at every position; the cache's max S is L0.

### T-C-4 · No held-season row before the verified push
- **Asserts:** with `e2e_c.RecC` wrapping the `Deps` loaders `load_cache`, `load_teamctx`, `load_extras`, `load_benchw` (not `load_meta`/`load_benchw_meta`, which step 6 reads legitimately), `pd.read_pickle`, `baselines.season_forecasts` and T-R-4's nine callables, and recording `Git.push` and the verify step as events in the same call list: every loader call, and every call whose recorded maximum is ≥ L0 + 1, comes after the verify event; ≥ 1 such call exists; every `fit_w` call's `frame_tr` has max S ≤ L0.
- **Fails if** a 2025 row reaches a table, fit or metric before the marker is on origin. **Red:** move step 12 before step 10.
- **Fact:** a `RecC` call on the untrimmed fixture tables records L0 + 1.

### T-C-5 · A second run refuses (local and pushed)
Each case starts from a fresh fixture; each refusal returns 2 with no load, no new commit on the remote, no new run-log entry, and a stop message naming **its own** check (§7.2).
- (a) after a clean run, a second `--confirm` → "run-log";
- (b) **pushed, local erased:** after a clean run, `git reset --hard <codeHead>`, `update-ref refs/remotes/origin/main <codeHead>` (stale), `reflog expire --expire=now --all`, the run-log rewritten without the entry, both products, artifact and verdict deleted → "remote history";
- (c) **local only:** `Git.push` patched to raise → first run returns 4, no load, no `confirm-2025` entry; second run, push restored → "working tree" (the committed marker file);
- (d) after (c), `git reset --hard HEAD~1` → "local history" (reflog);
- (e) run-log entry only → "run-log"; (f) an untracked marker file only → "working tree".
- **Fails if** the one-shot can be repeated. **Red:** (i) skip the fetch before the history checks — (b) goes red; (ii) drop `--reflog` — (d) goes red; each shown separately.
- **Fact:** in (b), before the second run, `git log --all --reflog -- <marker>` in the clone is empty, the marker file and products are absent, and the bare remote's log holds the marker; in (d), the marker commit is reachable only from the reflog and the bare remote lacks it.

### T-C-6 · Pre-marker refusals write nothing
- **Asserts:** each returns 2 with no marker file, no commit on the remote, no run-log entry and `load_cache` never called: a hashed path modified in the work tree; an unpushed local commit; `confirm_sha` wrong; s1a or rehearsal SHA wrong; `require(·, held)` raising `ConfirmationHeld`; `weekly_data.guard` patched to a no-op; `require_pins=True` with `PYTHONHASHSEED` unset.
Each asserts its stop message.
- **Fails if** a check runs after the marker. **Red:** move step 5's clean-tree and unpushed checks after step 10 (the modified-path and unpushed cases then commit or push).
- **Fact:** each perturbation is visible to its check (asserted directly: the diff is non-empty, the SHA differs, the env var is absent).

### T-C-7 · Push retry and the rebased-in range
- **Asserts:** with the first `push` patched to first push an unrelated commit from `other/` (a file outside `research/`), the run rebases, returns 0, the remote holds both commits with the marker last, and the run-log entry and artifact cite the rebased (final) marker SHA; with the advancing commit touching `lp/dummy.py`, it returns 4, the remote lacks the marker, and nothing is loaded.
- **Fails if** the marker lands on top of a code change. **Red:** skip the `range_paths` check.
- **Fact:** the advancing commit is on the remote before the runner's first push (remote log).

### T-C-8 · The dry run cannot touch the real store
- **Asserts:** `synthetic=True` with `repo_dir = REPO` returns 2 before any git call (a recording fake `Git` sees none); `synthetic=True` with `io.load_cache` patched to a recording fake **and** the same fake passed as `load_cache=` (so removing the guard calls the fake, never the real loader), or with `inputs_path` under `REPO`, returns 2 and the fake is never called; `synthetic=False` with `confirm_held != 2025` returns 2; in T-C-3 the sentinels are unchanged and the patched real loaders were never called.
- **Fails if** a test run could write or push the real marker or read real 2025. **Red:** remove step 4's path check (the fake `Git` then records a call).
- **Fact:** `REPO` is a git repository and the fake `Git` raises on any call.

### T-C-9 · RIDGE: the held path equals its dev value (synthetic)
- **Asserts:** `run_held(…, held = L0, …)` on the fixture (2a rehearsal setup) gives `ridge_report` H `d` equal to the stand-in s2a `reportOnly.headline.RIDGE.dByFold[str(L0)]` exactly at every position, and both candidates' `benchMae` equal the stand-in s1a `maeByFold[str(L0)]` exactly; `--ridge-check` on the fixture returns 0 and its H values equal `run_held`'s exactly.
- **Fails if** the held path scores RIDGE on other rows, sets or folds than the dev run. **Red:** read `reportOnly["V"]` instead of `["headline"]`.
- **Fact:** headline and V RIDGE `d` differ at ≥ 1 position in the stand-in s2a panel. **Ruling (Session 1, 2026-11-27, second §12 stop — `synth_weekly.py:111` gives every player `draftYear = start − 1`, so no fixture headline row lies outside V):** the set discrimination moves to a unit part on a hand-built `season` dict whose `reportOnly["headline"]["RIDGE"]` and `["V"]["RIDGE"]` differ at every position (Fact asserted in setUp); `ridge_report` must return the headline values; the red bites there. The fixture parts stay as written minus this Fact; no fixture player is relabelled.

### T-C-10 · Discrepancies return 3, results kept
- **Asserts:** the stand-in s1a `maeByFold[str(L0 + 1)]` at one position moved by m = 1e-6 (SHA updated) → returns 3, artifact and verdict written, `discrepancies` names `RIDGE identity <pos>`, marker pushed; products written with `g` rounded to 4 decimals (patch) → returns 3 naming `rescore`.
- **Fails if** a broken identity passes silently or the run discards results. **Red:** compare the identity with `G_LIMIT` instead of exact.
- **Fact:** the measure |Δ| / (1 + |x|) on the moved cell is > 1e-9 and < 0.05.

### T-C-11 · Failure after the push
- **Asserts:** `run_held` patched to raise `ValueError` → returns 5; the stop record holds `stage == "run_held"` and the message; the run-log holds `confirm-2025` then `confirm-2025-stop`; no verdict; a second run returns 2.
- **Fails if** a post-marker failure escapes as a traceback without a record, or permits a rerun. **Red:** remove the `except` around steps 11–15.
- **Fact:** the marker is on the remote before `run_held` is entered (counter).

### T-C-12 · Readiness and G spread (units)
- **Asserts:** readiness on hand-built inputs: (beats, −0.1) for both → ready; (beats, +0.1) on one → not; (beats, 0.0) → not; (no-difference, −5) → not; d None → not ready and flagged; weekly QB beats both → `None`; the §8 season gate equals `metrics.gate` on the confirmed labels. `g_spread` on a hand-built `sf`: `bound == 0.05 / 0.95 · mean(1 + |g|)` over `evaluate._rows` of each bench, `signStable` follows `|d| > bound`.
- **Fails if** readiness adds a threshold, drops a benchmark, or the bound uses the wrong rows. **Red:** (a) `d <= 0`; (b) the bound over all rows of the position — each shown separately.
- **Fact:** the hand-built B2 rows exclude a stratum-N row whose |g| is the largest.

### T-C-13 · Verdict text
- **Asserts:** on T-C-3's artifact the verdict's first section names, per candidate, the ready positions or "none" in words without a number; each season row prints 2019–2024 beside 2025; every RIDGE line contains "report-only"; weekly QB/TE rows "report-only", RB/WR "labelled"; every G season row carries "±"; every §10.2 limit appears.
- **Fails if** RIDGE reads as a gate or a limit is missing. **Red:** drop "report-only" from the RIDGE lines.
- **Fact:** the artifact has RIDGE rows at all four positions.

### T-C-14 · Copies
- **Asserts:** the whitespace-normalised bodies of `_preflight` and `_load_trim` contain, line by line under `_norm` (the T-R-9 pattern), the lines `:151-195` and `:201-217` of `git show 461797d:research/learned-projection/run_confirm.py` (renames listed in the test; the interleaved §6 steps are allowed between them); the RIDGE row selection yields `n` equal to `season[P][c]["reportOnly"]["headline"]["RIDGE"]["n"]` at every position on T-C-3's run.
- **Fails if** a copy drifts. **Red:** in `_load_trim`, `last=held` → `last=None`.
- **Fact:** `last=None` and `last=held` give different tables on the fixture (`LAST_SEASON = L0`, held = L0 + 1).

## 15. Review disposition

Rev 1 (opus, high): 14 flags, fixed in Rev 1.1. Rev 1.1: 4 flags (1 blocking: refusal order; T-C-8 loader identity; rebase abort/`status`; T-C-1 parser lines), fixed in Rev 1.2 on Anton's ruling. Log: `.claude/reviews/learned-projection-2b2b-confirm-2025.plan-reviewer.md`.

## Fix pass 1

From the full implementation review of `e0b3461..6bfbc82` (2026-11-27; 0 blocking, 3 should-fix, 5 notes; log `.claude/reviews/learned-projection-2b2b-confirm-2025.implementation-reviewer.md`). Every file below is hashed by the marker, so this must land before it. Applier: fix-applier. **Scope:** `lp/report_s2b2b.py`, `run_confirm.py` (only `_confirm`), `tests/test_confirm25.py`, `CLAUDE.md`. Nothing frozen (§1); no real `--confirm`, no `--ridge-check` re-run. Stop and report if an item needs more.

1. **Superseded limits** (flag 1; amends §10.2). `lp/report_s2b2b.py`: `SUPERSEDED = (report_s2b.LIMITS[0], report_s2b.LIMITS[10])` ("2025 is held, so no label is final…"; "The tables (…) come in LP-2b-1c."); `stated_limits(base)` asserts each is in `base` (drift is loud) and drops both. `report_s2b.py` is registered and stays untouched. T-C-13 `test_every_limit`: expected count − 2, `assertNotIn` each superseded text in the verdict and the artifact. **Red:** drop the filter.
2. **Pre-marker errors return 2** (flag 5). In `_confirm`, the `_preflight` call and step 9 sit in one `try … except Exception as e: return _stop("before the marker: %s: %s" % (type(e).__name__, e))`; step 10 onward unchanged. **Test:** a corrupt line appended to the fixture run-log → rc 2, no marker file, no remote commit, `load_cache` never called. **Red:** remove the wrapper (a traceback escapes).
3. **Step-10 failure paths** (flag 6), new cases in T-C-6's class or their own: (i) `confirm25.Git.show` patched to return `b"x"` → rc 4, `load_cache` never called, no `confirm-2025` entry; a second run → 2 "working tree"; (ii) `confirm25.Git.commit_one` patched to raise `GitError` → rc 4, no push (remote unchanged), no load, marker file present; a second run → 2 "working tree". **Red:** delete the `if not confirm25.verify(…)` branch — (i) goes red. **Fact:** the patched `show` bytes differ from the written marker's.
4. **Hash re-check fires** (flag 7): `confirm.run_held` wrapped so that after the real call it rewrites `work/research/learned-projection/lp/dummy.py` → rc 3, `discrepancies == ["hash recheck research/learned-projection/lp/dummy.py"]`, artifact and verdict written. **Red:** delete the first `disc += ["hash recheck …"]` line. **Fact:** the rewritten file's SHA differs from the marker's `hashes` entry.
5. **Interrupt and size** (flag 8): (i) `run_held` raising `KeyboardInterrupt` → `assertRaises(KeyboardInterrupt)`, stop record written, run-log holds `confirm-2025-stop`; **red:** drop the re-raise. (ii) In `_confirm`'s over-1 MB branch append to `agg["discrepancies"]` (not the local `disc`, which only happens to be the same list); `rc.ARTIFACT_LIMIT` patched to 1 → rc 3, artifact written holding "artifact over 1 MB (written anyway)"; **red:** pass `"discrepancies": list(disc)` in `header`.
6. **`CLAUDE.md`** (flag 2): in the LP row append "; `run_confirm.py --confirm` also runs git fetch/push for its start marker"; stay under 25,000 bytes (`test/claudeMdSize.test.mjs`).
7. Each new or changed test shown red with its named step, then restored. `python3 -m unittest tests.test_confirm tests.test_confirm25` (from `research/learned-projection`) and the full Python suite green; `npm test`, `npm run smoke` green (exit codes captured). One commit `LP-2b-2b: fix pass 1 (superseded limits, pre-marker errors, failure-path tests)`, staged by name; do not stage this task file. No push.

**Accepted, no change:** flag 4 (hand-back deviations 3–6: anchor constants and imports, `--no-renames -z`, run-log entries regardless of `Deps.runlog`, verdict warning and Provenance, `RealStore`). Flag 3 (task file over 40,000 bytes after the post-approval rulings and this fix pass) is Anton's: a `Size waiver` line or not.

**Then (not the applier):** implementation-reviewer once at light depth on the fix diff; then the verification record and the sign-off request.

## Verification

Session 1, 2026-11-27. Reviewed the diffs, not the hand-backs alone.

- **Rebase:** onto `origin/main` `e0b3461` (2026-11-27T00:29Z; 3 capture commits: rosterweekly, snapshot, playerids), then onto `9478a73` (2026-11-27T10:29Z; 1 snapshot commit), then at sign-off onto `6592e21` (2026-11-28T17:03Z; 5 capture commits: season-totals, rosterweekly ×2, schedule, snapshot). None touches `research/` or any code path. Ids below are after the third rebase.
- **Commits** (main, unpushed): `47bfbef` Commit A (code, tests, task file Rev 1.2 + the two §14 rulings); `7a8b9f2` Commit B (real `--ridge-check` artifact, docs); `4d34d3b` Fix pass 1; `d745a62` (size waiver, Fix pass 1 text); `ce69baf` `LP-2b-2b: verification` (this record); `LP-2b-2b: sign-off` (cited IDs, sign-off line).
- **Session 2 stops:** two §12 stops, both test-fixture questions, ruled by Session 1 in §14 (larger isolated panel `_C25`; T-C-9's set check on a hand-built dict). No product or scope change.
- **Reviews:** plan — full ×2 (14 flags, then 4), Rev 1.2 approved by Anton. Implementation — full (opus, high) on `e0b3461..6bfbc82`: 0 blocking, 3 should-fix, 5 notes → Fix pass 1 (Anton, "Yes, both"). Light re-review of the fix diff: 0 blocking, 1 should-fix (no red shown for `test_commit_fails`), 2 notes (duplicate limit; size). Session 1 showed that red in a throwaway worktree: `commit_marker` made to swallow the `GitError` → `test_commit_fails` FAIL (the run then stops at verify on origin, not at the commit); worktree removed, real tree unchanged.
- **Frozen parts:** `lp/confirm.py` SHA `467092553b…e733`; `run_confirm.py` vs `461797d` only additions plus line `:140`; `tests/test_confirm.py`, `tests/e2e_c.py` unchanged (full review).
- **One-shot state:** no `confirm-2025-marker.json` in the tree or any history; 0 `confirm-2025` run-log entries; no products files; nothing pushed.
- **Real `--ridge-check`** (2026-11-27, once): all eight values equal s2a `dByFold["2024"]` and s1a `maeByFold["2024"]` exactly (`backtests/2026-11-27-learned-s2b2b-ridge-check.json`).
- **Checks** (Session 1, post-rebase unless stated): full Python suite 314 OK, exit 0, 1729 s (on the pre-rebase Fix pass 1 tree; the rebase changed nothing under `research/`); `npm test` 2150 pass / 0 fail / 1 skipped (re-run after the third rebase: same); `npm run smoke` exit 0; `CLAUDE.md` 24,686 bytes.
- **Deviations accepted:** the two §14 rulings; Session 2's anchor constants and imports, `--no-renames -z`, run-log entries regardless of `Deps.runlog`, the verdict's discrepancy warning and Provenance section, `RealStore` commit/push blocking; red steps run in throwaway clones.
- **Open for Anton before the marker:** "Positions are a static 2026 capture." is printed twice in the verdict's limits (`report_s2b.LIMITS[7]` and `NEW_LIMITS`) — cosmetic; `report_s2b2b.py` is hashed, so a change must come before the marker.
- **Size:** 40,000-byte waiver recorded (Anton 2026-11-27).

Signed off by Anton 2026-11-28 — accepts the duplicate "Positions are a static 2026 capture." limit as is; the real 2025 `--confirm` run awaits a separate go-ahead.

### Addendum — the 2025 run (Session 1, 2026-11-28)

Read-only checks after the one-shot `--confirm`; nothing re-run, no code changed. The sign-off line above covers the pre-run work only (it says the real run awaited a separate go-ahead).

- **Rebase:** onto `origin/main` `66237a8` (2026-11-28T21:48:42Z; 2 capture commits since the marker: playerstats, playerstate). Push-time rebase onto `bdf3842` (1 capture commit: oline).
- **Commit C:** `fd5822a` (id after the push-time rebase): `grading/2026-11-28-learned-s2b2b-confirm-verdict.md`, `backtests/2026-11-28-learned-s2b2b-confirm.json`.
- **Run:** `exit=0`, 2026-11-28T17:09:28Z to 17:28:58Z; marker `99cffdbb49db18f6ba588ccaa24d79f82283dbc3` is on `origin/main`; artifact `discrepancies` and `readinessFlags` empty; log reports the rescore equal and RIDGE identity pass at all four positions; run-log has one line matching `confirm-2025`.
- **§13.4 check:** `git diff --name-only <markerCommit> HEAD -- <the marker's 49 hashed paths>` is empty; all 49 working-tree SHA-256 values equal the marker's; marker file SHA-256 and both products SHA-256 equal the verdict's / log's.
- **Verdict omission (not edited: nothing changes after the marker).** The plain-language RB line says of G only "G's earlier win over the two-year average did not hold up". G also had a 2019–2024 `beats` against B1c which is `confirmed`: d 2025 −0.45 [−11.04, 10.02], n 90, G spread ±5.52, `signStable: false`. The season table, the artifact (`season.RB.g.bench.B1c`, `season.RB.g.gSpread.B1c`) and readiness (RB not ready, B2 not confirmed) are correct. Cite the table, not that line.
- **"Mean of empty slice" warnings** (`lp/metrics.py:29`, `spearman_pooled`; 4 lines before the products, 4 after the rescore). Line 29 is the season layer only (`spearman_weekly` returns elsewhere). With one held fold it warns when that fold's value is NaN: for the point estimate, or for a bootstrap replicate whose resampled group has < 8 rows (`lp/bootstrap.py` `group_spearman`) or zero rank variance.
  - Method: row counts and unique values from `confirm-2025-season.jsonl` (SHA verified), and a binomial estimate P(resampled rows < 8) × 2000. Inferred from group sizes; the evaluation was not re-run, so the emitting calls were not observed.
  - Every position × set × benchmark group has ≥ 17 original rows and more than one distinct value in each benchmark and `actual`, so no point estimate is undefined.
  - Source: **TE, `deep` set (non-headline), B1 and B1c comparisons, 17 rows of 127** — about 6.8 expected NaN replicates of 2000 each. The next largest are TE N/B1, N/B1c, deep and deep/RIDGE (23 rows, 0.06) and QB deep B1/B1c (23 rows, 0.03); every other group is below 0.001. `evaluate.compare` calls line 29 for both H and G there (the count of 4 printed lines is consistent with this but not proof: repeats depend on Python's warning registry).
  - Effect: report-only. Those replicates drop out of `reportOnly.deep.{B1,B1c}.dSpearman.ci` (`nanpercentile`). `reportOnly` outside `headline`/`RIDGE`, and `sets`, are not copied into the artifact or verdict (`report_s2b2b.assemble`), and are not compared by the rescore. Headline rows (the gate, readiness, RIDGE and G spread; 47–175 rows) have expected count < 0.001.
- **Run log preserved:** `../analysis/2026-11-28-lp2b2b-confirm-run.log` (parent folder, outside both repos, unversioned), byte-identical to the scratchpad source, SHA-256 `277c330f5b0ba38bef8b4761eeb7ef6fda572b9995ab34f7daf8f5a19830e188`.
- **Checks:** `npm test` 2150 pass / 0 fail / 1 skipped, exit 0 (on Commit C before the push-time rebase). Python suite and smoke not re-run: no code differs from the verified tree.

Signed off by Anton 2026-11-28 — the 2025 run: Commit C and the verification addendum.
