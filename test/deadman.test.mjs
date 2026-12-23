/**
 * test/deadman.test.mjs — Unit tests for the cron dead-man detector
 * (extractCrons / listScheduledWorkflows / cronCadence / evaluateWorkflow /
 * runDeadman / fileCaptureIssues / missingSnapshotDates / fileSnapshotGapIssues). No network — fetchImpl / now are injected.
 *
 * Run with: node --test  (or npm test)
 */

import { test } from 'node:test';
import assert   from 'node:assert/strict';
import fs       from 'node:fs';
import os       from 'node:os';
import path     from 'node:path';

import {
  extractCrons,
  listScheduledWorkflows,
  cronCadence,
  evaluateWorkflow,
  runDeadman,
  fileCaptureIssues,
  captureIssueTitle,
  missingSnapshotDates,
  fileSnapshotGapIssues,
  snapshotGapIssueTitle,
  CAPTURE_ONLY_WORKFLOWS,
  SELF_WORKFLOW_FILE,
} from '../scripts/check-crons.mjs';

// ─── extractCrons ────────────────────────────────────────────────────────────

test('extractCrons: quoted single cron (weekly-ktc.yml-style)', () => {
  const yaml = `
on:
  schedule:
    - cron: "17 13 * * 1"
  workflow_dispatch: {}
`;
  assert.deepEqual(extractCrons(yaml), ['17 13 * * 1']);
});

test('extractCrons: multiple quoted crons in one workflow', () => {
  const yaml = `
on:
  schedule:
    - cron: "17 13 * * 1"
    - cron: '19 5 * * *'
`;
  assert.deepEqual(extractCrons(yaml), ['17 13 * * 1', '19 5 * * *']);
});

test('extractCrons: no cron (smoke-test.yml-style, pull_request only)', () => {
  const yaml = `
on:
  pull_request:
    paths:
      - "bin/**"
`;
  assert.deepEqual(extractCrons(yaml), []);
});

test('extractCrons: unquoted cron line is captured, not dropped', () => {
  const yaml = `
on:
  schedule:
    - cron: 19 5 * * *
  workflow_dispatch: {}
`;
  assert.deepEqual(extractCrons(yaml), ['19 5 * * *']);
});

test('extractCrons: unparseable cron value is still extracted verbatim (never silently dropped)', () => {
  const yaml = `
on:
  schedule:
    - cron: not-a-cron
`;
  assert.deepEqual(extractCrons(yaml), ['not-a-cron']);
});

// ─── cronCadence ─────────────────────────────────────────────────────────────

test('cronCadence: real cron strings from the current workflow set classify correctly', () => {
  const cases = [
    ['0 12 1 5 *', 'yearly', 368],   // nflverse-draft.yml
    ['29 13 * * 3', 'weekly', 8],    // nflverse-playerids.yml
    ['47 13 * * 6', 'weekly', 8],    // nflverse-playerstats.yml (advstats + gamelogs, single-fetch)
    ['35 13 * * 5', 'weekly', 8],    // nflverse-schedule.yml
    ['53 13 * * 0', 'weekly', 8],    // nflverse-teamcontext.yml
    ['23 13 * * 2', 'weekly', 8],    // weekly-nflverse-roster.yml
    ['11 14 * * 6', 'weekly', 8],    // weekly-playerstate.yml
    ['17 13 * * 1', 'weekly', 8],    // weekly-ktc.yml
    ['13 6 * * 1,2,5', 'weekly', 8], // nfl-season-totals.yml (Fri/Mon/Tue)
    ['47 10 * * 2', 'weekly', 8],    // nflverse-playerstats.yml (Tuesday run)
  ];
  let weeklyCount = 0;
  let yearlyCount = 0;
  for (const [expr, kind, maxAgeDays] of cases) {
    const result = cronCadence(expr);
    assert.equal(result.kind, kind, expr);
    assert.equal(result.maxAgeDays, maxAgeDays, expr);
    if (kind === 'weekly') weeklyCount++;
    if (kind === 'yearly') yearlyCount++;
  }
  assert.equal(weeklyCount, 9);
  assert.equal(yearlyCount, 1);
});

