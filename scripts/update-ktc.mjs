/**
 * scripts/update-ktc.mjs — Weekly KTC dynasty value snapshot writer.
 *
 * Scrapes keeptradecut.com/dynasty-rankings (public, no auth) and writes
 * today's snapshot to ktc/snapshot-YYYY-MM-DD.json.
 *
 * Deduplication:
 *   - Compares normalized content hash of new snapshot vs the most recent
 *     existing snapshot file.
 *   - If identical: writes ktc/last-checked.json (so "ran, no change" is
 *     distinguishable from "didn't run") but does NOT write a new snapshot
 *     or touch the manifest. CI will see no changed data files → no commit.
 *   - If changed: writes the snapshot file and updates the manifest.
 *
 * Integrity guards (four checks):
 *   - Layer 1 (validateKtc, lib/validate.mjs): per-row + count validity. Hard-throws.
 *   - Layer 2 (ktcOrderingGuard, this file): Spearman rank correlation vs the last
 *     good snapshot, keyed on name. Recalibration preserves ordering (ρ≥0.998);
 *     breakage collapses it (ρ≤0.66). Below KTC_ORDERING_THRESHOLD the snapshot is
 *     QUARANTINED to ktc/quarantine/ (not committed to ktc/, not registered in the
 *     manifest) and the run signals CI via setStepOutput — data is never lost to a
 *     false trip. See .claude/tasks/ktc-integrity-guard.md.
 *   - Landscape heuristic (checkKtcLandscape, lib/validate.mjs): ≥ 8 QBs in the top 50
 *     of the superflex board. Catches a wrong-format (1QB) or position-broken scrape;
 *     takes the same quarantine path as Layer 2 rather than throwing.
 *   - Row count (checkKtcCount, lib/validate.mjs): ≥ KTC_MIN_COUNT rows. Catches a scrape
 *     that lost a page; same quarantine path, so the week is not marked captured.
 *
 * Retries: weekly-ktc.yml also fires Tue/Wed. ktcWeekStep skips those runs once this
 * week (Monday 00:00 UTC onward) has a non-quarantined check in last-checked.json.
 *
 * @param {object} opts
 * @param {boolean} opts.dryRun  Fetch + validate but don't write files
 * @param {object} [opts.deps]   Test seam: override any of fetchSnapshot, readJson,
 *   writeJsonStable, listDir, setStepOutput, updateManifestEntry (defaults are the real ones)
 */

import { fetchKtcSnapshot } from '../lib/ktc.mjs';
import { readJson, writeJsonStable, listDir, setStepOutput, stableHash } from '../lib/io.mjs';
import { updateManifestEntry } from '../lib/manifest.mjs';
import { validateKtc, checkKtcCount, checkKtcLandscape, KTC_LANDSCAPE_TOP_N } from '../lib/validate.mjs';
import { pearson } from '../lib/grade.mjs';   // Spearman = Pearson on ranks; reused per CLAUDE.md nav map

function todayDateString() {
  return new Date().toISOString().slice(0, 10); // 'YYYY-MM-DD'
}

// Sort by name for stable hash regardless of fetch order
const byName = players => players.slice().sort((a, b) => a.name.localeCompare(b.name));
export const snapshotHash = players => stableHash(players, byName);

function findLastSnapshot(list = listDir) {
  const files = list('ktc')
    .filter(f => f.startsWith('snapshot-') && f.endsWith('.json'))
    .sort(); // lexicographic = chronological for YYYY-MM-DD names
  if (!files.length) return null;
  return files[files.length - 1]; // most recent
}

// Abort below this rank-order correlation. Calibrated empirically: legitimate
// recalibration sits at ρ ≥ 0.998; every breakage mode tested is ≤ 0.66 (see
// .claude/tasks/ktc-integrity-guard.md §1). 0.90 sits in the empty gap with ~0.10
// margin below real data and ~0.24 above the highest breakage.
export const KTC_ORDERING_THRESHOLD = 0.90;

// Below this many common players the correlation is not meaningful — skip (don't
// abort). Normal snapshot-to-snapshot overlap is ~490; a value-only selector break
// keeps names intact (names come from a different selector), so low overlap means
// genuine roster churn, not breakage. A name-selector break drops the count below
// 250 and is caught by Layer 1 instead.
export const KTC_MIN_OVERLAP = 100;

/** Average-rank transform with tie handling (ties → mean of their rank span). */
function rankTransform(values) {
  const order = values.map((v, i) => [v, i]).sort((a, b) => a[0] - b[0]);
  const ranks = new Array(values.length);
  let i = 0;
  while (i < order.length) {
    let j = i;
    while (j + 1 < order.length && order[j + 1][0] === order[i][0]) j++;
    const avg = (i + j) / 2 + 1;            // 1-based average rank
    for (let k = i; k <= j; k++) ranks[order[k][1]] = avg;
    i = j + 1;
  }
  return ranks;
}

