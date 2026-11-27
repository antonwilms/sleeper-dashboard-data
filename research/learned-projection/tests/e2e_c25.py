"""LP-2b-2b end-to-end helpers on top of `tests/e2e_c.py` (imported, never edited): season L0 + 1 is the held season. Adds a temporary git repository with a bare
remote and a second clone that plays the capture cron, a stand-in LP-1a panel and a stand-in rehearsal artifact. Every written path lies in temporary folders; the
real repository is only read, to prove that it did not change (`RealStore`).

The fixture is `e2e_c`'s own build on a LARGER synthetic panel, kept in `_C25` (task §14, ruling of 2026-11-27): the default panel has fewer than 20 RIDGE
training rows at QB and TE, so RIDGE is empty there. `e2e_c._C` — the default fixture `tests/test_confirm.py` uses — is never touched."""
import functools
import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

import numpy as np

import run_confirm as rc
from lp import baselines, confirm25, extra, io as lp_io, registry
from tests import e2e_c
from tests import synth_weekly as sw

PER_POS = {"QB": 10, "RB": 7, "WR": 9, "TE": 10}
_C25 = {}
L0 = e2e_c.L0
HELD = L0 + 1
DATE = "2026-02-03"
ARGV = ["--confirm", "--write", "--date", DATE, "--resamples", "60"]
DUMMY = "research/learned-projection/lp/dummy.py"
CAND_STUB = "research/learned-projection/candidates/H.json"
STUBS = (DUMMY, CAND_STUB)
POSITIONS = ("QB", "RB", "WR", "TE")
LOADERS = ("load_meta", "load_benchw_meta", "load_cache", "load_teamctx", "load_extras", "load_benchw")
REAL_MARKER = os.path.join(rc.REPO, confirm25.MARKER_REL)
REAL_RUNLOG = registry.Env().runlog
_S1A = {}


# ── git ─────────────────────────────────────────────────────────────────────────────────────────────────────
def git(cwd, *args):
    r = subprocess.run(["git", "-C", cwd] + list(args), capture_output=True, text=True)
    assert r.returncode == 0, (cwd, args, r.stderr)
    return r.stdout


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _identity(clone):
    for k, v in (("user.name", "test"), ("user.email", "test@example.invalid"), ("commit.gpgsign", "false")):
        git(clone, "config", k, v)


def make_git(tmp):
    """`remote.git` (bare), `work/` (the runner's clone, with the two hashed stand-ins in one pushed commit) and `other/` (a second clone)."""
    remote, work, other = (os.path.join(tmp, n) for n in ("remote.git", "work", "other"))
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", remote], check=True, capture_output=True)
    subprocess.run(["git", "clone", "-q", remote, work], check=True, capture_output=True)
    _identity(work)
    git(work, "symbolic-ref", "HEAD", "refs/heads/main")
    write(os.path.join(work, DUMMY), "X = 1\n")
    write(os.path.join(work, CAND_STUB), "{}\n")
    git(work, "add", "--", *STUBS)
    git(work, "commit", "-q", "-m", "initial")
    git(work, "push", "-q", "origin", "HEAD:main")
    subprocess.run(["git", "clone", "-q", remote, other], check=True, capture_output=True)
    _identity(other)


def advance(deps, rel, text):
    """The cron: one commit from `other/` pushed to the remote. Returns the commit."""
    write(os.path.join(deps.other, rel), text)
    git(deps.other, "add", "--", rel)
    git(deps.other, "commit", "-q", "-m", "capture")
    git(deps.other, "push", "-q", "origin", "HEAD:main")
    return git(deps.other, "rev-parse", "HEAD").strip()


def remote_log(deps, path=None):
    """Commits on the bare remote's `main`, newest first (of one path when given)."""
    return git(deps.remote, "log", "--format=%H", "main", *(["--", path] if path else [])).split()


# ── stand-ins and deps ──────────────────────────────────────────────────────────────────────────────────────
def build():
    """`e2e_c.build()` on the `PER_POS` panel, built once per process into `_C25`. `patch.dict` empties `e2e_c._C` for the build and restores it after."""
    if not _C25:
        with mock.patch.dict(e2e_c._C, clear=True), mock.patch.object(sw, "make_weekly_panel", functools.partial(sw.make_weekly_panel, per_pos=PER_POS)):
            _C25.update(e2e_c.build())
    return _C25


def _main_players(c, pos):
    w = c["full"].weeks
    return w[(w["position"] == pos) & w["pid"].str.match(r"^%s\d+$" % pos[0])]["pid"].nunique()


def fixture_facts():
    """The ruling's Facts: building `_C25` leaves `e2e_c._C` the same object with the same entries, the default fixture still holds the default panel (in either
    test order), and `_C25` has RIDGE at all four positions for T = L0 and L0 + 1."""
    cache, before = e2e_c._C, dict(e2e_c._C)
    c = build()
    assert e2e_c._C is cache and sorted(e2e_c._C) == sorted(before) and all(e2e_c._C[k] is v for k, v in before.items()), "e2e_c._C changed"
    default = e2e_c.build()
    assert default is cache and default["panel"] is not c["panel"]
    assert [_main_players(default, P) for P in POSITIONS] == [5, 7, 9, 5], "e2e_c._C does not hold the default panel"
    assert [_main_players(c, P) for P in POSITIONS] == [PER_POS[P] for P in POSITIONS]
    for T in (L0, HELD):
        sf = baselines.season_forecasts(c["full"], T)
        for P in POSITIONS:
            assert ((sf["position"] == P) & sf["headline"] & sf["ridge"].notna()).any(), ("no RIDGE", T, P)


