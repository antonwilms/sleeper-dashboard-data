### Capturing & publishing a projection snapshot

**Primary path (D1b): `.github/workflows/daily-snapshot.yml`.** It builds and runs the app
headlessly (Playwright, `localStorage`-seeded — no manual browser step), reads the snapshot it
wrote to IndexedDB, and — only if the snapshot passes the commit gate (`lib/snapshot-capture.mjs`)
— registers, commits and pushes `snapshots/<date>.json`.

**Schedule: 06:47, 11:47 and 16:47 UTC.** GitHub can start a scheduled run many hours late, and the
capture names its file by the UTC date at capture start, so one evening run could leave a date empty.
06:47 is after Monday Night Football and the early ingest runs; the later two are retries that stop
at once when today's snapshot is already committed, and the first capture of a UTC day wins. The job
also takes `workflow_dispatch` for a manual re-run (Actions tab → "Daily projection snapshot
capture" → Run workflow). CR-22 (see the [cross-repo
index](../sleeper-dashboard/docs/cross-repo-registry.md)) covers this job.
The manual capture below is now the fallback for when the Action itself is broken.

**When the job fails its gate, read the rejection reason — do not just re-run it.** The job's
`Capture snapshot` step logs `::error::Snapshot rejected — <reason>` and exits non-zero; no
snapshot is written or committed (a rejected snapshot never enters the series unlabelled). Reasons
and what each means:

| Reason | What it means |
|---|---|
| `missing-record` | The app never wrote a record for today's UTC date — the console marker didn't fire, or IndexedDB read failed. Check the job's piped console log first. |
| `schema-version-below-3` | The app build being run predates D1a (schemaVersion < 3, no `inputStatus`). Check the `app_ref` input actually points at a build with D1a. |
| `college-not-loaded` | A college season failed to load and the gap is not excused: the data store holds that season (a failed fetch; a later slot retries), more than the newest season is missing, or nothing loaded at all. |
| `nfldraft-not-loaded` | No draft year has picks, or `targetSeason` has picks but is flagged not loaded. |
| `ktc-not-loaded` | The KTC loader didn't resolve with data this run — a real degraded capture, not a bug in the gate. |
| `nfldraft-target-year-missing` | `targetSeason`'s picks aren't in the data store. Excused January–April when last year's class is there; rejected from May (`nflverse-draft.yml` ingests on 1 May), or if last year's class is missing too. |
| `ktc-below-floor` | KTC's live scrape (the one input fetched from a third party inside the run, not the data store) came back thin — a blocked request, a changed page, or a genuine market-data outage. This is the gate most likely to fire on a CI runner. |
| `depthchart-below-floor` / `players-below-floor` | The roster/depth-chart load or the overall player set came back thin — investigate the app build/data store before re-running. |

A rejection almost always means re-running immediately will fail the same way (the inputs haven't
changed) — investigate first, then either fix and re-dispatch, or fall back to a manual capture
for today so the day isn't lost while the job is being fixed.

**A provenance warning is not a rejection.** An accepted capture may log
`::warning title=careerStats provenance::<date>: completed seasons not from the data store — <season> (<provenance>), …`.
The snapshot is still written and committed. The listed seasons were read from the live Sleeper
API (pre-D-76 classification) or by an unknown path. The daily job builds the app with
`VITE_DATA_STORE_URL` set to raw GitHub, a single-source base with no jsDelivr step and no
fallback (CR-29, Guard 1). So the cause is raw GitHub failing for those files on that run: an HTTP
error, timeout, parse error or network error. The snapshot is kept as captured;
whether the frozen prior should refuse such a snapshot is a backlog decision for before the 2027
kickoff. It does not cover the just-completed season between its last game and Sleeper's season
rollover (see `nonDataStoreSeasons` in `lib/snapshot-capture.mjs`).

**A college gap warning is not a rejection either.** When the only missing college season is
`targetSeason − 1` and the store has no file for it (nobody has loaded it yet), the capture is
accepted and logs
`::warning title=college data::<date>: college season(s) <year> not loaded — rookies are projected without them`.
The snapshot carries `inputStatus.college.loaded: false` with the year in `detail.years`. Load that
college season to clear it.

---

### Fallback: manual capture

Snapshots are born in the browser (the app computes projections in IndexedDB)
and published to this repo. Two manual actions remain — clicking **Export** in
the app and running one import command — because the snapshot only exists in
your browser until you export it. Everything else is automatic. Use this path
when the daily Action is broken, or to backfill/correct a specific date.

**0. One-time setup.** App on current `main`; `.env.local` has
`VITE_DATA_STORE_URL` set (so the career load is fast). `git pull` this repo.

**1. Capture (automatic).** Open the app, select your league, and wait until
career stats, KTC values, and projections have all finished loading. The app
writes today's snapshot to IndexedDB on its own — watch the console for
`[snapshot] wrote projection-snapshots/<date> (… bytes)`.
- It captures **once per UTC day** (skip-if-exists). To force a re-capture the
  same day, delete the `projection-snapshots/<date>` key in DevTools →
  Application → IndexedDB → `sleeper-dashboard` → `cache`, then reload.
- (Optional) verify it's v3: that record's `data.schemaVersion === 3` with a
  populated `scoringSettings`, numeric `targetSeason`, and an `inputStatus`
  block. The manual path registers the shape as-is — it does **not** run the
  Action's commit gate, so a manually-imported snapshot with a degraded
  `inputStatus` still lands; check it yourself before importing if that matters.

**2. Export (manual — one click).** Click **"Export data"** (bottom of the
panel). A `sleeper-dashboard-export-<date>.zip` lands in `~/Downloads`. The ZIP
contains every snapshot still in your browser, plus the full data store — this
is expected.

**3. Import (manual — one command).** In this repo:
```sh
npm run import:snapshot
```
It picks the newest export ZIP in `~/Downloads`, imports **every**
`snapshots/<date>.json` not yet committed (one commit), updates `manifest.json`,
and pushes. Already-present dates are skipped; re-running is a no-op.

**Manual fallback** (if the import command ever errors): extract the specific
file and use the register path directly —
```sh
unzip -o -j ~/Downloads/sleeper-dashboard-export-<date>.zip snapshots/<date>.json -d snapshots/
node bin/update.mjs snapshots
git add snapshots/<date>.json manifest.json && git commit -m "snapshot: <date>" && git push
```

**What's automatic vs manual:** capture (automatic), registration + manifest +
commit + push (automatic, inside `import:snapshot`). Manual: the **Export
click** (irreducible — the snapshot lives only in your browser) and **running
`npm run import:snapshot`**.