/**
 * Spearman rank correlation between two snapshots, joined on player `name`
 * (intersection only). Returns { rho, n }. rho is null when undefined
 * (n < 2, or zero variance on either side — e.g. a constant-value break).
 *
 * @param {Array<{name,value}>} prevPlayers
 * @param {Array<{name,value}>} newPlayers
 * @returns {{ rho: number|null, n: number }}
 */
export function spearmanRho(prevPlayers, newPlayers) {
  const prevByName = new Map(prevPlayers.map(p => [p.name, p.value]));
  const xs = [], ys = [];
  for (const np of newPlayers) {
    if (prevByName.has(np.name)) { xs.push(prevByName.get(np.name)); ys.push(np.value); }
  }
  const n = xs.length;
  if (n < 2) return { rho: null, n };
  return { rho: pearson(rankTransform(xs), rankTransform(ys)), n };
}

/**
 * Aggregate breakage guard. Never throws — returns a verdict the caller acts on.
 *   { ok: true,  skipped: true, reason }      no prior / insufficient overlap
 *   { ok: true,  rho, n }                      ordering preserved
 *   { ok: false, rho, n, reason }              ordering collapsed → quarantine
 *
 * @param {Array|null} prevPlayers  last good snapshot, or null/[] if none
 * @param {Array}      newPlayers   freshly scraped snapshot
 * @param {object}     [opts]
 * @param {number}     [opts.threshold=KTC_ORDERING_THRESHOLD]
 */
export function ktcOrderingGuard(prevPlayers, newPlayers, { threshold = KTC_ORDERING_THRESHOLD } = {}) {
  if (!prevPlayers || prevPlayers.length === 0) {
    return { ok: true, skipped: true, reason: 'no prior snapshot' };
  }
  const { rho, n } = spearmanRho(prevPlayers, newPlayers);
  if (n < KTC_MIN_OVERLAP) {
    return { ok: true, skipped: true, reason: `only ${n} common players (< ${KTC_MIN_OVERLAP}) — roster churn, not breakage` };
  }
  if (rho === null) {
    return { ok: false, rho, n, reason: 'undefined rank correlation (zero variance) — likely constant-value selector break' };
  }
  if (rho < threshold) {
    return { ok: false, rho, n, reason: `Spearman ρ=${rho.toFixed(4)} < ${threshold} — ordering collapsed` };
  }
  return { ok: true, rho, n };
}

/** Monday 00:00 UTC of the week containing `now` (ISO weeks start Monday). */
export function weekStartUtc(now) {
  const d = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
  d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
  return d;
}

/**
 * True when last-checked.json records a capture this week that needs no retry: a new
 * snapshot or an identical-content check since Monday 00:00 UTC. A quarantined check
 * does not count (a retry may get a clean scrape); a crashed run writes nothing, so it
 * does not count either. Pure.
 *
 * @param {object|null} lastChecked  parsed ktc/last-checked.json
 * @param {Date} now
 */
export function ktcCapturedThisWeek(lastChecked, now) {
  if (!lastChecked || lastChecked.quarantined || !lastChecked.checkedAt) return false;
  const checkedAt = new Date(lastChecked.checkedAt);
  return !Number.isNaN(checkedAt.getTime()) && checkedAt >= weekStartUtc(now);
}

/**
 * Workflow pre-step for weekly-ktc.yml's scheduled runs: sets step output
 * `captured=true|false` so the Tue/Wed retry crons no-op once the week is captured.
 */
export function ktcWeekStep({ read = readJson, setOutput = setStepOutput, now = new Date() } = {}) {
  const lastChecked = read('ktc/last-checked.json');
  const captured = ktcCapturedThisWeek(lastChecked, now);
  setOutput('captured', String(captured));
  console.log(captured
    ? `[ktc] Already captured this week (last check ${lastChecked.checkedAt}) — skipping this run.`
    : `[ktc] No clean capture since ${weekStartUtc(now).toISOString().slice(0, 10)} (last check ${lastChecked?.checkedAt ?? 'none'}${lastChecked?.quarantined ? ', quarantined' : ''}) — capturing.`);
  return captured;
}

