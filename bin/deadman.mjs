#!/usr/bin/env node
/**
 * bin/deadman.mjs — Cron dead-man detector CLI.
 *
 * Checks every scheduled workflow in .github/workflows/*.yml against Actions
 * API run evidence and reports missed/failed/disabled captures. A finding on a
 * capture-only workflow (CAPTURE_ONLY_WORKFLOWS) also opens a GitHub issue, as does a
 * date in the last SNAPSHOT_GAP_LOOKBACK_DAYS with no projection snapshot in manifest.json —
 * locally too, since the token is real. Exits 1 on a workflow finding or a newly opened
 * snapshot issue; an already-filed gap does not keep it red.
 *
 * Local use:
 *   GITHUB_REPOSITORY=antonwilms/sleeper-dashboard-data GITHUB_TOKEN=$(gh auth token) node bin/deadman.mjs
 *
 * No flags.
 */

import {
  runDeadman,
  fileCaptureIssues,
  missingSnapshotDates,
  fileSnapshotGapIssues,
  SNAPSHOT_GAP_LOOKBACK_DAYS,
} from '../scripts/check-crons.mjs';
import { readManifest } from '../lib/manifest.mjs';

const repoFullName = process.env.GITHUB_REPOSITORY;
const token = process.env.GITHUB_TOKEN;

if (!repoFullName || !token) {
  console.error('GITHUB_REPOSITORY and GITHUB_TOKEN must both be set.');
  console.error(
    'Local use: GITHUB_REPOSITORY=owner/repo GITHUB_TOKEN=$(gh auth token) node bin/deadman.mjs'
  );
  process.exit(1);
}

const { failures } = await runDeadman({ repoFullName, token });
await fileCaptureIssues({ failures, repoFullName, token });
const { files } = readManifest();
const missing = missingSnapshotDates({ files, now: new Date() });
const { opened } = await fileSnapshotGapIssues({ missing, repoFullName, token });
console.log(
  missing.length
    ? `Snapshot dates missing: ${missing.join(', ')}`
    : `Snapshot dates: last ${SNAPSHOT_GAP_LOOKBACK_DAYS} complete`
);
process.exit(failures.length || opened.length ? 1 : 0);
