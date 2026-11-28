# LP-2b-2b: the one-shot 2025 confirmation of H and G (2026-11-28)

## In plain words

H and G were scored once on the held-back season. A position is ready to shadow in the off-season batch only when the candidate clearly beat both benchmarks on the development seasons and was also better than both on the held-back season.

- **H (partial pooling)**: ready to shadow, season layer: WR. Weekly layer (running backs and receivers only): none.
- **G (gradient-boosted trees)**: ready to shadow, season layer: WR. Weekly layer (running backs and receivers only): none.

Did the earlier results hold up (season layer)?

- QB: on the held-back season, H's earlier win over the two-year average held up; G's earlier win over the two-year average held up.
- RB: on the held-back season, H's earlier wins over the two-year average and the recalibrated current model did not hold up; G's earlier win over the two-year average did not hold up.
- WR: on the held-back season, H's earlier wins over the two-year average and the recalibrated current model held up; G's earlier wins over the two-year average and the recalibrated current model held up.
- TE: on the held-back season, H had no earlier win to confirm; G had no earlier win to confirm.

## Season layer: 2019–2024 beside 2025

d = candidate minus benchmark mean absolute error on headline rows (negative is better), with its 95% interval.

| pos | cand | bench | d 2019–2024 | label 2019–2024 | d 2025 | n 2025 | label after 2025 | confirmed? | G spread on d 2025 |
|---|---|---|---|---|---|---|---|---|---|
| QB | H | B2 | -17.35 [-26.91, -8.76] | beats | -24.38 [-48.53, -3.09] | 47 | beats | confirmed | — |
| QB | H | B1c | -2.94 [-10.50, 4.12] | no-difference | -0.92 [-20.88, 18.04] | 49 | no-difference | no earlier win | — |
| QB | G | B2 | -18.17 [-27.89, -9.26] | beats | -22.21 [-45.08, -0.56] | 47 | beats | confirmed | ± 8.42 (sign stable: yes) |
| QB | G | B1c | -3.64 [-9.52, 2.25] | no-difference | -1.16 [-20.55, 18.59] | 49 | no-difference | no earlier win | ± 8.45 (sign stable: no) |
| RB | H | B2 | -5.89 [-10.85, -1.36] | beats | 0.51 [-8.81, 10.25] | 91 | no-difference | not confirmed | — |
| RB | H | B1c | -5.41 [-9.76, -1.23] | beats | 0.96 [-8.24, 9.91] | 90 | no-difference | not confirmed | — |
| RB | G | B2 | -6.16 [-10.11, -2.36] | beats | 0.75 [-9.00, 11.70] | 91 | no-difference | not confirmed | ± 5.20 (sign stable: no) |
| RB | G | B1c | -5.97 [-9.63, -2.34] | beats | -0.45 [-11.04, 10.02] | 90 | beats | confirmed | ± 5.52 (sign stable: no) |
| WR | H | B2 | -3.07 [-5.27, -0.90] | beats | -3.55 [-8.40, 1.28] | 161 | beats | confirmed | — |
| WR | H | B1c | -5.58 [-7.57, -3.53] | beats | -3.19 [-8.89, 2.22] | 161 | beats | confirmed | — |
| WR | G | B2 | -4.74 [-6.60, -2.91] | beats | -5.64 [-10.30, -1.06] | 161 | beats | confirmed | ± 4.60 (sign stable: yes) |
| WR | G | B1c | -8.34 [-10.04, -6.62] | beats | -5.73 [-10.68, -0.94] | 161 | beats | confirmed | ± 4.77 (sign stable: yes) |
| TE | H | B2 | 0.91 [-1.79, 3.54] | no-difference | -1.66 [-6.19, 2.66] | 98 | no-difference | no earlier win | — |
| TE | H | B1c | 0.95 [-2.13, 3.88] | no-difference | -1.22 [-6.21, 3.33] | 97 | no-difference | no earlier win | — |
| TE | G | B2 | -0.82 [-3.25, 1.80] | no-difference | -6.72 [-11.60, -2.10] | 98 | no-difference | no earlier win | ± 3.41 (sign stable: yes) |
| TE | G | B1c | -0.69 [-3.52, 2.13] | no-difference | -6.93 [-11.70, -2.38] | 97 | no-difference | no earlier win | ± 3.60 (sign stable: yes) |

## vs RIDGE (report-only, never in readiness)

RIDGE is report-only: it is printed beside H and G and never enters readiness or a gate. The identity column checks that RIDGE's own error on 2025 equals the value LP-1a published.