def standin_s1a():
    """LP-1a's panel in its own shape (task F2): per position, RIDGE's MAE of the two folds, computed directly from `baselines.season_forecasts` on the
    untrimmed tables — not through `evaluate`."""
    if not _S1A:
        c = build()
        season = {P: {"headline": {"RIDGE": {"maeByFold": {}}}} for P in POSITIONS}
        for T in (L0, HELD):
            sf = baselines.season_forecasts(c["full"], T)
            for P in POSITIONS:
                r = sf[(sf["position"] == P) & sf["headline"] & sf["ridge"].notna()]
                assert len(r), (T, P)
                season[P]["headline"]["RIDGE"]["maeByFold"][str(T)] = float(np.mean(np.abs(r["ridge"].to_numpy(float) - r["actual"].to_numpy(float))))
        _S1A.update(results={"season": season})
    return json.loads(json.dumps(_S1A))


def confirm_deps(tmp=None, base=None, **over):
    """`e2e_c.rehearse_deps` (over `_C25`) with the §5.2 fields pointed at temporary folders and a fresh git fixture."""
    tmp = tmp or tempfile.mkdtemp()
    make_git(tmp)
    s1a, reh = os.path.join(tmp, "s1a-panel.json"), os.path.join(tmp, "rehearsal.json")
    write(s1a, json.dumps(standin_s1a()))
    write(reh, json.dumps({"slice": "stand-in rehearsal"}))
    kw = dict(dev_s1a_path=s1a, dev_s1a_sha=registry.sha_file(s1a), rehearsal_path=reh, rehearsal_sha=registry.sha_file(reh), confirm_path=rc.CONFIRM_PATH,
              confirm_sha=registry.sha_file(rc.CONFIRM_PATH), confirm_held=HELD, confirm_resamples=60, repo_dir=os.path.join(tmp, "work"),
              hashed_paths=lambda d: list(STUBS), products_dir=os.path.join(tmp, "products"), verdict_dir=os.path.join(tmp, "verdict"), synthetic=True, require_pins=False)
    kw.update(over)
    c = build()
    with mock.patch.object(e2e_c, "build", lambda: c):
        d = e2e_c.rehearse_deps(base=base, **kw)
    d.tmp, d.work, d.remote, d.other = (tmp,) + tuple(os.path.join(tmp, n) for n in ("work", "remote.git", "other"))
    return d


def run_confirm25(argv, deps, patches=()):
    """`run_confirm.main` under `e2e_c.run_rehearse`'s patches (`LAST_SEASON = L0`, the fake `require`) plus `patches`. `deps` is mandatory: never a real run."""
    assert deps is not None and deps.synthetic is not None
    return e2e_c.run_rehearse(argv, deps, patches)


# ── real-store sentinels ────────────────────────────────────────────────────────────────────────────────────
def real_state():
    log = None
    if os.path.exists(REAL_RUNLOG):
        with open(REAL_RUNLOG, "rb") as f:
            log = f.read()
    return git(rc.REPO, "rev-parse", "HEAD").strip(), os.path.exists(REAL_MARKER), log


class RealStore:
    """For the body: the real loaders raise, a commit or push inside the real repository raises; the real HEAD, marker and run-log are recorded before and
    after."""

    def __enter__(self):
        self.before = real_state()
        self.mocks = {name: mock.Mock(side_effect=AssertionError("a real loader was called: %s" % name)) for name in ("load_cache", "build_extras", "load_benchw")}
        self._patches = [mock.patch.object(lp_io, "load_cache", self.mocks["load_cache"]), mock.patch.object(extra, "build_extras", self.mocks["build_extras"]),
                         mock.patch.object(lp_io, "load_benchw", self.mocks["load_benchw"])]
        for meth in ("commit_one", "push"):
            self._patches.append(mock.patch.object(confirm25.Git, meth, self._not_real(getattr(confirm25.Git, meth))))
        for p in self._patches:
            p.start()
        return self

    @staticmethod
    def _not_real(orig):
        def guarded(g, *a):
            if os.path.realpath(g.repo_dir) == os.path.realpath(rc.REPO):
                raise AssertionError("a test tried to write to the real repository")
            return orig(g, *a)
        return guarded

    def __exit__(self, *exc):
        for p in reversed(self._patches):
            p.stop()
        self.after = real_state()
        return False

    def assert_untouched(self, tc):
        tc.assertFalse(self.before[1], "the real marker exists")
        tc.assertEqual(self.after, self.before)
        for name, m in self.mocks.items():
            tc.assertEqual(m.call_count, 0, name)


class Sentinels(unittest.TestCase):
    """Base class of every test that runs `--confirm`."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        fixture_facts()

    def setUp(self):
        d = confirm_deps()
        for name in LOADERS:                                           # a default is bound at class definition, so the patches alone would not reach it
            self.assertIsNot(getattr(d, name), rc.Deps.__dataclass_fields__[name].default, name)
        store = RealStore()
        store.__enter__()

        def done():
            store.__exit__(None, None, None)
            store.assert_untouched(self)
        self.addCleanup(done)
