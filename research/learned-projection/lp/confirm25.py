"""LP-2b-2b (§6-§8): what the one-shot 2025 run needs beyond the registered code: the git guard rails and the start marker, the one-shot refusals, the
report-only RIDGE comparison, readiness (Anton, 2026-11-19), G's season spread, the products files and the rescore of them.

`run_confirm.py` and this module run no git command outside `Git`. This module never imports `run_confirm` (under the CLI that module is `__main__`, §4):
`_threads()` comes in as an argument."""
import json
import os
import subprocess
import time

import numpy as np
import pandas as pd

import lp.confirm as confirm
import lp.evaluate as evaluate
import lp.evaluate_w as evaluate_w
import lp.metrics as metrics
import lp.registry as registry
import lp.report as report
import run_weekly_models as rwm

RESEARCH = "research/learned-projection/"
MARKER_REL = RESEARCH + "confirm-2025-marker.json"
LP1A_FILE = ".claude/tasks/learned-projection-1a-harness.md"
COMMIT_MSG = "LP-2b-2b: 2025 start marker (pushed before the first 2025 fit; Anton 2026-11-19)"
RULE = "Anton 2026-11-19: pushed before the first 2025 fit; no code change after it; a defect is a stop, never a rerun"
RUN_MODE = "confirm-2025"
POSITIONS = evaluate_w.POSITIONS
CANDS = evaluate.CANDS
SEASON_BENCH = ("B2", "B1c")
WEEKLY_BENCH = confirm.BENCH_W
SEASON_COLS = ("pid", "T", "position", "headline", "stratum", "b1_covered", "actual", "b1", "b1c", "b2", "ridge", "h", "g")
WEEKLY_COLS = ("pid", "S", "w", "position", "T", "relevant", "played", "pts", "std", "b1cw", "h", "g", "h_p", "g_p")
SPREAD_DERIVATION = ("G season spread bound (report-only): the 5% limit is relative to the other run's value (|Δg_i| ≤ 0.05 · (1 + |g_ref,i|), the checker's "
                     "convention; rehearsal maximum 4.84%), which in this run's terms is |Δg_i| ≤ 0.05 / 0.95 · (1 + |g_i|); then |Δd| ≤ mean |Δg_i| ≤ "
                     "bound = 0.05 / 0.95 · mean(1 + |g_i|) over the rows d was computed on, because ||a| − |b|| ≤ |a − b|. A G difference is called "
                     "sign stable when |d| > bound.")


class GitError(RuntimeError):
    pass


class MarkerError(RuntimeError):
    """The marker is not committed, not pushed or not verified (return code 4)."""