| comparison (report-only) | pos | cand | d 2019–2024 | d by season 2019–2024 | d 2025 | n 2025 | identity | G spread on d 2025 |
|---|---|---|---|---|---|---|---|---|
| RIDGE (report-only) | QB | H | -4.15 [-10.36, 1.98] | 2019 -12.89, 2020 -11.28, 2021 6.82, 2022 -9.73, 2023 11.54, 2024 -9.36 | -0.92 [-12.70, 10.94] | 52 | pass | — |
| RIDGE (report-only) | QB | G | -5.26 [-10.60, 0.19] | 2019 -14.26, 2020 -11.42, 2021 -5.10, 2022 -0.03, 2023 9.94, 2024 -10.67 | -1.47 [-12.11, 9.29] | 52 | pass | ± 8.11 (sign stable: no) |
| RIDGE (report-only) | RB | H | -0.11 [-3.62, 2.70] | 2019 -4.52, 2020 2.87, 2021 1.67, 2022 0.46, 2023 -1.94, 2024 0.80 | 1.01 [-3.48, 5.78] | 96 | pass | — |
| RIDGE (report-only) | RB | G | -0.56 [-2.45, 1.32] | 2019 -3.23, 2020 -1.06, 2021 -0.35, 2022 -2.21, 2023 -0.23, 2024 3.73 | 0.09 [-4.45, 4.36] | 96 | pass | ± 5.38 (sign stable: no) |
| RIDGE (report-only) | WR | H | 0.97 [-0.40, 2.34] | 2019 0.15, 2020 1.38, 2021 1.57, 2022 0.97, 2023 1.90, 2024 -0.14 | 2.46 [-0.99, 6.10] | 175 | pass | — |
| RIDGE (report-only) | WR | G | -1.35 [-2.50, -0.19] | 2019 -1.58, 2020 -0.33, 2021 -1.97, 2022 -1.10, 2023 -1.96, 2024 -1.14 | 0.16 [-2.55, 2.98] | 175 | pass | ± 4.59 (sign stable: no) |
| RIDGE (report-only) | TE | H | 2.60 [0.68, 4.55] | 2019 2.95, 2020 0.60, 2021 1.66, 2022 3.22, 2023 1.67, 2024 5.51 | 2.21 [-1.54, 6.10] | 104 | pass | — |
| RIDGE (report-only) | TE | G | 0.90 [-0.76, 2.70] | 2019 -1.49, 2020 3.89, 2021 -1.44, 2022 3.61, 2023 -0.37, 2024 1.21 | -3.09 [-6.35, 0.02] | 104 | pass | ± 3.43 (sign stable: no) |

## Weekly layer (conditional points): 2019–2024 beside 2025

RB and WR are labelled; QB and TE are report-only (Anton, 2026-11-16).

| pos | cand | bench | status | d 2019–2024 | label 2019–2024 | d 2025 | n 2025 | label after 2025 | note |
|---|---|---|---|---|---|---|---|---|---|
| QB | H | STD | report-only | -0.00 [-0.12, 0.12] | no-difference | -0.07 [-0.29, 0.11] | 337 | no-difference | — |
| QB | H | B1c | report-only | 0.01 [-0.12, 0.13] | no-difference | 0.06 [-0.16, 0.26] | 337 | no-difference | — |
| QB | G | STD | report-only | 0.20 [0.04, 0.36] | loses | -0.08 [-0.35, 0.15] | 337 | loses | G limit: weekly forecasts vary up to 16.6% (season-forecast variation) |
| QB | G | B1c | report-only | 0.21 [0.06, 0.38] | loses | 0.05 [-0.21, 0.30] | 337 | loses | G limit: weekly forecasts vary up to 16.6% (season-forecast variation) |
| RB | H | STD | labelled | -0.27 [-0.36, -0.19] | beats | -0.22 [-0.38, -0.05] | 696 | beats | — |
| RB | H | B1c | labelled | -0.06 [-0.12, 0.01] | no-difference | -0.07 [-0.23, 0.08] | 696 | no-difference | — |
| RB | G | STD | labelled | -0.17 [-0.29, -0.07] | no-difference | -0.21 [-0.44, 0.00] | 696 | no-difference | G limit: weekly forecasts vary up to 16.6% (season-forecast variation) |
| RB | G | B1c | labelled | 0.04 [-0.06, 0.13] | no-difference | -0.07 [-0.26, 0.14] | 696 | no-difference | G limit: weekly forecasts vary up to 16.6% (season-forecast variation) |
| WR | H | STD | labelled | -0.20 [-0.25, -0.16] | beats | -0.26 [-0.39, -0.14] | 856 | beats | — |
| WR | H | B1c | labelled | -0.02 [-0.07, 0.02] | no-difference | -0.08 [-0.19, 0.03] | 856 | no-difference | — |
| WR | G | STD | labelled | -0.15 [-0.22, -0.07] | no-difference | -0.18 [-0.33, -0.01] | 856 | no-difference | G limit: weekly forecasts vary up to 16.6% (season-forecast variation) |
| WR | G | B1c | labelled | 0.03 [-0.04, 0.10] | no-difference | 0.01 [-0.11, 0.14] | 856 | no-difference | G limit: weekly forecasts vary up to 16.6% (season-forecast variation) |
| TE | H | STD | report-only | -0.03 [-0.13, 0.11] | no-difference | -0.19 [-0.39, -0.02] | 370 | no-difference | — |
| TE | H | B1c | report-only | 0.05 [-0.06, 0.21] | no-difference | -0.02 [-0.19, 0.16] | 369 | no-difference | — |
| TE | G | STD | report-only | 0.09 [-0.03, 0.21] | no-difference | -0.14 [-0.37, 0.09] | 370 | no-difference | G limit: weekly forecasts vary up to 16.6% (season-forecast variation) |
| TE | G | B1c | report-only | 0.17 [0.06, 0.30] | loses | 0.03 [-0.18, 0.28] | 369 | loses | G limit: weekly forecasts vary up to 16.6% (season-forecast variation) |

