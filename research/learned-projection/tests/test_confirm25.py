"""LP-2b-2b tests (task §14): T-C-1 (frozen parts, hashed paths), T-C-2 (arguments), T-C-3 (synthetic dry run), T-C-4 (no held row before the verified push),
T-C-5 (one shot), T-C-6 (pre-marker refusals), T-C-7 (push retry), T-C-8 (the dry run cannot touch the real store), T-C-9 (RIDGE), T-C-10 (discrepancies),
T-C-11 (failure after the push), T-C-12 (readiness, G spread), T-C-13 (verdict), T-C-14 (copies). Every Fact is asserted in setUp / setUpClass. Every
`--confirm` here runs on temporary git repositories and the synthetic panel; none touches the real store. The only pickle read is the synthetic cache these tests
build themselves (`e2e_c25.build()`, a temporary folder)."""
import contextlib
import copy
import glob
import inspect
import io
import json
import os
import re
import subprocess
import tempfile
import unittest
from unittest import mock

import numpy as np
import pandas as pd

import run_confirm as rc
from lp import asof, baselines, confirm, confirm25, evaluate, evaluate_w, io as lp_io, metrics, registry, registry_w, report, report_s2b, report_s2b2b, season_models as sm
from lp import season_prior, weekly_data as wd, weekly_models
from tests import e2e_c
from tests import e2e_c25 as e25
from tests.e2e_c25 import ARGV, DATE, HELD, L0, POSITIONS

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIGINAL = "461797d:research/learned-projection/run_confirm.py"
CONFIRM_ANCHOR = "467092553b3cbe478a254125a1f34da013b4b221a4aa4e45e012332c1655e733"
CANDS = ("h", "g")


def _run(argv, deps, patches=()):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        r = e25.run_confirm25(argv, deps, patches)
    return r, out.getvalue(), err.getvalue()


def _norm(s):
    return re.sub(r"\s+", " ", s).strip()


def _original():
    r = subprocess.run(["git", "-C", rc.REPO, "show", ORIGINAL], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


class _Counter:
    def __init__(self, fn):
        self.fn, self.n = fn, 0

    def __call__(self, *a, **k):
        self.n += 1
        return self.fn(*a, **k)


def _counted(deps):
    deps.load_cache = _Counter(deps.load_cache)
    return deps


def _modes(deps):
    return [e.get("mode") for e in registry.runlog_entries(deps.env_w)]


def _artifact_path(deps):
    return os.path.join(deps.out_dir, "%s-learned-s2b2b-confirm.json" % DATE)


def _verdict_path(deps):
    return os.path.join(deps.verdict_dir, "%s-learned-s2b2b-confirm-verdict.md" % DATE)


def _stop_path(deps):
    return os.path.join(deps.out_dir, "%s-learned-s2b2b-confirm-stop.json" % DATE)


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _artifact(deps):
    return json.loads(_read(_artifact_path(deps)))


def _marker_path(deps):
    return os.path.join(deps.work, deps.marker_rel)


_CLEAN = {}


def clean_run():
    """ONE clean `--confirm --write` on a fresh fixture, shared by T-C-3, T-C-4, T-C-13 and T-C-14. It records every loader, held-path and git event in one call
    list (T-C-4), keeps the run's evaluations and season frame, and runs under the real-store sentinels."""
    if _CLEAN:
        return _CLEAN
    e25.build()
    d = e25.confirm_deps()
    rec = e2e_c.RecC()
    seen = {}
    for name in ("load_cache", "load_teamctx", "load_extras", "load_benchw"):
        setattr(d, name, rec.wrap(name, getattr(d, name)))
    wrapped = [(pd, "read_pickle"), (baselines, "season_forecasts"), (sm, "fold"), (season_prior, "derive"), (wd, "inputs_at"), (wd, "targets_at"),
               (weekly_models, "fit_w"), (weekly_models, "predict_w"), (baselines, "weekly_forecasts"), (evaluate, "evaluate"), (evaluate_w, "labels")]
    orig_verify, orig_held, orig_products = confirm25.verify, confirm.run_held, confirm25.write_products
    orig = {}

    def push(g):
        rec.calls.append(("push", {}))
        return orig["push"](g)

    def verify(*a):
        r = orig_verify(*a)
        rec.calls.append(("verify" if r else "verify failed", {}))
        return r

    def run_held(*a, **k):
        seen["res"] = orig_held(*a, **k)
        return seen["res"]

    def write_products(sf, wk, d_):
        seen["sf"] = sf.copy()
        return orig_products(sf, wk, d_)
    with e25.RealStore() as store:
        orig["push"] = confirm25.Git.push                          # the sentinel-guarded push
        before = e25.remote_log(d)
        patches = [mock.patch.object(m, n, rec.wrap(n, getattr(m, n))) for m, n in wrapped]
        patches += [mock.patch.object(confirm25.Git, "push", push), mock.patch.object(confirm25, "verify", verify), mock.patch.object(confirm, "run_held", run_held),
                    mock.patch.object(confirm25, "write_products", write_products)]
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(registry, "require", e2e_c.fake_require_c), mock.patch.object(wd, "LAST_SEASON", L0):
            for p in patches:
                p.start()
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = rc.main(ARGV, deps=d)
            finally:
                for p in reversed(patches):
                    p.stop()
            after_last = wd.LAST_SEASON
            try:
                wd.guard(HELD)
                still_held = False
            except registry.ConfirmationHeld:
                still_held = True
    ok = code == 0
    _CLEAN.update(rc=code, out=out.getvalue(), err=err.getvalue(), deps=d, calls=rec.calls, res=seen.get("res"), sf=seen.get("sf"), before=before, store=store,
                  after_last=after_last, still_held=still_held, art=_artifact(d) if ok else None, verdict=_read(_verdict_path(d)) if ok else None)
    print(_CLEAN["out"])                                    # the T-C-3 console output (reported in the hand-back)
    return _CLEAN


# ── T-C-1 ───────────────────────────────────────────────────────────────────────────────────────────────────
class TestFrozenAndHashed(unittest.TestCase):
    """T-C-1. Fails if a frozen part drifts or a registered file escapes the marker."""

    @classmethod
    def setUpClass(cls):
        cls.old = _original()
        cls.new = _read(os.path.join(HERE, "run_confirm.py"))

    @staticmethod
    def _body(src):
        a = src.index("    log = lambda m: print", src.index("def main("))
        return src[a:src.index("    return 0\n", a) + len("    return 0\n")]

    def test_facts(self):
        self.assertGreater(len(_norm(self._body(self.old))), 1000)
        self.assertIn("rehearsal passed", self._body(self.old))

    def test_confirm_module_is_byte_identical(self):
        self.assertEqual(registry.sha_file(os.path.join(HERE, "lp", "confirm.py")), CONFIRM_ANCHOR)
        self.assertEqual(rc.CONFIRM_SHA, CONFIRM_ANCHOR)

    def test_pin_block_and_deps_fields(self):
        for pat in (r"^import os$.*?(?=^import argparse)", r"@dataclass\n.*?runlog: bool = True"):
            a, b = re.search(pat, self.old, re.M | re.S), re.search(pat, self.new, re.M | re.S)
            self.assertEqual(_norm(b.group(0)), _norm(a.group(0)), pat)

    def test_parser_lines(self):
        old = self.old.splitlines()
        main = _norm(inspect.getsource(rc.main))
        at = 0
        for n in [139] + list(range(141, 147)):
            line = _norm(old[n - 1])
            self.assertTrue(line, n)
            found = main.find(line, at)
            self.assertGreaterEqual(found, 0, (n, line))
            at = found + len(line)

    def test_rehearse_body(self):
        self.assertEqual(_norm(self._body(inspect.getsource(rc.main))), _norm(self._body(self.old)))

    def test_hashed_paths(self):
        got = confirm25.hashed_paths(rc.REPO)
        pre = confirm25.RESEARCH
        want = set()
        for n in registry.NAMES:
            want |= {pre + p for p in registry.season_code(n) + registry.SEASON_HARNESS + registry_w.WEEKLY_CODE(n) + registry_w.WEEKLY_HARNESS}
        want |= {pre + p for p in ("lp/confirm.py", "lp/confirm25.py", "lp/report_s2b2b.py", "run_confirm.py", "candidates/H.json", "candidates/G.json")}
        want.add(".claude/tasks/learned-projection-1a-harness.md")
        self.assertEqual(sorted(want - set(got)), [])
        self.assertEqual([p for p in got if p.startswith(pre + "tests/")], [])


# ── T-C-2 ───────────────────────────────────────────────────────────────────────────────────────────────────
class _FakeGit:
    """A git factory that records every call and fails on any use."""

    def __init__(self):
        self.calls = []

    def __call__(self, repo_dir):
        self.calls.append(("factory", repo_dir))
        return self

    def __getattr__(self, name):
        def call(*a, **k):
            self.calls.append((name, a))
            raise confirm25.GitError("the fake git was called: %s" % name)
        return call


class TestArguments(e25.Sentinels):
    """T-C-2. Fails if a one-shot run can start in a form that loses its results or claims a rerun."""

    def setUp(self):
        super().setUp()
        self.git = _FakeGit()
        self.deps = e25.confirm_deps(git=self.git)
        self.deps.load_meta, self.deps.load_cache = _Counter(self.deps.load_meta), _Counter(self.deps.load_cache)
        self.assertEqual((self.git.calls, self.deps.load_meta.n, self.deps.load_cache.n), ([], 0, 0))      # Fact
        probe = _FakeGit()
        probe("x")
        self.assertEqual(len(probe.calls), 1)                                                              # Fact: the factory records every call

    def test_parse_errors(self):
        for argv in ([], ["--rehearse", "--confirm"], ["--confirm", "--held", "2025"]):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit, msg=argv) as cm:
                    rc.main(argv, deps=self.deps)
            self.assertEqual(cm.exception.code, 2, argv)

    def test_refused_forms(self):
        base = ["--confirm", "--write", "--date", DATE, "--resamples", "60"]
        for argv in ([a for a in base if a != "--write"], base + ["--again", "x"], base[:-1] + ["7"]):
            r, out, err = _run(argv, self.deps)
            self.assertEqual(r, 2, (argv, err[-500:]))
            self.assertIn("--confirm needs --write", err)
            self.assertEqual((self.git.calls, self.deps.load_meta.n, self.deps.load_cache.n), ([], 0, 0), argv)