# ── §7.1 git ────────────────────────────────────────────────────────────────────────────────────────────────
class Git:
    """The only git access of the confirmation path. A non-zero exit raises `GitError` (except the yes/no queries, where 1 means no)."""

    def __init__(self, repo_dir, remote="origin", branch="main"):
        self.repo_dir, self.remote, self.branch = repo_dir, remote, branch
        self.tracking = "%s/%s" % (remote, branch)

    def _run(self, *args):
        return subprocess.run(["git", "-C", self.repo_dir] + list(args), capture_output=True)

    def _fail(self, args, r):
        return GitError("git %s exited %d: %s" % (" ".join(args), r.returncode, r.stderr.decode("utf-8", "replace").strip()))

    def _out(self, *args):
        r = self._run(*args)
        if r.returncode != 0:
            raise self._fail(args, r)
        return r.stdout

    def _text(self, *args):
        return self._out(*args).decode("utf-8", "replace")

    def _yes(self, *args):
        r = self._run(*args)
        if r.returncode not in (0, 1):
            raise self._fail(args, r)
        return r.returncode == 0

    def fetch(self):
        self._out("fetch", self.remote)

    def head(self):
        return self.rev("HEAD")

    def rev(self, ref):
        return self._text("rev-parse", ref).strip()

    def ls_files(self, prefix):
        return [p for p in self._text("ls-files", "-z", "--", prefix).split("\0") if p]

    def is_tracked(self, path):
        return self._yes("ls-files", "--error-unmatch", "--", path)

    def tracked_clean_all(self):
        return self._text("status", "--porcelain", "--untracked-files=no").strip() == ""

    def diff_clean(self, path):
        return self._yes("diff", "--quiet", "HEAD", "--", path)

    def range_paths(self, a, b):
        # --no-renames: a rename must list the OLD path too, or a guarded file moved out of its folder would pass the range check
        return [p for p in self._text("diff", "--name-only", "--no-renames", "-z", a, b).split("\0") if p]

    def history(self, path):
        return self._text("log", "--all", "--reflog", "--format=%H", "--", path).split()

    def remote_history(self, path):
        return self._text("log", self.tracking, "--format=%H", "--", path).split()

    def commit_one(self, path, msg):
        self._out("add", "--", path)
        self._out("commit", "-m", msg, "--", path)
        got = self.range_paths("HEAD~1", "HEAD")
        if got != [path]:
            raise GitError("the marker commit holds %s, not only %s" % (got, path))

    def push(self):
        self._out("push", self.remote, "HEAD:%s" % self.branch)               # never --force

    def pull_rebase(self):
        try:
            self._out("pull", "--rebase", self.remote, self.branch)
        except GitError as e:
            if any(os.path.exists(os.path.join(self.repo_dir, ".git", d)) for d in ("rebase-merge", "rebase-apply")):
                try:
                    self._out("rebase", "--abort")
                except GitError:
                    pass                                                       # the original error is the one to report; `status()` shows the state
            raise e

    def status(self):
        return self._text("status", "--short")

    def ff(self):
        self._out("merge", "--ff-only", self.tracking)

    def is_ancestor(self, a, b):
        return self._yes("merge-base", "--is-ancestor", a, b)

    def show(self, ref, path):
        return self._out("show", "%s:%s" % (ref, path))


# ── hashed paths, refusals, sync ────────────────────────────────────────────────────────────────────────────
def hashed_paths(repo_dir):
    """The repo-relative paths the marker hashes: every tracked research `*.py` outside `tests/`, the tracked candidate files, the requirements and the LP-1a
    task file (the pre-registered bar)."""
    tracked = Git(repo_dir).ls_files(RESEARCH.rstrip("/"))
    out = {p for p in tracked if p.endswith(".py") and not p.startswith(RESEARCH + "tests/")}
    out |= {p for p in tracked if p.startswith(RESEARCH + "candidates/") and p.endswith(".json")}
    out |= {RESEARCH + "requirements.txt", LP1A_FILE}
    return sorted(out)


def guarded(paths, hashed, marker_rel):
    """The paths of a commit range that may not arrive between the check and the marker: a hashed path, anything in the research folder, the marker."""
    hashed = set(hashed)
    return [p for p in paths if p in hashed or p.startswith(RESEARCH) or p == marker_rel]


def product_paths(products_dir):
    return {k: os.path.join(products_dir, "confirm-2025-%s.jsonl" % k) for k in ("season", "weekly")}


def refusals(deps, g):
    """§7.2: the one-shot checks, in order. Returns the name of the first one that hits, or None."""
    if any(str(e.get("mode", "")).startswith(RUN_MODE) for e in registry.runlog_entries(deps.env_w)):
        return "run-log"
    if os.path.exists(os.path.join(deps.repo_dir, deps.marker_rel)):
        return "working tree"
    if any(os.path.exists(p) for p in product_paths(deps.products_dir).values()):
        return "products"
    if g.remote_history(deps.marker_rel):                       # before local history, whose --all also sees the fetched ref
        return "remote history"
    if g.history(deps.marker_rel):
        return "local history"
    return None


def sync_and_refuse(deps, g):
    """§6 step 5: fetch, the one-shot refusals, a clean tracked tree, nothing unpushed, then a fast-forward that may bring in no guarded path. Returns the stop
    message, or None. A git failure raises `GitError`."""
    g.fetch()
    hit = refusals(deps, g)
    if hit:
        return "one-shot refusal: %s — a 2025 marker or its trace exists; the confirmation runs once (a stop for Anton)" % hit
    if not g.tracked_clean_all():
        return "step 5: the tracked tree is not clean"
    if not g.is_ancestor("HEAD", g.tracking):
        return "step 5: HEAD is not on %s — there are unpushed commits (the code is pushed first)" % g.tracking
    if g.rev("HEAD") != g.rev(g.tracking):
        bad = guarded(g.range_paths("HEAD", g.tracking), deps.hashed_paths(deps.repo_dir), deps.marker_rel)
        if bad:
            return "step 5: %s holds changes to guarded paths: %s" % (g.tracking, ", ".join(bad[:5]))
        g.ff()
    return None


