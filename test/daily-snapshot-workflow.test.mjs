/**
 * test/daily-snapshot-workflow.test.mjs — Guards on .github/workflows/daily-snapshot.yml
 * (read as text): several daily slots, a skip once today's snapshot exists, and no parallel or
 * stale-checkout retries.
 *
 * Run with: node --test  (or npm test)
 */

import { test } from 'node:test';
import assert   from 'node:assert/strict';
import fs       from 'node:fs';

import { extractCrons, cronCadence } from '../scripts/check-crons.mjs';

const yaml = fs.readFileSync(new URL('../.github/workflows/daily-snapshot.yml', import.meta.url), 'utf8');

/** The job's steps as text blocks, in file order. */
const steps = yaml.slice(yaml.indexOf('\n    steps:\n')).split(/\n(?=      - )/).slice(1);

test('DS-1: at least three daily slots, the first at or before 08:00 UTC', () => {
  const daily = extractCrons(yaml).filter((c) => cronCadence(c).kind === 'daily');
  assert.ok(daily.length >= 3, `expected >=3 daily crons, got ${daily.length}`);
  const minutes = daily.map((c) => {
    const [minute, hour] = c.split(' ').map(Number);
    return hour * 60 + minute;
  });
  assert.ok(Math.min(...minutes) <= 8 * 60, 'first daily slot must be at or before 08:00 UTC');
});

test('DS-2: the skip check follows the data checkout and guards every later step', () => {
  const todayIdx = steps.findIndex((s) => /^ {8}id: today$/m.test(s));
  assert.ok(todayIdx > 0, 'no step with id: today');
  assert.match(steps[todayIdx - 1], /name: Checkout data repo/);
  const later = steps.slice(todayIdx + 1);
  assert.ok(later.length >= 7, `expected >=7 steps after the skip check, got ${later.length}`);
  for (const step of later) {
    assert.match(step, /^ {8}if: steps\.today\.outputs\.captured != 'true'$/m, step.split('\n')[0]);
  }
});

test('DS-3: runs queue, and the data checkout takes the branch tip', () => {
  assert.match(yaml, /^concurrency:\n {2}group: daily-snapshot\n {2}cancel-in-progress: false$/m);
  const checkout = steps.find((s) => s.includes('name: Checkout data repo'));
  assert.match(checkout, /^ {10}ref: \$\{\{ github\.ref_name \}\}$/m);
});