# ── T-C-3 ───────────────────────────────────────────────────────────────────────────────────────────────────
class TestDryRun(e25.Sentinels):
    """T-C-3. Fails if the path cannot reach the held season, or runs it without the marker."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.c = e25.build()
        weeks = cls.c["full"].weeks
        cls.held_rows = weeks[(weeks["S"] == HELD) & weeks["played"].astype(bool)]
        cls.cache = pd.read_pickle(cls.c["inputs"])
        cls.clean = clean_run()

    def test_facts(self):
        joined = self.held_rows.merge(self.c["benchw"][["pid", "S", "w"]], on=["pid", "S", "w"])
        for P in POSITIONS:
            self.assertTrue((self.held_rows["position"] == P).any(), P)
            self.assertTrue((joined["position"] == P).any(), P)
        for n in registry.NAMES:
            self.assertEqual(int(self.cache[n]["S"].max()), L0)

    def test_dry_run(self):
        run, d = self.clean, self.clean["deps"]
        self.assertEqual(run["rc"], 0, run["err"][-2000:])
        run["store"].assert_untouched(self)
        log = e25.remote_log(d)
        self.assertEqual(log[1:], run["before"])                                   # exactly one new commit
        head = log[0]
        self.assertEqual(e25.git(d.remote, "diff", "--name-only", run["before"][0], head).split(), [d.marker_rel])
        entries = [e for e in registry.runlog_entries(d.env_w) if e.get("mode") == "confirm-2025"]
        self.assertEqual(_modes(d), ["confirm-2025"])
        self.assertEqual((entries[0]["markerCommit"], entries[0]["held"]), (head, HELD))
        for p in [_artifact_path(d), _verdict_path(d)] + list(confirm25.product_paths(d.products_dir).values()):
            self.assertTrue(os.path.exists(p), p)
        art = run["art"]
        self.assertEqual(art["season"]["folds"], [HELD])
        self.assertEqual(sorted(art["readiness"]), ["g", "h"])
        for c in CANDS:
            for layer in ("season", "weekly"):
                self.assertEqual(sorted(art["readiness"][c][layer]), sorted(POSITIONS), (c, layer))
            for P in ("QB", "TE"):
                self.assertIsNone(art["readiness"][c]["weekly"][P]["ready"])
            for P in ("RB", "WR"):
                self.assertIsInstance(art["readiness"][c]["weekly"][P]["ready"], bool)
            for P in POSITIONS:
                self.assertIsInstance(art["readiness"][c]["season"][P]["ready"], bool)
        for P in POSITIONS:
            for c in CANDS:
                self.assertIs(art["season"][P][c]["ridge"]["identityPass"], True, (P, c))
        self.assertEqual(art["discrepancies"], [])                                 # the rescore and the identity passed
        self.assertIn("every number equal", run["out"])
        self.assertEqual((art["marker"]["commit"], art["marker"]["parent"], art["marker"]["codeHead"]), (head, run["before"][0], run["before"][0]))
        body = json.loads(_read(_marker_path(d)))
        self.assertEqual((body["held"], sorted(body["hashes"]), len(body["caches"])), (HELD, sorted(e25.STUBS), 9))
        self.assertEqual(art["products"], {k: registry.sha_file(p) for k, p in confirm25.product_paths(d.products_dir).items()})
        self.assertEqual(run["after_last"], L0)
        self.assertTrue(run["still_held"])


# ── T-C-4 ───────────────────────────────────────────────────────────────────────────────────────────────────
class TestNothingHeldBeforeThePush(e25.Sentinels):
    """T-C-4. Fails if a held-season row reaches a table, fit or metric before the marker is on origin."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.c = e25.build()
        cls.clean = clean_run()

    def test_facts(self):
        probe = e2e_c.RecC()
        probe.wrap("x", lambda *a: None)(self.c["full"])
        self.assertEqual(probe.maxima("x")[0][0], HELD)                            # the recorder can see a held row

    def test_order(self):
        self.assertEqual(self.clean["rc"], 0, self.clean["err"][-1500:])
        calls = self.clean["calls"]
        names = [n for n, _ in calls]
        self.assertEqual(names.count("verify"), 1)
        verified = names.index("verify")
        self.assertIn("push", names[:verified])
        loaders = ("load_cache", "load_teamctx", "load_extras", "load_benchw", "read_pickle")
        for name in loaders:
            at = [i for i, n in enumerate(names) if n == name]
            self.assertTrue(at, name)
            self.assertGreater(min(at), verified, name)
        held = [(i, n) for i, (n, seen) in enumerate(calls) if any(v is not None and v >= HELD for v in seen.values())]
        self.assertTrue(held)
        for i, n in held:
            self.assertGreater(i, verified, n)
        fits = [seen for n, seen in calls if n == "fit_w"]
        self.assertTrue(fits)
        for seen in fits:
            self.assertLessEqual(seen[0], L0)                                      # frame_tr