test('cronCadence: daily and monthly', () => {
  assert.deepEqual(cronCadence('19 5 * * *'), { kind: 'daily', maxAgeDays: 2 });
  assert.deepEqual(cronCadence('0 3 15 * *'), { kind: 'monthly', maxAgeDays: 33 });
});

test('cronCadence: malformed input throws', () => {
  assert.throws(() => cronCadence('not a cron'));
  assert.throws(() => cronCadence('0 3 15 *'));
});

// ─── evaluateWorkflow ────────────────────────────────────────────────────────

const now = new Date('2026-07-19T00:00:00Z');
const daysAgo = (n) => new Date(now.getTime() - n * 24 * 60 * 60 * 1000).toISOString();

function local(overrides = {}) {
  return { file: 'weekly-ktc.yml', path: '.github/workflows/weekly-ktc.yml', crons: ['17 13 * * 1'], ...overrides };
}

test('evaluateWorkflow: ok (run 2 days old, success, weekly)', () => {
  const r = evaluateWorkflow({
    local: local(),
    apiWorkflow: { state: 'active', created_at: daysAgo(400) },
    latestRun: { created_at: daysAgo(2), conclusion: 'success' },
    now,
  });
  assert.equal(r.status, 'ok');
});

test('evaluateWorkflow: stale (run 9 days old, success, weekly)', () => {
  const r = evaluateWorkflow({
    local: local(),
    apiWorkflow: { state: 'active', created_at: daysAgo(400) },
    latestRun: { created_at: daysAgo(9), conclusion: 'success' },
    now,
  });
  assert.equal(r.status, 'stale');
});

test('evaluateWorkflow: failed (run 1 day old, conclusion failure)', () => {
  const r = evaluateWorkflow({
    local: local(),
    apiWorkflow: { state: 'active', created_at: daysAgo(400) },
    latestRun: { created_at: daysAgo(1), conclusion: 'failure' },
    now,
  });
  assert.equal(r.status, 'failed');
});

test('evaluateWorkflow: in-progress (latest run conclusion null)', () => {
  const r = evaluateWorkflow({
    local: local(),
    apiWorkflow: { state: 'active', created_at: daysAgo(400) },
    latestRun: { created_at: daysAgo(1), conclusion: null },
    now,
  });
  assert.equal(r.status, 'ok');
});

test('evaluateWorkflow: disabled (API state disabled_inactivity)', () => {
  const r = evaluateWorkflow({
    local: local(),
    apiWorkflow: { state: 'disabled_inactivity', created_at: daysAgo(400) },
    latestRun: { created_at: daysAgo(1), conclusion: 'success' },
    now,
  });
  assert.equal(r.status, 'disabled');
});

test('evaluateWorkflow: unregistered (no matching API workflow)', () => {
  const r = evaluateWorkflow({ local: local(), apiWorkflow: null, latestRun: null, now });
  assert.equal(r.status, 'unregistered');
});

test('evaluateWorkflow: bootstrap (no runs, API created_at 1 day ago, weekly)', () => {
  const r = evaluateWorkflow({
    local: local(),
    apiWorkflow: { state: 'active', created_at: daysAgo(1) },
    latestRun: null,
    now,
  });
  assert.equal(r.status, 'ok-bootstrap');
});

test('evaluateWorkflow: never-ran (no runs, API created_at 30 days ago, weekly)', () => {
  const r = evaluateWorkflow({
    local: local(),
    apiWorkflow: { state: 'active', created_at: daysAgo(30) },
    latestRun: null,
    now,
  });
  assert.equal(r.status, 'missing-run');
});

test('evaluateWorkflow: malformed-cron surfaces as a loud finding, not a crash', () => {
  const r = evaluateWorkflow({
    local: local({ crons: ['not-a-cron'] }),
    apiWorkflow: { state: 'active', created_at: daysAgo(400) },
    latestRun: { created_at: daysAgo(1), conclusion: 'success' },
    now,
  });
  assert.equal(r.status, 'malformed-cron');
  assert.match(r.detail, /not-a-cron/);
});