def check_paths(g, paths):
    """§6 step 9: the first path that is not tracked and identical to HEAD, or None."""
    for p in paths:
        if not g.is_tracked(p) or not g.diff_clean(p):
            return p
    return None


# ── §7.3 the marker ─────────────────────────────────────────────────────────────────────────────────────────
def marker_body(held, code_head, prereg, confirm_sha, hashes, caches, data, registration, threads, versions):
    body = {"slice": "LP-2b-2b", "held": held, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "codeHead": code_head, "preregHash": prereg,
            "confirmSha256": confirm_sha, "hashes": hashes, "caches": caches, "data": data, "registration": registration, "threads": threads, "versions": versions, "rule": RULE}
    return json.dumps(body, sort_keys=True, indent=1) + "\n"


def commit_marker(g, repo_dir, marker_rel, body):
    """Write the marker (never over an existing file) and commit it alone. Returns the commit."""
    with open(os.path.join(repo_dir, marker_rel), "x", encoding="utf-8") as f:
        f.write(body)
    try:
        g.commit_one(marker_rel, COMMIT_MSG)
        return g.head()
    except GitError as e:
        raise MarkerError("marker not committed: %s" % e)


def push_marker(g, deps, hashed, held):
    """Push the marker commit, rebasing over capture commits that arrived meanwhile (never over a guarded path; the locks re-run on the rebased tree).
    Returns the final marker commit. This is the only push of the runner."""
    for attempt in range(1, deps.push_attempts + 1):
        try:
            g.push()
            return g.head()
        except GitError as e:
            if attempt == deps.push_attempts:
                raise MarkerError("marker committed but not pushed after %d attempts: %s" % (attempt, e))
        old = g.rev(g.tracking)
        try:
            g.pull_rebase()
        except GitError as e:
            raise MarkerError("marker committed but not pushed; the rebase failed: %s\n%s" % (e, g.status()))
        bad = guarded(g.range_paths(old, g.rev(g.tracking)), hashed, deps.marker_rel)
        if bad:
            raise MarkerError("marker committed but not pushed; the rebased-in commits change guarded paths: %s" % ", ".join(bad[:5]))
        for n in registry.NAMES:
            registry.require(n, held, "season", deps.env)
            registry.require(n, held, "weekly", deps.env_w)
    raise MarkerError("marker committed but not pushed: no push attempt is allowed (push_attempts %s)" % deps.push_attempts)


def verify(g, marker_rel, commit):
    """The marker commit is on the remote branch and the remote holds the local file's bytes."""
    g.fetch()
    with open(os.path.join(g.repo_dir, marker_rel), "rb") as f:
        local = f.read()
    return g.is_ancestor(commit, g.tracking) and g.show(g.tracking, marker_rel) == local