# ── T-C-5 ───────────────────────────────────────────────────────────────────────────────────────────────────
class TestOneShot(e25.Sentinels):
    """T-C-5. Fails if the one-shot can be repeated."""

    def _assert_refused(self, d, name):
        d.load_cache = _Counter(d.load_cache)
        remote, entries = e25.remote_log(d), registry.runlog_entries(d.env_w)
        r, out, err = _run(ARGV, d)
        self.assertEqual(r, 2, err[-800:])
        self.assertIn("one-shot refusal: %s " % name, err)
        self.assertEqual(d.load_cache.n, 0)
        self.assertEqual(e25.remote_log(d), remote)
        self.assertEqual(registry.runlog_entries(d.env_w), entries)

    def _clean(self):
        d = e25.confirm_deps()
        r, out, err = _run(ARGV, d)
        self.assertEqual(r, 0, err[-1500:])
        return d

    def _unpushed(self):
        """A run whose push always fails: the marker stays a local commit."""
        d = _counted(e25.confirm_deps())
        boom = mock.Mock(side_effect=confirm25.GitError("no network"))
        r, out, err = _run(ARGV, d, patches=(mock.patch.object(confirm25.Git, "push", lambda g: boom()),))
        self.assertEqual(r, 4, err[-800:])
        self.assertEqual(boom.call_count, d.push_attempts)
        self.assertEqual(d.load_cache.n, 0)
        self.assertEqual(_modes(d), [])
        return d

    def test_a_after_a_clean_run(self):
        self._assert_refused(self._clean(), "run-log")

    def test_b_pushed_then_erased_locally(self):
        d = self._clean()
        code_head = _artifact(d)["marker"]["codeHead"]
        e25.git(d.work, "reset", "-q", "--hard", code_head)
        e25.git(d.work, "update-ref", "refs/remotes/origin/main", code_head)
        e25.git(d.work, "reflog", "expire", "--expire=now", "--all")
        keep = [e for e in registry.runlog_entries(d.env_w) if e.get("mode") != "confirm-2025"]
        e25.write(d.env_w.runlog, "".join(json.dumps(e) + "\n" for e in keep))
        for p in [_artifact_path(d), _verdict_path(d)] + list(confirm25.product_paths(d.products_dir).values()):
            os.remove(p)
        # Fact: nothing local holds a trace; the bare remote does
        self.assertEqual(e25.git(d.work, "log", "--all", "--reflog", "--format=%H", "--", d.marker_rel).split(), [])
        self.assertFalse(os.path.exists(_marker_path(d)))
        self.assertFalse(any(os.path.exists(p) for p in confirm25.product_paths(d.products_dir).values()))
        self.assertEqual(len(e25.remote_log(d, d.marker_rel)), 1)
        self._assert_refused(d, "remote history")

    def test_c_committed_locally_only(self):
        d = self._unpushed()
        self.assertTrue(os.path.exists(_marker_path(d)))                           # Fact: the committed marker file
        self.assertEqual(e25.remote_log(d, d.marker_rel), [])
        self._assert_refused(d, "working tree")

    def test_d_reset_away_locally(self):
        d = self._unpushed()
        marker = e25.git(d.work, "rev-parse", "HEAD").strip()
        e25.git(d.work, "reset", "-q", "--hard", "HEAD~1")
        # Fact: reachable from the reflog only, and the remote lacks it
        self.assertFalse(os.path.exists(_marker_path(d)))
        self.assertEqual(e25.git(d.work, "log", "--all", "--format=%H", "--", d.marker_rel).split(), [])
        self.assertIn(marker, e25.git(d.work, "log", "--all", "--reflog", "--format=%H", "--", d.marker_rel).split())
        self.assertEqual(e25.remote_log(d, d.marker_rel), [])
        self._assert_refused(d, "local history")

    def test_e_run_log_entry_only(self):
        d = e25.confirm_deps()
        registry.runlog_append(d.env_w, {"mode": "confirm-2025"})
        self._assert_refused(d, "run-log")

    def test_f_untracked_marker_only(self):
        d = e25.confirm_deps()
        e25.write(_marker_path(d), "{}\n")
        self.assertIn(d.marker_rel, e25.git(d.work, "ls-files", "--others", "--exclude-standard").split())        # Fact
        self._assert_refused(d, "working tree")