test('evaluateWorkflow: self-workflow exemption — failure conclusion on cron-deadman.yml is not a "failed" status', () => {
  const r = evaluateWorkflow({
    local: local({ file: SELF_WORKFLOW_FILE, path: `.github/workflows/${SELF_WORKFLOW_FILE}`, crons: ['19 5 * * *'] }),
    apiWorkflow: { state: 'active', created_at: daysAgo(400) },
    latestRun: { created_at: daysAgo(1), conclusion: 'failure' },
    now,
  });
  assert.equal(r.status, 'ok');
});

test('evaluateWorkflow: self-workflow is still caught if genuinely stale', () => {
  const r = evaluateWorkflow({
    local: local({ file: SELF_WORKFLOW_FILE, path: `.github/workflows/${SELF_WORKFLOW_FILE}`, crons: ['19 5 * * *'] }),
    apiWorkflow: { state: 'active', created_at: daysAgo(400) },
    latestRun: { created_at: daysAgo(5), conclusion: 'failure' },
    now,
  });
  assert.equal(r.status, 'stale');
});

// ─── listScheduledWorkflows (self-coverage) ─────────────────────────────────

test('self-coverage: listScheduledWorkflows finds the detector itself + >=9 others in the real repo dir', () => {
  const scheduled = listScheduledWorkflows('.github/workflows');
  const files = scheduled.map((s) => s.file);
  assert.ok(files.includes(SELF_WORKFLOW_FILE), 'expected cron-deadman.yml to be self-discovered');
  assert.ok(scheduled.length >= 9, `expected >=9 scheduled workflows, got ${scheduled.length}`);
});

// ─── runDeadman (end-to-end, injected fetch) ────────────────────────────────

test('runDeadman: end-to-end over the real workflow set, one designated stale', async (t) => {
  const local = listScheduledWorkflows();
  const staleFile = 'weekly-ktc.yml';
  assert.ok(local.some((w) => w.file === staleFile));

  const fetchImpl = async (url) => {
    if (url.includes('/actions/workflows?')) {
      const workflows = local.map((wf, i) => ({
        id: i + 1,
        path: wf.path,
        state: 'active',
        created_at: daysAgo(500),
      }));
      return { json: async () => ({ workflows }) };
    }
    const match = /\/actions\/workflows\/(\d+)\/runs/.exec(url);
    const wf = local[Number(match[1]) - 1];
    const createdAt = wf.file === staleFile ? daysAgo(20) : daysAgo(1);
    return { json: async () => ({ workflow_runs: [{ created_at: createdAt, conclusion: 'success' }] }) };
  };

  const summaryPath = path.join(os.tmpdir(), `deadman-summary-${process.pid}.md`);
  fs.writeFileSync(summaryPath, '');
  process.env.GITHUB_STEP_SUMMARY = summaryPath;
  t.after(() => {
    delete process.env.GITHUB_STEP_SUMMARY;
    fs.rmSync(summaryPath, { force: true });
  });

  const { results, failures } = await runDeadman({
    repoFullName: 'antonwilms/sleeper-dashboard-data',
    token: 'test-token',
    now,
    fetchImpl,
  });

  assert.equal(results.length, local.length);
  assert.equal(failures.length, 1);
  assert.equal(failures[0].file, staleFile);

  const summary = fs.readFileSync(summaryPath, 'utf8');
  assert.match(summary, new RegExp(staleFile));
  assert.match(summary, /cron-deadman\.yml/);
});

// ─── fileCaptureIssues (capture-only misses open a GitHub issue) ─────────────

/** Records every call; `openIssues` is the GET response, `postOk` the POST status. */
function issuesFetch({ openIssues = [], postOk = true } = {}) {
  const calls = [];
  const fetchImpl = async (url, init = {}) => {
    calls.push({ url, method: init.method ?? 'GET', body: init.body ? JSON.parse(init.body) : null });
    if ((init.method ?? 'GET') === 'GET') return { ok: true, status: 200, json: async () => openIssues };
    return { ok: postOk, status: postOk ? 201 : 403, json: async () => ({}) };
  };
  return { calls, fetchImpl };
}

