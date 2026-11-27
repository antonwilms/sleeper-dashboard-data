"""LP-2b-2b (§10): the artifact assembly and the verdict markdown of the one-shot 2025 confirmation. Plain words come first and carry no number; every RIDGE
line says report-only; RIDGE never enters readiness. The stated limits of the earlier slices come in as an argument — this module never imports
`run_confirm` (§4)."""
import lp.confirm25 as confirm25
import lp.evaluate_w as evaluate_w
import lp.report as report
import lp.report_s2b as report_s2b

POSITIONS = confirm25.POSITIONS
CANDS = confirm25.CANDS
SEASON_BENCH = confirm25.SEASON_BENCH
WEEKLY_BENCH = confirm25.WEEKLY_BENCH
NAMES = report_s2b.NAMES
BENCH_WORDS = {"B2": "the two-year average", "B1c": "the recalibrated current model"}
G_WEEKLY_NOTE = "G limit: weekly forecasts vary up to 16.6% (season-forecast variation)"
GATE_NOTE = "printed, not the readiness decision"
WEEKLY_GATE_NOTE = "expected to fail by construction"
NEW_LIMITS = [
    confirm25.SPREAD_DERIVATION,
    "LP-1a F3: 2025 week-1 depth charts were stamped after week 1's games, which favours the weekly B1c benchmark on 2025.",
    "B1c is outcome-conditioned.",
    "Positions are a static 2026 capture.",
    "RIDGE is report-only.",
    "One fold of one season (a single 2025 draw).",
]


SUPERSEDED = (report_s2b.LIMITS[0], report_s2b.LIMITS[10])        # "2025 is held, so no label is final…"; "The tables (…) come in LP-2b-1c."


def stated_limits(base):
    """§10.2: the earlier slices' limits (`base`) less the two this run supersedes (2025 is no longer held; the tables are not this slice's), then this slice's."""
    for t in SUPERSEDED:
        assert t in base, "a superseded limit is not in the earlier slices' limits: %s" % t
    return [t for t in base if t not in SUPERSEDED] + NEW_LIMITS


# ── §10.1 the artifact ──────────────────────────────────────────────────────────────────────────────────────
def assemble(header, dev_s, dev_w, season, weekly, ridge, identity, spread, ready):
    """`header`: slice, date, preregHash, held, marker, discrepancies and the run's own records. `dev_s` / `dev_w`: the two development results. `season` /
    `weekly`: this run's evaluations. `ridge`, `identity`, `spread`, `ready`: `lp/confirm25`'s products."""
    s_out = {"folds": season["folds"]}
    for P in POSITIONS:
        s_out[P] = {}
        for c in CANDS:
            cell = {"bench": {}}
            for b in SEASON_BENCH:
                dev, run = dev_s[P][c]["labels"][b], season[P][c]["labels"][b]
                cell["bench"][b] = {"devLabel": dev["label"], "devD": dev["d"], "devDByFold": dev.get("dByFold"), "d2025": run["d"], "n": run["n"], "pct": run["pct"],
                                    "confirmed": ready["readiness"][c]["season"][P]["bench"][b]["confirmed"]}
            dr, rr = dev_s[P][c]["reportOnly"]["headline"]["RIDGE"], ridge[P][c]
            cell["ridge"] = {"reportOnly": True, "devD": dr["d"], "devDByFold": dr.get("dByFold"), "d2025": {"value": rr["d"], "ci": rr["ci"]}, "benchMae2025": rr["benchMae"],
                             "n": rr["n"], "identityPass": identity[P]}
            if c == "g":
                cell["gSpread"] = spread[P]
            s_out[P][c] = cell
    w_out = {}
    for c in CANDS:
        w_out[c] = {}
        for P in POSITIONS:
            cell = {"status": "labelled" if P in evaluate_w.LABELLED else "report-only", "bench": {}}
            for b in WEEKLY_BENCH:
                dev = dev_w[c].get(P, {}).get(b, {})
                run = weekly[c].get(P, {}).get(b, {})
                cell["bench"][b] = {"devLabel": dev.get("label"), "devD": dev.get("d"), "d2025": run.get("d"), "n": run.get("n"),
                                    "confirmed": ready["readiness"][c]["weekly"][P]["bench"][b]["confirmed"]}
            w_out[c][P] = cell
    return {**header, "season": s_out, "weekly": w_out, "readiness": ready["readiness"], "gates": ready["gates"], "readinessFlags": ready["flags"]}