# ── T-C-6 ───────────────────────────────────────────────────────────────────────────────────────────────────
class TestPreMarkerRefusals(e25.Sentinels):
    """T-C-6. Fails if a check runs after the marker."""

    def _refused(self, d, message, patches=()):
        d.load_cache = _Counter(d.load_cache)
        remote = e25.remote_log(d)
        r, out, err = _run(ARGV, d, patches)
        self.assertEqual(r, 2, (message, err[-800:]))
        self.assertIn(message, err)
        self.assertFalse(os.path.exists(_marker_path(d)), message)
        self.assertEqual(e25.remote_log(d), remote, message)
        self.assertEqual(registry.runlog_entries(d.env_w), [], message)
        self.assertEqual(d.load_cache.n, 0, message)

    def test_modified_hashed_path(self):
        d = e25.confirm_deps()
        e25.write(os.path.join(d.work, e25.DUMMY), "X = 2\n")
        self.assertNotEqual(subprocess.run(["git", "-C", d.work, "diff", "--quiet", "HEAD", "--", e25.DUMMY]).returncode, 0)      # Fact
        self._refused(d, "the tracked tree is not clean")

    def test_unpushed_commit(self):
        d = e25.confirm_deps()
        e25.write(os.path.join(d.work, "note.txt"), "x\n")
        e25.git(d.work, "add", "note.txt")
        e25.git(d.work, "commit", "-q", "-m", "unpushed")
        self.assertEqual(len(e25.git(d.work, "rev-list", "origin/main..HEAD").split()), 1)                                         # Fact
        self._refused(d, "unpushed commits")

    def test_wrong_confirm_sha(self):
        d = e25.confirm_deps(confirm_sha="0" * 64)
        self.assertNotEqual(registry.sha_file(d.confirm_path), d.confirm_sha)                                                      # Fact
        self._refused(d, "lp/confirm.py SHA-256")

    def test_wrong_s1a_or_rehearsal_sha(self):
        for field, path, message in (("dev_s1a_sha", "dev_s1a_path", "s1a dev panel SHA-256"), ("rehearsal_sha", "rehearsal_path", "s2b2a rehearsal SHA-256")):
            d = e25.confirm_deps(**{field: "0" * 64})
            self.assertNotEqual(registry.sha_file(getattr(d, path)), getattr(d, field))                                            # Fact
            self._refused(d, message)

    def test_require_held(self):
        def require(name, T, layer="season", env=None):
            if T >= HELD:
                raise registry.ConfirmationHeld("held by the test")
            return e2e_c.fake_require_c(name, T, layer, env)
        with self.assertRaises(registry.ConfirmationHeld):
            require("H", HELD)                                                                                                     # Fact
        self._refused(e25.confirm_deps(), "held by the test", patches=(mock.patch.object(registry, "require", require),))

    def test_guard_switched_off(self):
        noop = lambda S, confirm=False: None
        self.assertIsNone(noop(HELD))                                                                                              # Fact
        self._refused(e25.confirm_deps(), "did not raise", patches=(mock.patch.object(wd, "guard", noop),))

    def test_pins_required(self):
        d = e25.confirm_deps(require_pins=True)
        with mock.patch.dict(os.environ):
            os.environ.pop("PYTHONHASHSEED", None)
            self.assertNotIn("PYTHONHASHSEED", os.environ)                                                                         # Fact
            self._refused(d, "pins are not in force")

    def test_unexpected_error_before_the_marker(self):
        """Flag 5: a non-GitError raised by a pre-marker step is a refusal (2), not a traceback. Fails if `_confirm` lets it escape."""
        d = _counted(e25.confirm_deps())
        with open(d.env_w.runlog, "a") as f:
            f.write("{not json\n")
        with self.assertRaises(ValueError):
            registry.runlog_entries(d.env_w)                                                                                       # Fact: the corrupt line raises
        remote = e25.remote_log(d)
        r, out, err = _run(ARGV, d)
        self.assertEqual(r, 2, err[-800:])
        self.assertIn("before the marker: ", err)
        self.assertFalse(os.path.exists(_marker_path(d)))
        self.assertEqual(e25.remote_log(d), remote)
        self.assertEqual(d.load_cache.n, 0)


# ── T-C-7 ───────────────────────────────────────────────────────────────────────────────────────────────────
class TestPushRetry(e25.Sentinels):
    """T-C-7. Fails if the marker lands on top of a code change."""

    def _with_advance(self, rel, text):
        d = _counted(e25.confirm_deps())
        state = {}
        orig = confirm25.Git.push

        def push(g):
            if not state:
                state["pre"] = g.head()
                state["adv"] = e25.advance(d, rel, text)
                state["on_remote"] = state["adv"] in e25.remote_log(d)
            return orig(g)
        r, out, err = _run(ARGV, d, patches=(mock.patch.object(confirm25.Git, "push", push),))
        self.assertTrue(state["on_remote"])                                        # Fact: the advancing commit is on the remote before the first push
        return d, state, r, err

    def test_unrelated_commit_is_rebased_over(self):
        d, state, r, err = self._with_advance("notes/capture.txt", "x\n")
        self.assertEqual(r, 0, err[-1500:])
        log = e25.remote_log(d)
        self.assertEqual(log[1], state["adv"])                                     # marker last
        self.assertEqual(len(log), 3)
        self.assertEqual(e25.remote_log(d, d.marker_rel), [log[0]])
        self.assertNotEqual(log[0], state["pre"])                                  # the rebase rewrote it
        entry = [e for e in registry.runlog_entries(d.env_w) if e.get("mode") == "confirm-2025"][0]
        marker = _artifact(d)["marker"]
        self.assertEqual((entry["markerCommit"], marker["commit"], marker["parent"]), (log[0], log[0], state["adv"]))

    def test_guarded_change_stops(self):
        d, state, r, err = self._with_advance(e25.DUMMY, "X = 3\n")
        self.assertEqual(r, 4, err[-1500:])
        self.assertIn("guarded paths", err)
        self.assertEqual(e25.remote_log(d, d.marker_rel), [])
        self.assertEqual(e25.remote_log(d)[0], state["adv"])
        self.assertEqual(d.load_cache.n, 0)
        self.assertEqual(_modes(d), [])