const ktcFailure = {
  file: 'weekly-ktc.yml',
  status: 'failed',
  detail: 'Latest run conclusion is "failure"',
  latestRun: { created_at: '2026-10-05T21:06:19Z', conclusion: 'failure', html_url: 'https://github.com/o/r/actions/runs/37373816902' },
};
const depthFailure = { file: 'nflverse-depth.yml', status: 'failed', detail: 'x', latestRun: null };

test('fileCaptureIssues: weekly-ktc.yml is the capture-only set (the real workflow file exists)', () => {
  assert.deepEqual([...CAPTURE_ONLY_WORKFLOWS], ['weekly-ktc.yml']);
  const files = listScheduledWorkflows().map((w) => w.file);
  for (const f of CAPTURE_ONLY_WORKFLOWS) assert.ok(files.includes(f), `${f} is not a scheduled workflow`);
});

test('fileCaptureIssues: a failed capture-only workflow opens one issue naming the run', async () => {
  const { calls, fetchImpl } = issuesFetch();
  const r = await fileCaptureIssues({ failures: [ktcFailure, depthFailure], repoFullName: 'o/r', token: 't', fetchImpl });
  assert.deepEqual(r, { opened: ['weekly-ktc.yml'], alreadyOpen: [] });
  const posts = calls.filter((c) => c.method === 'POST');
  assert.equal(posts.length, 1);
  assert.equal(posts[0].url, 'https://api.github.com/repos/o/r/issues');
  assert.equal(posts[0].body.title, captureIssueTitle('weekly-ktc.yml'));
  assert.match(posts[0].body.body, /actions\/runs\/37373816902/);
  assert.match(posts[0].body.body, /failed/);
});

test('fileCaptureIssues: an open issue with the same title suppresses a duplicate', async () => {
  const { calls, fetchImpl } = issuesFetch({ openIssues: [{ title: 'Capture missed: weekly-ktc.yml' }] });
  const r = await fileCaptureIssues({ failures: [ktcFailure], repoFullName: 'o/r', token: 't', fetchImpl });
  assert.deepEqual(r, { opened: [], alreadyOpen: ['weekly-ktc.yml'] });
  assert.equal(calls.filter((c) => c.method === 'POST').length, 0);
});

test('fileCaptureIssues: non-capture failures make no API call at all', async () => {
  const { calls, fetchImpl } = issuesFetch();
  const r = await fileCaptureIssues({ failures: [depthFailure], repoFullName: 'o/r', token: 't', fetchImpl });
  assert.deepEqual(r, { opened: [], alreadyOpen: [] });
  assert.equal(calls.length, 0);
});

test('fileCaptureIssues: a stale (never-ran) capture-only workflow also opens an issue', async () => {
  const { fetchImpl } = issuesFetch();
  const stale = { file: 'weekly-ktc.yml', status: 'stale', detail: 'Latest run is 9d old (max 8d)', latestRun: null };
  const r = await fileCaptureIssues({ failures: [stale], repoFullName: 'o/r', token: 't', fetchImpl });
  assert.deepEqual(r.opened, ['weekly-ktc.yml']);
});

test('fileCaptureIssues: a refused POST throws (a broken alarm is loud)', async () => {
  const { fetchImpl } = issuesFetch({ postOk: false });
  await assert.rejects(
    () => fileCaptureIssues({ failures: [ktcFailure], repoFullName: 'o/r', token: 't', fetchImpl }),
    /HTTP 403/
  );
});

// ─── Missed snapshot dates ──────────────────────────────────────────────────

/** A manifest.files fixture with a snapshot on every date from..to except `gaps`. */
function snapshotFiles(from, to, gaps = []) {
  const files = { 'nfl/season-totals/2025.json': {} };
  for (let t = Date.parse(from); t <= Date.parse(to); t += 86400000) {
    const date = new Date(t).toISOString().slice(0, 10);
    if (!gaps.includes(date)) files[`snapshots/${date}.json`] = {};
  }
  return files;
}