# ── §10.2 the verdict ───────────────────────────────────────────────────────────────────────────────────────
def _num(v):
    return "—" if v is None else "%.2f" % v


def _ready_list(agg, c, layer):
    out = [P for P in POSITIONS if agg["readiness"][c][layer][P]["ready"] is True]
    return ", ".join(out) if out else "none"


def _held_words(agg, P):
    """One sentence: did each candidate's earlier season-layer wins at P hold on the held season? No number."""
    parts = []
    for c in CANDS:
        bench = agg["season"][P][c]["bench"]
        wins = [b for b in SEASON_BENCH if bench[b]["devLabel"] == "beats"]
        lost = [b for b in wins if bench[b]["confirmed"] != "beats"]
        who = c.upper()
        if not wins:
            parts.append("%s had no earlier win to confirm" % who)
        elif not lost:
            parts.append("%s's earlier win%s over %s held up" % (who, "s" if len(wins) > 1 else "", " and ".join(BENCH_WORDS[b] for b in wins)))
        else:
            parts.append("%s's earlier win%s over %s did not hold up" % (who, "s" if len(lost) > 1 else "", " and ".join(BENCH_WORDS[b] for b in lost)))
    return "- %s: on the held-back season, %s." % (P, "; ".join(parts))


def _plain(agg):
    L = ["## In plain words", "",
         "H and G were scored once on the held-back season. A position is ready to shadow in the off-season batch only when the candidate clearly beat both "
         "benchmarks on the development seasons and was also better than both on the held-back season.", ""]
    for c in CANDS:
        L.append("- **%s**: ready to shadow, season layer: %s. Weekly layer (running backs and receivers only): %s." % (
            NAMES[c], _ready_list(agg, c, "season"), _ready_list(agg, c, "weekly")))
    L += ["", "Did the earlier results hold up (season layer)?", ""]
    L += [_held_words(agg, P) for P in POSITIONS]
    if agg["discrepancies"]:
        L += ["", "**A consistency check of this run failed (see Discrepancies): the results are kept and this is a stop for Anton.**"]
    return L


def _season(agg):
    rows = []
    for P in POSITIONS:
        for c in CANDS:
            for b in SEASON_BENCH:
                x = agg["season"][P][c]["bench"][b]
                confirmed = "no earlier win" if x["devLabel"] != "beats" else ("confirmed" if x["confirmed"] == "beats" else "not confirmed")
                spread = "—"
                if c == "g":
                    sp = agg["season"][P][c]["gSpread"][b]
                    spread = "± %s (sign stable: %s)" % (_num(sp["bound"]), "yes" if sp["signStable"] else "no")
                rows.append([P, c.upper(), b, report.fm(x["devD"]), x["devLabel"], report.fm(x["d2025"]), x["n"], x["confirmed"], confirmed, spread])
    return (["## Season layer: 2019–2024 beside 2025", "",
             "d = candidate minus benchmark mean absolute error on headline rows (negative is better), with its 95% interval.", ""]
            + report.table(["pos", "cand", "bench", "d 2019–2024", "label 2019–2024", "d 2025", "n 2025", "label after 2025", "confirmed?", "G spread on d 2025"], rows))