# ── T-C-8 ───────────────────────────────────────────────────────────────────────────────────────────────────
class TestCannotTouchTheRealStore(e25.Sentinels):
    """T-C-8. Fails if a test run could write or push the real marker or read the real held season."""

    def setUp(self):
        super().setUp()
        self.assertEqual(subprocess.run(["git", "-C", rc.REPO, "rev-parse", "--git-dir"], capture_output=True).returncode, 0)      # Fact: REPO is a git repository
        probe = _FakeGit()
        with self.assertRaises(confirm25.GitError):
            probe("x").fetch()                                                                                                     # Fact: it raises on any call

    def test_synthetic_run_on_the_real_repository(self):
        git = _FakeGit()
        d = _counted(e25.confirm_deps(git=git, repo_dir=rc.REPO))
        r, out, err = _run(ARGV, d)
        self.assertEqual(r, 2, err[-500:])
        self.assertEqual(git.calls, [])
        self.assertIn("synthetic run may not touch the real store", err)
        self.assertEqual(d.load_cache.n, 0)

    def test_synthetic_run_with_a_real_loader(self):
        fake = mock.Mock(side_effect=AssertionError("the real loader's stand-in was called"))
        d = e25.confirm_deps(load_cache=fake)
        r, out, err = _run(ARGV, d, patches=(mock.patch.object(lp_io, "load_cache", fake),))
        self.assertEqual(fake.call_count, 0)
        self.assertEqual(r, 2, err[-500:])
        self.assertIn("may not use a real loader", err)

    def test_synthetic_run_reading_the_real_store(self):
        fake = mock.Mock(side_effect=AssertionError("load_cache was called"))
        path = os.path.join(rc.REPO, "package.json")
        self.assertTrue(os.path.exists(path))                                                                                      # Fact
        d = e25.confirm_deps(inputs_path=path, load_cache=fake)
        r, out, err = _run(ARGV, d)
        self.assertEqual(r, 2, err[-500:])
        self.assertIn("synthetic run may not touch the real store", err)
        self.assertEqual(fake.call_count, 0)

    def test_real_run_with_another_season(self):
        git = _FakeGit()
        d = _counted(e25.confirm_deps(git=git, repo_dir=rc.REPO, synthetic=False))
        self.assertNotEqual(d.confirm_held, 2025)                                                                                  # Fact
        r, out, err = _run(ARGV, d)
        self.assertEqual(r, 2, err[-500:])
        self.assertEqual(git.calls, [])
        self.assertIn("a real run uses this repository and holds season 2025 only", err)
        self.assertEqual(d.load_cache.n, 0)