export async function updateKtc({ dryRun, deps = {} }) {
  const {
    fetchSnapshot = fetchKtcSnapshot, readJson: read = readJson,
    writeJsonStable: write = writeJsonStable, listDir: list = listDir,
    setStepOutput: setOutput = setStepOutput, updateManifestEntry: updateManifest = updateManifestEntry,
  } = deps;
  const today = todayDateString();
  const snapshotPath = `ktc/snapshot-${today}.json`;
  const lastCheckedPath = 'ktc/last-checked.json';

  // 1. Fetch
  console.log('[ktc] Starting KTC snapshot fetch…');
  const players = await fetchSnapshot({ dryRun });
  console.log(`[ktc] Fetched ${players.length} players`);

  // 2. Validate
  validateKtc(players);
  console.log('[ktc] Validation passed');

  // 3. Snapshot-level checks: row count, landscape heuristic, aggregate ordering guard. Any
  //    tripping quarantines the scrape (one file, all reasons) instead of throwing.
  //    The ordering guard is skipped in dry-run (production write safety net) and on
  //    the first ever run (no last-checked.json → the only existing snapshots came from
  //    IndexedDB export, not this script, so they are not a trustworthy baseline). The
  //    count and landscape checks need no baseline, so they always run.
  const lastFile     = findLastSnapshot(list);
  const lastPlayers  = lastFile ? read(`ktc/${lastFile}`) : null;
  const hasRunBefore = read(lastCheckedPath) !== null;

  const size      = checkKtcCount(players);
  const landscape = checkKtcLandscape(players);
  const guard = !dryRun && hasRunBefore ? ktcOrderingGuard(lastPlayers, players) : null;

  const reasons = [];
  if (!size.ok) reasons.push(`count: ${size.reason}`);
  if (!landscape.ok) reasons.push(`landscape: ${landscape.reason}`);
  if (guard && !guard.ok) reasons.push(`ordering: ${guard.reason}`);

  if (reasons.length) {
    const reason = reasons.join(' | ');
    if (dryRun) {
      console.warn(`[ktc] [dry-run] would QUARANTINE — ${reason}`);
    } else {
      // Quarantine instead of hard-abort: preserve the rejected snapshot for manual
      // review so a false trip never permanently loses a day. Exit 0 so the workflow's
      // commit step persists the quarantine file; a trailing workflow step turns CI red.
      const quarantinePath = `ktc/quarantine/snapshot-${today}.json`;
      write(quarantinePath, players);
      write(`ktc/quarantine/snapshot-${today}.reason.json`, {
        quarantinedAt: new Date().toISOString(),
        reason,
        landscape: { ok: landscape.ok, qbCount: landscape.qbCount, topQbs: landscape.topQbs },
        rho: guard ? guard.rho : null, n: guard ? guard.n : null, threshold: KTC_ORDERING_THRESHOLD,
        lastGood: lastFile, recordCount: players.length,
      });
      write(lastCheckedPath, {
        checkedAt: new Date().toISOString(), quarantined: true,
        file: quarantinePath, rho: guard ? guard.rho : null, reason,
      });
      setOutput('quarantined', 'true');
      setOutput('quarantine_reason', reason);
      console.error(`[ktc] INTEGRITY CHECK TRIPPED — ${reason}. Quarantined to ${quarantinePath}; NOT committed to ktc/. Review and promote manually if legitimate.`);
      return;
    }
  }
  if (landscape.ok) console.log(`[ktc] Landscape check passed (${landscape.qbCount} QBs in top ${KTC_LANDSCAPE_TOP_N})`);
  if (guard) {
    if (guard.skipped) console.warn(`[ktc] Ordering guard skipped: ${guard.reason}`);
    else               console.log(`[ktc] Ordering guard passed (ρ=${guard.rho.toFixed(4)}, n=${guard.n})`);
  }

  // 4. Dedup check
  const newHash = snapshotHash(players);
  const lastHash = lastPlayers ? snapshotHash(lastPlayers) : null;

  if (newHash === lastHash) {
    console.log(`[ktc] Content identical to ${lastFile} — no new snapshot needed.`);
    if (!dryRun) {
      write(lastCheckedPath, { checkedAt: new Date().toISOString(), identical: true });
      console.log('[ktc] Wrote last-checked.json (no change)');
    } else {
      console.log('[ktc] [dry-run] would write last-checked.json (no change)');
    }
    return;
  }

  // 5. Dry-run exit
  if (dryRun) {
    console.log(`[ktc] [dry-run] would write ${snapshotPath}: ${players.length} players`);
    return;
  }

  // 6. Write snapshot
  write(snapshotPath, players);
  console.log(`[ktc] Wrote ${snapshotPath} (${players.length} players)`);

  // 7. Write last-checked marker
  write(lastCheckedPath, { checkedAt: new Date().toISOString(), identical: false, file: snapshotPath });

  // 8. Update manifest
  updateManifest({
    path: snapshotPath,
    recordCount: players.length,
    inProgress: true, // KTC snapshot is always "current value" data
  });
  console.log('[ktc] Manifest updated');
}