# ── "exact" (§3.2) ──────────────────────────────────────────────────────────────────────────────────────────
def exact(a, b):
    """|a - b| <= 1e-9 (1 + |b|), NaN equal NaN, None equal None; dicts and lists element by element, strings by equality."""
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(exact(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return isinstance(b, (list, tuple)) and len(a) == len(b) and all(exact(x, y) for x, y in zip(a, b))
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, str) or isinstance(b, str):
        return a == b
    a, b = float(a), float(b)
    if np.isnan(a) or np.isnan(b):
        return bool(np.isnan(a) and np.isnan(b))
    return bool(abs(a - b) <= confirm.TOL * (1.0 + abs(b)))


# ── §8.1 products and rescore ───────────────────────────────────────────────────────────────────────────────
def write_products(sf, wk, products_dir):
    """The two per-row files every printed number can be re-scored from; sorted keys, non-finite -> null. Returns {name: SHA-256}."""
    os.makedirs(products_dir, exist_ok=True)
    paths = product_paths(products_dir)
    out = {}
    for name, df, cols in (("season", sf, SEASON_COLS), ("weekly", wk, WEEKLY_COLS)):
        with open(paths[name], "w", encoding="utf-8") as f:
            for rec in df[list(cols)].to_dict("records"):
                f.write(json.dumps(rwm._clean(rec), sort_keys=True) + "\n")
        out[name] = registry.sha_file(paths[name])
    return out


def _frame(path, floats, flags=()):
    with open(path, encoding="utf-8") as f:
        df = pd.DataFrame([json.loads(line) for line in f if line.strip()])
    for c in floats:
        df[c] = df[c].astype(float)
    for c in flags:
        if df[c].isna().any():                                       # null was NaN: keep its truth value under astype(bool)
            df[c] = df[c].where(df[c].notna(), np.nan)
    return df


def rescore(paths, held, B):
    """Both evaluations again, from the written files only. Returns (season, weekly)."""
    sf = _frame(paths["season"], ("actual", "b1", "b1c", "b2", "ridge", "h", "g"))
    wk = _frame(paths["weekly"], ("pts", "std", "b1cw", "h", "g", "h_p", "g_p"), ("relevant", "played"))
    return evaluate.evaluate(sf, (held,), B), evaluate_w.labels(wk, (held,), B)


_RESCORED = ("n", "d", "candMae", "benchMae", "label")            # `d` carries its value and CI


def _same_cell(a, b):
    if a is None or b is None:
        return a is None and b is None
    return all(exact(a.get(k), b.get(k)) for k in _RESCORED)


def compare_rescore(season, weekly, again_season, again_weekly):
    """Every number of §10's tables, run against rescore. Returns the `discrepancies` entries."""
    out = []
    for P in POSITIONS:
        for c in CANDS:
            for b in SEASON_BENCH + ("RIDGE",):
                pick = (lambda s: s[P][c]["reportOnly"]["headline"].get("RIDGE")) if b == "RIDGE" else (lambda s: s[P][c]["labels"].get(b))
                if not _same_cell(pick(season), pick(again_season)):
                    out.append("rescore %s %s %s" % (P, c, b))
    for c in CANDS:
        for P in POSITIONS:
            for b in WEEKLY_BENCH:
                if not _same_cell(weekly[c].get(P, {}).get(b), again_weekly[c].get(P, {}).get(b)):
                    out.append("rescore %s %s %s" % (P, c, b))
    return out


# ── §8.2 RIDGE (report-only; never enters readiness) ────────────────────────────────────────────────────────
def ridge_report(season):
    """{pos: {cand: {n, d, ci, benchMae}}} from the evaluation's report-only headline rows against RIDGE."""
    out = {}
    for P in POSITIONS:
        out[P] = {}
        for c in CANDS:
            e = season[P][c]["reportOnly"]["headline"].get("RIDGE")
            out[P][c] = {"n": 0, "d": None, "ci": None, "benchMae": None} if e is None else {"n": e["n"], "d": e["d"]["value"], "ci": e["d"]["ci"],
                                                                                            "benchMae": e["benchMae"]["value"]}
    return out


def ridge_identity(rr, s1a_season, held):
    """{pos: bool}: RIDGE's own MAE of this run equals LP-1a's published fold value exactly, for both candidates' rows (a miss: the season frame differs)."""
    out = {}
    for P in POSITIONS:
        want = s1a_season[P]["headline"]["RIDGE"]["maeByFold"][str(held)]
        out[P] = all(exact(rr[P][c]["benchMae"], want) for c in CANDS)
    return out


def ridge_check_values(rr, dev_results, s1a_season, held):
    """§9.5, side by side: this path's RIDGE `d` against the s2a dev run's `dByFold[held]` and its `benchMae` against LP-1a's `maeByFold[held]`."""
    out = {}
    for P in POSITIONS:
        out[P] = {}
        for c in CANDS:
            want_d = dev_results[P][c]["reportOnly"]["headline"]["RIDGE"]["dByFold"][str(held)]
            want_m = s1a_season[P]["headline"]["RIDGE"]["maeByFold"][str(held)]
            out[P][c] = {"n": rr[P][c]["n"], "d": {"run": rr[P][c]["d"], "dev": want_d, "pass": exact(rr[P][c]["d"], want_d)},
                         "benchMae": {"run": rr[P][c]["benchMae"], "dev": want_m, "pass": exact(rr[P][c]["benchMae"], want_m)}}
    return out


def ridge_rows(sf_pos, cand):
    """COPY (§11, test T-C-14) of `evaluate.py:97-103`'s selection for the headline set against RIDGE: headline, `ridge` and the candidate non-null."""
    ds = sf_pos[report.season_set_mask(sf_pos, "headline")]
    return ds[ds["ridge"].notna() & ds[cand].notna()]


# ── §8.3 readiness ──────────────────────────────────────────────────────────────────────────────────────────
def _ready(dev, d25, benches, where, flags):
    """One candidate x position x layer. `dev(b)` -> the 2019-2024 label, `d25(b)` -> the held-season difference (None when there is none)."""
    out = {"bench": {}}
    for b in benches:
        lbl, d = dev(b), d25(b)
        missing = d is None
        if missing:
            flags.append("%s %s: no difference on the held season" % (where, b))
        conf = metrics.confirm(lbl, float("nan") if missing else d)
        out["bench"][b] = {"dev": lbl, "d25": d, "confirmed": conf, "dMissing": missing}
    out["ready"] = all(v["confirmed"] == "beats" for v in out["bench"].values())
    return out


def readiness(dev_s, dev_w, season, weekly):
    """Anton, 2026-11-19: a candidate and position is ready to shadow only when it beats both benchmarks on 2019-2024 AND d < 0 against both on 2025
    (`metrics.confirm`). Weekly the same, labelled positions only. The §8 gates are computed beside it and are NOT the decision. No new threshold."""
    flags, ready, gates = [], {}, {}
    for c in CANDS:
        s, w = {}, {}
        for P in POSITIONS:
            s[P] = _ready(lambda b: dev_s[P][c]["labels"][b]["label"], lambda b: season[P][c]["labels"][b]["d"]["value"], SEASON_BENCH, "season %s %s" % (P, c), flags)
            w[P] = _ready(lambda b: dev_w[c].get(P, {}).get(b, {}).get("label"), lambda b: weekly[c].get(P, {}).get(b, {}).get("d", {}).get("value"), WEEKLY_BENCH,
                          "weekly %s %s" % (P, c), flags)
            if P not in evaluate_w.LABELLED:
                w[P]["ready"] = None
        ready[c] = {"season": s, "weekly": w}
        gates[c] = {layer: bool(metrics.gate({P: {b: v["confirmed"] for b, v in ready[c][layer][P]["bench"].items()} for P in POSITIONS})) for layer in ("season", "weekly")}
    return {"readiness": ready, "gates": gates, "flags": flags}


# ── §8.4 G's season spread (report-only) ────────────────────────────────────────────────────────────────────
def g_spread(sf, season, held):
    """For G, each position and benchmark: the bound on how far d can move between two G runs inside the 5% limit, over the rows d was computed on."""
    out = {}
    for P in POSITIONS:
        sp = sf[(sf["T"] == held) & (sf["position"] == P)]
        res = season[P]["g"]
        cells = [(b, evaluate._rows(sp, b), res["labels"][b]["d"]["value"]) for b in SEASON_BENCH]
        rr = res["reportOnly"]["headline"].get("RIDGE")
        cells.append(("RIDGE", ridge_rows(sp, "g"), None if rr is None else rr["d"]["value"]))
        out[P] = {}
        for b, rows, d in cells:
            g = rows["g"].to_numpy(float)
            bound = float(confirm.G_LIMIT / (1.0 - confirm.G_LIMIT) * np.mean(1.0 + np.abs(g))) if len(g) else None
            out[P][b] = {"n": int(len(g)), "d": d, "bound": bound, "signStable": bool(d is not None and bound is not None and abs(d) > bound)}
    return out