# ── T-C-9 ───────────────────────────────────────────────────────────────────────────────────────────────────
class TestRidge(e25.Sentinels):
    """T-C-9 (fixture part). Fails if the held path scores RIDGE on other rows or folds than the dev run. Which SET is read is checked by `TestRidgeSetUnit`: no
    synthetic headline row lies outside stratum V (task §14, ruling of 2026-11-27)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        c = cls.c = e25.build()
        base = e2e_c.make_base_c()
        env = registry.Env(base=base, repo=base, prereg=e2e_c.e2e_w.report_hash())
        env_w = registry_w.weekly_env(base=base, repo=base, prereg=e2e_c.e2e_w.report_hash(), data_fn=lambda: {})
        with mock.patch.object(wd, "LAST_SEASON", L0), mock.patch.object(registry, "require", e2e_c.fake_require_c):
            tables = wd.trim(c["full"], last=L0)
            specs_s = {n: e2e_c.season_spec_c(n) for n in registry.NAMES}
            specs_w = {n: e2e_c.weekly_spec_c(n) for n in registry.NAMES}
            store = sm.Store(tables, c["panel"].meta["keys"], c["panel"].meta["weights"], specs_s["H"])
            held = confirm.run_held(tables, store, pd.read_pickle(c["inputs"]), specs_s, specs_w, L0, wd.trim_frame(c["benchw"], last=L0), env, env_w, 60)
        cls.season = held.season
        with open(c["s2a"]) as f:
            cls.s2a = json.load(f)["results"]
        cls.s1a = e25.standin_s1a()["results"]["season"]

    def _same(self, a, b, msg):
        self.assertIsNotNone(a, msg)
        self.assertLessEqual(abs(a - b), 1e-9 * (1 + abs(b)), (msg, a, b))

    def test_run_held_equals_the_dev_row(self):
        rr = confirm25.ridge_report(self.season)
        for P in POSITIONS:
            self._same(rr[P]["h"]["d"], self.s2a[P]["h"]["reportOnly"]["headline"]["RIDGE"]["dByFold"][str(L0)], P)
            for c in CANDS:
                self._same(rr[P][c]["benchMae"], self.s1a[P]["headline"]["RIDGE"]["maeByFold"][str(L0)], (P, c))

    def test_ridge_check_equals_run_held(self):
        d = e25.confirm_deps()
        remote = e25.remote_log(d)
        r, out, err = _run(["--ridge-check", "--write", "--date", DATE, "--resamples", "60"], d)
        self.assertEqual(r, 0, err[-1500:] + out[-1500:])
        art = json.loads(_read(os.path.join(d.out_dir, "%s-learned-s2b2b-ridge-check.json" % DATE)))
        rr = confirm25.ridge_report(self.season)
        for P in POSITIONS:
            self._same(art["values"][P]["h"]["d"]["run"], rr[P]["h"]["d"], P)
            self._same(art["values"][P]["h"]["benchMae"]["run"], rr[P]["h"]["benchMae"], P)
        self.assertEqual(art["held"], L0)
        self.assertEqual(_modes(d), ["confirm-ridge-check"])
        self.assertEqual(e25.remote_log(d), remote)
        self.assertFalse(os.path.exists(_marker_path(d)))


class TestRidgeSetUnit(unittest.TestCase):
    """T-C-9 (unit part). Fails if `ridge_report` scores another set than the headline rows."""

    @staticmethod
    def _entry(base):
        return {"n": int(base), "d": {"value": base + 0.5, "ci": [base - 1.0, base + 2.0]}, "benchMae": {"value": base + 10.25, "ci": [base + 9.0, base + 12.0]},
                "candMae": base + 11.0}

    def setUp(self):
        self.season = {P: {c: {"reportOnly": {"headline": {"RIDGE": self._entry(100 * i + 10 * j + 1)}, "V": {"RIDGE": self._entry(100 * i + 10 * j + 5)}}}
                           for j, c in enumerate(CANDS)} for i, P in enumerate(POSITIONS)}
        for P in POSITIONS:                                                        # Fact: the two sets differ in every reported field, both candidates
            for c in CANDS:
                h, v = (self.season[P][c]["reportOnly"][k]["RIDGE"] for k in ("headline", "V"))
                for a, b in ((h["n"], v["n"]), (h["d"]["value"], v["d"]["value"]), (h["d"]["ci"], v["d"]["ci"]), (h["benchMae"]["value"], v["benchMae"]["value"])):
                    self.assertNotEqual(a, b, (P, c))

    def test_reads_the_headline_set(self):
        got = confirm25.ridge_report(self.season)
        self.assertEqual(sorted(got), sorted(POSITIONS))
        for P in POSITIONS:
            for c in CANDS:
                h = self.season[P][c]["reportOnly"]["headline"]["RIDGE"]
                self.assertEqual(got[P][c], {"n": h["n"], "d": h["d"]["value"], "ci": h["d"]["ci"], "benchMae": h["benchMae"]["value"]}, (P, c))


# ── T-C-10 ──────────────────────────────────────────────────────────────────────────────────────────────────
class TestDiscrepancies(e25.Sentinels):
    """T-C-10. Fails if a broken identity passes silently or the run discards results."""
    MOVE = 1e-6

    def _assert_kept(self, d, r, err):
        self.assertEqual(r, 3, err[-1500:])
        self.assertTrue(os.path.exists(_verdict_path(d)))
        self.assertEqual(len(e25.remote_log(d, d.marker_rel)), 1)
        return _artifact(d)["discrepancies"]

    def test_ridge_identity(self):
        s1a = e25.standin_s1a()
        cell = s1a["results"]["season"]["WR"]["headline"]["RIDGE"]["maeByFold"]
        old = cell[str(HELD)]
        cell[str(HELD)] = old + self.MOVE
        path = os.path.join(tempfile.mkdtemp(), "s1a-moved.json")
        e25.write(path, json.dumps(s1a))
        measure = abs(cell[str(HELD)] - old) / (1 + abs(old))
        self.assertGreater(measure, 1e-9)                                                                                          # Fact
        self.assertLess(measure, 0.05)                                                                                             # Fact
        d = e25.confirm_deps(dev_s1a_path=path, dev_s1a_sha=registry.sha_file(path))
        r, out, err = _run(ARGV, d)
        self.assertEqual(self._assert_kept(d, r, err), ["RIDGE identity WR"])

    def test_rescore(self):
        orig = confirm25.write_products
        moved = []

        def rounded(sf, wk, products_dir):
            moved.append(float((sf["g"].round(4) - sf["g"]).abs().max()))
            return orig(sf.assign(g=sf["g"].round(4)), wk.assign(g=wk["g"].round(4)), products_dir)
        d = e25.confirm_deps()
        r, out, err = _run(ARGV, d, patches=(mock.patch.object(confirm25, "write_products", rounded),))
        self.assertGreater(moved[0], 1e-9)                                                                                         # Fact
        disc = self._assert_kept(d, r, err)
        self.assertTrue(disc and all(x.startswith("rescore ") for x in disc), disc)
        self.assertTrue(all(" g " in x for x in disc), disc)


# ── T-C-11 ──────────────────────────────────────────────────────────────────────────────────────────────────
class TestFailureAfterThePush(e25.Sentinels):
    """T-C-11. Fails if a post-marker failure escapes as a traceback without a record, or permits a rerun."""

    def test_run_held_raises(self):
        d = e25.confirm_deps()
        on_remote = []

        def boom(*a, **k):
            on_remote.append(len(e25.remote_log(d, d.marker_rel)))
            raise ValueError("boom in the held run")
        patches = (mock.patch.object(confirm, "run_held", boom),)
        r, out, err = _run(ARGV, d, patches)
        self.assertEqual(on_remote, [1])                                                                       # Fact: the marker is on the remote before run_held
        self.assertEqual(r, 5, err[-1500:])
        rec = json.loads(_read(_stop_path(d)))
        self.assertEqual((rec["stage"], rec["type"], rec["message"]), ("run_held", "ValueError", "boom in the held run"))
        self.assertIn("boom in the held run", rec["traceback"])
        self.assertEqual(rec["marker"]["commit"], e25.remote_log(d)[0])
        self.assertEqual(_modes(d), ["confirm-2025", "confirm-2025-stop"])
        self.assertEqual(glob.glob(os.path.join(d.verdict_dir, "*")), [])
        r, out, err = _run(ARGV, d, patches)
        self.assertEqual(r, 2, err[-800:])
        self.assertIn("one-shot refusal: run-log ", err)
        self.assertEqual(on_remote, [1])


    def test_interrupt_is_recorded_and_reraised(self):
        """Flag 8(i). Fails if a KeyboardInterrupt after the push is swallowed into a return code."""
        d = e25.confirm_deps()

        def interrupt(*a, **k):
            raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            _run(ARGV, d, (mock.patch.object(confirm, "run_held", interrupt),))
        rec = json.loads(_read(_stop_path(d)))
        self.assertEqual((rec["stage"], rec["type"]), ("run_held", "KeyboardInterrupt"))
        self.assertEqual(_modes(d), ["confirm-2025", "confirm-2025-stop"])

    def test_oversize_artifact_is_a_discrepancy(self):
        """Flag 8(ii). Fails if the over-1 MB note is lost from the artifact or does not make the run a stop (3)."""
        d = e25.confirm_deps()
        r, out, err = _run(ARGV, d, (mock.patch.object(rc, "ARTIFACT_LIMIT", 1),))
        self.assertEqual(r, 3, err[-800:])
        self.assertIn("artifact over 1 MB (written anyway)", _artifact(d)["discrepancies"])
        self.assertTrue(os.path.exists(_verdict_path(d)))

    def test_hash_recheck_fires(self):
        """Flag 7. Fails if a hashed file changed during the run is not reported."""
        d = e25.confirm_deps()
        orig = confirm.run_held
        dummy = os.path.join(d.work, e25.DUMMY)

        def touching(*a, **k):
            res = orig(*a, **k)
            e25.write(dummy, "X = 99\n")
            return res
        r, out, err = _run(ARGV, d, (mock.patch.object(confirm, "run_held", touching),))
        marker = json.loads(_read(_marker_path(d)))
        self.assertNotEqual(registry.sha_file(dummy), marker["hashes"][e25.DUMMY])                                                # Fact
        self.assertEqual(r, 3, err[-800:])
        self.assertEqual(_artifact(d)["discrepancies"], ["hash recheck " + e25.DUMMY])
        self.assertTrue(os.path.exists(_verdict_path(d)))


class TestStartMarkerFailures(e25.Sentinels):
    """Flag 6: step-10 failure paths. Fails if an unverified or uncommitted marker lets the held season be read."""

    def _assert_stopped_at_the_marker(self, d, r, err):
        self.assertEqual(r, 4, err[-800:])
        self.assertEqual(d.load_cache.n, 0)
        self.assertNotIn("confirm-2025", _modes(d))
        self.assertTrue(os.path.exists(_marker_path(d)))

    def _second_run_refused(self, d):
        r, out, err = _run(ARGV, d)
        self.assertEqual(r, 2, err[-800:])
        self.assertIn("working tree", err)
        self.assertEqual(d.load_cache.n, 0)

    def test_unverified_marker(self):
        d = _counted(e25.confirm_deps())
        real = confirm25.Git.show

        def show(g, ref, path):
            return b"x" if path == d.marker_rel else real(g, ref, path)
        r, out, err = _run(ARGV, d, (mock.patch.object(confirm25.Git, "show", show),))
        with open(_marker_path(d), "rb") as f:
            self.assertNotEqual(f.read(), b"x")                                                                                    # Fact: the patched bytes differ
        self._assert_stopped_at_the_marker(d, r, err)
        self.assertIn("not verified on origin", err)
        self._second_run_refused(d)

    def test_commit_fails(self):
        d = _counted(e25.confirm_deps())
        remote = e25.remote_log(d)

        def boom(g, path, msg):
            raise confirm25.GitError("commit refused by the test")
        r, out, err = _run(ARGV, d, (mock.patch.object(confirm25.Git, "commit_one", boom),))
        self._assert_stopped_at_the_marker(d, r, err)
        self.assertIn("commit refused by the test", err)
        self.assertEqual(e25.remote_log(d), remote)
        self._second_run_refused(d)


# ── T-C-12 ──────────────────────────────────────────────────────────────────────────────────────────────────
class TestReadinessUnit(unittest.TestCase):
    """T-C-12 (readiness). Fails if readiness adds a threshold or drops a benchmark."""
    WIN = ("beats", -0.1)

    @staticmethod
    def _inputs(season_cells, weekly_cells):
        """`*_cells[(cand, pos)]` = ((dev label, held d) for the first benchmark, (..) for the second); every other cell is a plain no-difference."""
        plain = (("no-difference", 1.0), ("no-difference", 1.0))
        dev_s, season = {P: {} for P in POSITIONS}, {P: {} for P in POSITIONS}
        dev_w, weekly = {c: {P: {} for P in POSITIONS} for c in CANDS}, {c: {P: {} for P in POSITIONS} for c in CANDS}
        for c in CANDS:
            for P in POSITIONS:
                s = season_cells.get((c, P), plain)
                dev_s[P][c] = {"labels": {b: {"label": s[i][0]} for i, b in enumerate(("B2", "B1c"))}}
                season[P][c] = {"labels": {b: {"d": {"value": s[i][1]}} for i, b in enumerate(("B2", "B1c"))}}
                w = weekly_cells.get((c, P), plain)
                dev_w[c][P] = {b: {"label": w[i][0]} for i, b in enumerate(("STD", "B1c"))}
                weekly[c][P] = {b: {"d": {"value": w[i][1]}} for i, b in enumerate(("STD", "B1c"))}
        return dev_s, dev_w, season, weekly

    def setUp(self):
        w = self.WIN
        season = {("h", "QB"): (w, w), ("h", "RB"): (("beats", 0.1), w), ("h", "WR"): (("beats", 0.0), w), ("h", "TE"): (("beats", None), w),
                  ("g", "QB"): (("no-difference", -5.0), ("no-difference", -5.0)), ("g", "RB"): (w, w), ("g", "WR"): (w, w), ("g", "TE"): (w, w)}
        weekly = {("h", "QB"): (w, w), ("h", "RB"): (w, w), ("h", "WR"): (w, ("beats", 0.1)), ("h", "TE"): (w, w)}
        self.got = confirm25.readiness(*self._inputs(season, weekly))

    def test_season(self):
        r = self.got["readiness"]
        self.assertEqual({P: r["h"]["season"][P]["ready"] for P in POSITIONS}, {"QB": True, "RB": False, "WR": False, "TE": False})
        self.assertEqual({P: r["g"]["season"][P]["ready"] for P in POSITIONS}, {"QB": False, "RB": True, "WR": True, "TE": True})
        self.assertTrue(r["h"]["season"]["TE"]["bench"]["B2"]["dMissing"])
        self.assertEqual(self.got["flags"], ["season TE h B2: no difference on the held season"])

    def test_weekly(self):
        r = self.got["readiness"]["h"]["weekly"]
        self.assertEqual({P: r[P]["ready"] for P in POSITIONS}, {"QB": None, "RB": True, "WR": False, "TE": None})

    def test_season_gate_uses_the_confirmed_labels(self):
        yes, no = {"B2": "beats", "B1c": "beats"}, {"B2": "no-difference", "B1c": "no-difference"}
        half = {"B2": "no-difference", "B1c": "beats"}
        want = {"h": {"QB": yes, "RB": half, "WR": half, "TE": half}, "g": {"QB": no, "RB": yes, "WR": yes, "TE": yes}}
        self.assertTrue(metrics.gate({P: yes for P in POSITIONS}))                 # Fact: on h's DEVELOPMENT labels (all beats) the gate would pass
        for c, passes in (("h", False), ("g", True)):
            self.assertEqual(metrics.gate(want[c]), passes)
            self.assertEqual(self.got["gates"][c]["season"], passes, c)


class TestGSpreadUnit(unittest.TestCase):
    """T-C-12 (G spread). Fails if the bound uses other rows than the ones d was computed on."""

    def setUp(self):
        nan = np.nan
        rows = [  # T, headline, stratum, b2, covered, b1c, ridge, g
            (HELD, True, "V", 1.0, True, 1.0, 1.0, 2.0),
            (HELD, True, "V", 1.0, False, nan, nan, 4.0),
            (HELD, True, "N", nan, True, 3.0, 5.0, 100.0),
            (HELD, False, "V", 1.0, True, 1.0, 1.0, 50.0),
            (HELD, True, "N", nan, False, nan, 7.0, -8.0),
            (L0, True, "V", 1.0, True, 1.0, 1.0, 1000.0)]
        self.sf = pd.DataFrame(rows, columns=["T", "headline", "stratum", "b2", "b1_covered", "b1c", "ridge", "g"]).assign(position="QB")
        held = self.sf[self.sf["T"] == HELD]
        self.assertEqual(held.loc[held["g"].abs().idxmax(), "stratum"], "N")       # Fact: the largest |g| sits on a stratum-N row, which B2 excludes
        k = 0.05 / 0.95
        self.want = {"B2": k * np.mean([3.0, 5.0]), "B1c": k * np.mean([3.0, 101.0]), "RIDGE": k * np.mean([3.0, 101.0, 9.0])}
        d = {"B2": self.want["B2"] * 1.01, "B1c": -self.want["B1c"] * 0.5, "RIDGE": -self.want["RIDGE"] * 2.0}
        cell = {"labels": {b: {"d": {"value": d[b]}} for b in ("B2", "B1c")}, "reportOnly": {"headline": {"RIDGE": {"d": {"value": d["RIDGE"]}}}}}
        self.got = confirm25.g_spread(self.sf, {P: {"g": cell} for P in POSITIONS}, HELD)["QB"]

    def test_bound_and_sign(self):
        for b, n in (("B2", 2), ("B1c", 2), ("RIDGE", 3)):
            self.assertAlmostEqual(self.got[b]["bound"], self.want[b], places=12, msg=b)
            self.assertEqual(self.got[b]["n"], n, b)
        self.assertEqual({b: self.got[b]["signStable"] for b in self.got}, {"B2": True, "B1c": False, "RIDGE": True})


# ── T-C-13 ──────────────────────────────────────────────────────────────────────────────────────────────────
class TestVerdict(e25.Sentinels):
    """T-C-13. Fails if RIDGE reads as a gate or a limit is missing."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.clean = clean_run()

    def setUp(self):
        super().setUp()
        self.assertEqual(self.clean["rc"], 0, self.clean["err"][-800:])
        self.art, self.text = self.clean["art"], self.clean["verdict"]
        for P in POSITIONS:
            for c in CANDS:
                self.assertIsNotNone(self.art["season"][P][c]["ridge"]["d2025"]["value"], (P, c))        # Fact: RIDGE rows at all four positions

    @staticmethod
    def _section(text, head):
        a = text.index("\n## " + head)
        b = text.find("\n## ", a + 3)
        return text[a: b if b >= 0 else len(text)]

    def test_plain_words_first(self):
        self.assertEqual(self.text.index("\n## "), self.text.index("\n## In plain words"))
        first = self._section(self.text, "In plain words")
        self.assertIsNone(re.search(r"\d", first), first)
        for ready_rb in (False, True):
            art = copy.deepcopy(self.art)
            art["readiness"]["h"]["season"]["RB"]["ready"] = ready_rb
            art["readiness"]["h"]["season"]["WR"]["ready"] = ready_rb
            first = self._section(report_s2b2b.verdict(art), "In plain words")
            self.assertIsNone(re.search(r"\d", first), first)
            for c in CANDS:
                line = [ln for ln in first.splitlines() if report_s2b.NAMES[c] in ln]
                self.assertEqual(len(line), 1, c)
                for layer, word in (("season", "season layer: %s."), ("weekly", "(running backs and receivers only): %s.")):
                    yes = [P for P in POSITIONS if art["readiness"][c][layer][P]["ready"] is True]
                    self.assertIn(word % (", ".join(yes) or "none"), line[0], (c, layer))
        for P in POSITIONS:
            self.assertEqual(len([ln for ln in first.splitlines() if ln.startswith("- %s: " % P)]), 1, P)

    def test_season_rows(self):
        sec = self._section(self.text, "Season layer")
        header = [ln for ln in sec.splitlines() if ln.startswith("| pos |")][0]
        self.assertIn("d 2019–2024", header)
        self.assertIn("d 2025", header)
        for P in POSITIONS:
            for c in CANDS:
                for b in ("B2", "B1c"):
                    row = [ln for ln in sec.splitlines() if ln.startswith("| %s | %s | %s |" % (P, c.upper(), b))]
                    self.assertEqual(len(row), 1, (P, c, b))
                    x = self.art["season"][P][c]["bench"][b]
                    cells = [s.strip() for s in row[0].strip("|").split("|")]
                    self.assertEqual((cells[3], cells[5]), (report.fm(x["devD"]), report.fm(x["d2025"])), (P, c, b))
                    self.assertNotEqual(cells[3], cells[5], (P, c, b))
                    self.assertEqual("±" in row[0], c == "g", (P, c, b))

    def test_ridge_is_report_only(self):
        art = copy.deepcopy(self.art)
        art["discrepancies"] = ["RIDGE identity QB"]
        for text in (self.text, report_s2b2b.verdict(art)):
            lines = [ln for ln in text.splitlines() if "RIDGE" in ln]
            self.assertGreaterEqual(len([ln for ln in lines if ln.startswith("| RIDGE")]), 8)
            for ln in lines:
                self.assertIn("report-only", ln)

    def test_weekly_status(self):
        sec = self._section(self.text, "Weekly layer")
        for P in POSITIONS:
            for c in CANDS:
                for b in ("STD", "B1c"):
                    row = [ln for ln in sec.splitlines() if ln.startswith("| %s | %s | %s |" % (P, c.upper(), b))]
                    self.assertEqual(len(row), 1, (P, c, b))
                    cells = [s.strip() for s in row[0].strip("|").split("|")]
                    self.assertEqual(cells[3], "labelled" if P in ("RB", "WR") else "report-only", (P, c, b))
                    self.assertEqual("16.6%" in row[0], c == "g", (P, c, b))

    def test_every_limit(self):
        limits = report_s2b2b.stated_limits(rc.STATED_LIMITS[:-1])
        gone = (report_s2b.LIMITS[0], report_s2b.LIMITS[10])
        self.assertTrue(all(t in rc.STATED_LIMITS[:-1] for t in gone))                                             # Fact: both are in the earlier slices' limits
        self.assertEqual(len(limits), len(rc.STATED_LIMITS) - 1 - 2 + 6)
        self.assertEqual(self.art["statedLimits"], limits)
        for t in limits:
            self.assertIn("- " + t, self.text)
        for t in gone:                                                                                             # superseded: false on a run that has read 2025
            self.assertNotIn(t, self.text)
            self.assertNotIn(t, json.dumps(self.art["statedLimits"]))
        self.assertNotIn(rc.STATED_LIMITS[-1], self.text)
        for needle in ("0.05 / 0.95", "week-1 depth charts", "outcome-conditioned", "static 2026 capture", "RIDGE is report-only", "single 2025 draw", "16.6%"):
            self.assertIn(needle, self._section(self.text, "Stated limits"), needle)