## Readiness (Anton, 2026-11-19)

- H, season layer: QB not ready, RB not ready, WR ready, TE not ready.
- H, weekly layer: QB report-only, RB not ready, WR not ready, TE report-only.
- G, season layer: QB not ready, RB not ready, WR ready, TE not ready.
- G, weekly layer: QB report-only, RB not ready, WR not ready, TE report-only.

LP-1a §8 gates on the confirmed labels (printed, not the readiness decision):

- H: season gate (3 of 4) fails; weekly gate (3 of 4) fails, expected to fail by construction.
- G: season gate (3 of 4) fails; weekly gate (3 of 4) fails, expected to fail by construction.

## Discrepancies

None.

## Stated limits

- Training starts in 2018, so fold 2019 has one training season.
- G is reproducible only approximately, even when fully pinned (one of four 2b-1a runs was off by up to 4.84%); H is exact.
- B1c rows are outcome-conditioned (the s1b limits).
- H's season-layer alpha is inherited at its grid top; the weekly context alpha is chosen by leave-one-season-out over a grid that includes 'off'.
- In folds with one training season (2019) H carries no context term by construction (alpha = 'off' by default: the adjustment cannot be validated).
- Form-sum weeks outside the weekly universe count as evidence but are never scored.
- Positions are a static 2026 capture.
- No feature is asserted to equal an app factor.
- After registration `registry.require(·, 2025)` no longer holds 2025 by itself; `weekly_data.guard` and LP-2b-2's marker do (flag 17).
- G is reproducible only approximately, even with every thread pool pinned and PYTHONHASHSEED=0; H is exact (Anton, 2026-11-17).
- Season lambda for RB under H was still falling at the grid edge in training error (6/6 folds, mean 1.19%): a training-error drop, not a test result (Anton, 2026-11-19).
- Season alpha / k-multiple / delta edges have no recorded error; wider season grids belong to the off-season model work, tested on the 2026 season (Anton, 2026-11-19).
- G's weekly forecasts inherit its season-forecast variation (up to 16.6% at RB in the rehearsal); a same-input re-fit is exact (Anton, 2026-11-20).
- G season spread bound (report-only): the 5% limit is relative to the other run's value (|Δg_i| ≤ 0.05 · (1 + |g_ref,i|), the checker's convention; rehearsal maximum 4.84%), which in this run's terms is |Δg_i| ≤ 0.05 / 0.95 · (1 + |g_i|); then |Δd| ≤ mean |Δg_i| ≤ bound = 0.05 / 0.95 · mean(1 + |g_i|) over the rows d was computed on, because ||a| − |b|| ≤ |a − b|. A G difference is called sign stable when |d| > bound.
- LP-1a F3: 2025 week-1 depth charts were stamped after week 1's games, which favours the weekly B1c benchmark on 2025.
- B1c is outcome-conditioned.
- Positions are a static 2026 capture.
- RIDGE is report-only.
- One fold of one season (a single 2025 draw).

## Provenance

- preregHash (LP-1a §8): 7ff9087fc4848b0df90383fc5e4397d3d4b085466c228b430211a63ad6e24e5a
- start marker commit: 99cffdbb49db18f6ba588ccaa24d79f82283dbc3 (file SHA-256 285571220d3bd439459f196fa1a90315ba96e70bf14a07652f978c963dd1bae9)
- products SHA-256: season c7da5915012f196b1f3c0406edaea2bbf36218325f76d779559089700e3d6a72, weekly 4bfba9b06b2692a08c095daf5cd39a38580e38eade7dfb6357150c1be8e175d5