def _ridge(agg):
    rows = []
    for P in POSITIONS:
        for c in CANDS:
            r = agg["season"][P][c]["ridge"]
            by = ", ".join("%s %s" % (T, _num(v)) for T, v in (r["devDByFold"] or {}).items()) or "—"
            spread = "—"
            if c == "g":
                sp = agg["season"][P][c]["gSpread"]["RIDGE"]
                spread = "± %s (sign stable: %s)" % (_num(sp["bound"]), "yes" if sp["signStable"] else "no")
            rows.append(["RIDGE (report-only)", P, c.upper(), report.fm(r["devD"]), by, report.fm(r["d2025"]), r["n"], "pass" if r["identityPass"] else "FAIL", spread])
    return (["## vs RIDGE (report-only, never in readiness)", "",
             "RIDGE is report-only: it is printed beside H and G and never enters readiness or a gate. The identity column checks that RIDGE's own error on 2025 equals "
             "the value LP-1a published.", ""]
            + report.table(["comparison (report-only)", "pos", "cand", "d 2019–2024", "d by season 2019–2024", "d 2025", "n 2025", "identity", "G spread on d 2025"], rows))


def _weekly(agg):
    rows = []
    for P in POSITIONS:
        for c in CANDS:
            cell = agg["weekly"][c][P]
            for b in WEEKLY_BENCH:
                x = cell["bench"][b]
                rows.append([P, c.upper(), b, cell["status"], report.fm(x["devD"]), x["devLabel"], report.fm(x["d2025"]), x["n"], x["confirmed"],
                             G_WEEKLY_NOTE if c == "g" else "—"])
    return (["## Weekly layer (conditional points): 2019–2024 beside 2025", "", "RB and WR are labelled; QB and TE are report-only (Anton, 2026-11-16).", ""]
            + report.table(["pos", "cand", "bench", "status", "d 2019–2024", "label 2019–2024", "d 2025", "n 2025", "label after 2025", "note"], rows))


def _readiness(agg):
    L = ["## Readiness (Anton, 2026-11-19)", ""]
    for c in CANDS:
        for layer in ("season", "weekly"):
            cells = []
            for P in POSITIONS:
                v = agg["readiness"][c][layer][P]["ready"]
                cells.append("%s %s" % (P, "report-only" if v is None else ("ready" if v else "not ready")))
            L.append("- %s, %s layer: %s." % (c.upper(), layer, ", ".join(cells)))
    if agg["readinessFlags"]:
        L += ["", "Flags: %s." % "; ".join(agg["readinessFlags"])]
    L += ["", "LP-1a §8 gates on the confirmed labels (%s):" % GATE_NOTE, ""]
    for c in CANDS:
        L.append("- %s: season gate (3 of 4) %s; weekly gate (3 of 4) %s, %s." % (
            c.upper(), "passes" if agg["gates"][c]["season"] else "fails", "passes" if agg["gates"][c]["weekly"] else "fails", WEEKLY_GATE_NOTE))
    return L


def verdict(agg):
    """The verdict markdown from the artifact (`agg` as written, after JSON)."""
    disc = ["## Discrepancies", ""]
    disc += ["- %s%s" % (d, " (report-only comparison)" if "RIDGE" in d else "") for d in agg["discrepancies"]] or ["None."]
    limits = ["## Stated limits", ""] + ["- " + t for t in agg["statedLimits"]]
    prov = ["## Provenance", "", "- preregHash (LP-1a §8): %s" % agg["preregHash"], "- start marker commit: %s (file SHA-256 %s)" % (agg["marker"]["commit"], agg["marker"]["sha256"]),
            "- products SHA-256: season %s, weekly %s" % (agg["products"]["season"], agg["products"]["weekly"])]
    L = ["# LP-2b-2b: the one-shot 2025 confirmation of H and G (%s)" % agg["date"], ""]
    for block in (_plain(agg), _season(agg), _ridge(agg), _weekly(agg), _readiness(agg), disc, limits, prov):
        L += block + [""]
    return "\n".join(L)