# ── T-C-14 ──────────────────────────────────────────────────────────────────────────────────────────────────
class TestCopies25(e25.Sentinels):
    """T-C-14. Fails if a copy drifts."""
    RENAMES = {}                                                                   # none: the copied lines are verbatim

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.c = e25.build()
        cls.src = _original().splitlines()
        cls.clean = clean_run()

    def setUp(self):
        super().setUp()
        full = self.c["full"]
        with mock.patch.object(wd, "LAST_SEASON", L0):
            a, b = wd.trim(full, last=None), wd.trim(full, last=HELD)
        self.assertEqual((int(a.weeks["S"].max()), int(b.weeks["S"].max())), (L0, HELD))      # Fact

    def _contains(self, fn, first, last):
        body = _norm(inspect.getsource(fn))
        at, n = 0, 0
        for i in range(first, last + 1):
            line = _norm(self.src[i - 1])
            if not line:
                continue
            for old, new in self.RENAMES.items():
                line = line.replace(old, new)
            found = body.find(line, at)
            self.assertGreaterEqual(found, 0, (fn.__name__, i, line))
            at, n = found + len(line), n + 1
        self.assertGreater(n, 10)

    def test_preflight_holds_the_original_lines(self):
        self._contains(rc._preflight, 151, 195)

    def test_load_trim_holds_the_original_lines(self):
        self._contains(rc._load_trim, 201, 217)

    def test_ridge_rows(self):
        self.assertEqual(self.clean["rc"], 0, self.clean["err"][-800:])
        sf, season = self.clean["sf"], self.clean["res"].season
        for P in POSITIONS:
            for c in CANDS:
                n = len(confirm25.ridge_rows(sf[sf["position"] == P], c))
                self.assertEqual(n, season[P][c]["reportOnly"]["headline"]["RIDGE"]["n"], (P, c))


if __name__ == "__main__":
    unittest.main()