test('MS-1: a gap older than the newest checked date is reported', () => {
  const files = snapshotFiles('2026-11-20', '2026-12-09', ['2026-12-07']);
  assert.deepEqual(missingSnapshotDates({ files, now: new Date('2026-12-10T05:19Z') }), ['2026-12-07']);
});

test('MS-2: the day that just ended is judged only after an hour', () => {
  const files = snapshotFiles('2026-11-20', '2026-12-06');
  assert.deepEqual(missingSnapshotDates({ files, now: new Date('2026-12-08T00:30Z') }), []);
  assert.deepEqual(missingSnapshotDates({ files, now: new Date('2026-12-08T01:00Z') }), ['2026-12-07']);
});

test('MS-3: seven dates are checked and an older gap is ignored', () => {
  const now = new Date('2026-12-10T05:19Z'); // newest checked: 12-09, oldest: 12-03
  const empty = { 'snapshots/2026-01-01.json': {} };
  assert.equal(missingSnapshotDates({ files: empty, now }).length, 7);
  const files = snapshotFiles('2026-11-20', '2026-12-09', ['2026-12-02']);
  assert.deepEqual(missingSnapshotDates({ files, now }), []);
});

test('MS-4: a broken manifest throws instead of reporting gaps', () => {
  const now = new Date('2026-12-10T05:19Z');
  assert.throws(() => missingSnapshotDates({ files: null, now }), /not an object/);
  assert.throws(() => missingSnapshotDates({ files: { 'ktc/x.json': {} }, now }), /no snapshots/);
});

/** An issues API that honours `state`; `existing` is a list of { title, state }. */
function gapFetch({ existing = [], postOk = true } = {}) {
  const calls = [];
  const fetchImpl = async (url, init = {}) => {
    const method = init.method ?? 'GET';
    calls.push({ url, method, body: init.body ? JSON.parse(init.body) : null });
    if (method === 'GET') {
      const state = new URL(url).searchParams.get('state');
      return { ok: true, status: 200, json: async () => existing.filter((i) => state === 'all' || i.state === state) };
    }
    return { ok: postOk, status: postOk ? 201 : 403, json: async () => ({}) };
  };
  return { calls, fetchImpl };
}

test('MS-5: one issue per new date; a date with a closed issue is not reopened', async () => {
  const { calls, fetchImpl } = gapFetch({
    existing: [{ title: snapshotGapIssueTitle('2026-12-07'), state: 'closed' }],
  });
  const r = await fileSnapshotGapIssues({
    missing: ['2026-12-07', '2026-12-08'], repoFullName: 'o/r', token: 't', fetchImpl,
  });
  assert.deepEqual(r, { opened: ['2026-12-08'], alreadyFiled: ['2026-12-07'] });
  assert.match(calls[0].url, /[?&]state=all(&|$)/);
  const posts = calls.filter((c) => c.method === 'POST');
  assert.equal(posts.length, 1);
  assert.equal(posts[0].body.title, snapshotGapIssueTitle('2026-12-08'));
  assert.match(posts[0].body.body, /snapshots\/2026-12-08\.json/);
});

test('MS-6: no gap makes no API call; a refused POST rejects with the status', async () => {
  const quiet = gapFetch();
  const r = await fileSnapshotGapIssues({ missing: [], repoFullName: 'o/r', token: 't', fetchImpl: quiet.fetchImpl });
  assert.deepEqual(r, { opened: [], alreadyFiled: [] });
  assert.equal(quiet.calls.length, 0);

  const { fetchImpl } = gapFetch({ postOk: false });
  await assert.rejects(
    () => fileSnapshotGapIssues({ missing: ['2026-12-07'], repoFullName: 'o/r', token: 't', fetchImpl }),
    /HTTP 403/
  );
});

test('MS-7: cron-deadman.yml checks out manifest.json', () => {
  const yaml = fs.readFileSync(new URL('../.github/workflows/cron-deadman.yml', import.meta.url), 'utf8');
  const block = /sparse-checkout: \|\n((?: {12}.*\n)+)/.exec(yaml)[1];
  assert.ok(block.split('\n').map((l) => l.trim()).includes('manifest.json'));
});
