# Correlation check (range r, polarization s) — summary

B = 1000, block 50 packets, wall 281 s. Full numbers: CORR_CHECK.json.

## T1 short correlation by motion class (K reference): lag-1 c [95% CI] (n), integral scale kappa

| ch | class | lag-1 | n | kappa | verdict | robust over T5 |
|---|---|---|---|---|---|---|
| r | rot | 0.85 [0.76, 0.89] | 594 | 6.5 | exists | False |
| r | rad | 0.56 [0.49, 0.62] | 4732 | 11.0 | exists | True |
| r | tan | 0.39 [0.13, 0.86] | 118 | 1.0 | insufficient | False |
| r | still | 1.00 [1.00, 1.00] | 105 | 1.0 | insufficient | False |
| s | rot | 0.86 [0.82, 0.95] | 594 | 7.1 | exists | False |
| s | rad | 0.83 [0.79, 0.87] | 4732 | 18.6 | exists | True |
| s | tan | 0.85 [0.75, 0.92] | 118 | 1.0 | insufficient | False |
| s | still | 1.00 [1.00, 1.00] | 105 | 1.0 | insufficient | False |

## T2 which variables carry the correlation (K reference, LORO drop-one from {d, rho, beta, psi})

| ch | variable | routes worse without | adopted | robust over T5 | pooled L (full model) |
|---|---|---|---|---|---|
| r | d | 3/6 | False | False | 1e+04 |
| r | rho | 4/6 | True | False | 1.67 |
| r | beta | 3/6 | False | False | 1e+04 |
| r | psi | 4/6 | True | False | 17.5 |
| s | d | 4/6 | True | False | 2.68 |
| s | rho | 3/6 | False | True | 0.478 |
| s | beta | 3/6 | False | False | 1.62 |
| s | psi | 6/6 | True | True | 0.434 |

Held-out explained fraction of E[(u_i u_j)^2], mean over routes:

- r: d -0.0026, dg -0.0033, rho 0.0096, d+rho -0.0021, geo -0.0009, geo_alpha 0.0074, full -0.0012, full-d -0.0009, full-rho -0.0025, full-beta -0.0012, full-psi -0.0021, two 0.0004
- s: d 0.0067, dg 0.0070, rho 0.0037, d+rho 0.0067, geo 0.0129, geo_alpha 0.0115, full 0.0128, full-d 0.0129, full-rho 0.0127, full-beta 0.0130, full-psi 0.0063, two 0.0129

## T2' sweep (direct) vs T2 pooled geo fit

| ch | length | T2 | sweep | ratio | within 2x |
|---|---|---|---|---|---|
| r | psi | 17.4 | 84.2 | 0.21 | False |
| r | radial_rho | 1.67 | 0.787 | 2.12 | False |
| r | tangential | 3.71e+04 | 1.25 | 29576.99 | False |
| s | psi | 0.427 | 0.236 | 1.81 | True |
| s | radial_rho | 0.412 | 0.366 | 1.13 | True |
| s | tangential | 3.24 | 0.528 | 6.14 | False |

## T3 revisits (> 300 packets apart, K reference)

| ch | cell | c [95% CI] | n | pairs per route N1..N6 | verdict | robust |
|---|---|---|---|---|---|---|
| r | dist 0-0.05 m, dpsi 0-5 deg | 0.99 [0.00, 0.99] | 1 | 1/0/0/0/0/0 | insufficient | False |
| r | dist 0-0.05 m, dpsi 5-15 deg | 0.00 [0.00, 0.00] | 0 | 0/0/0/0/0/0 | insufficient | False |
| r | dist 0-0.05 m, dpsi 15-45 deg | 0.00 [0.00, 0.00] | 0 | 0/0/0/0/0/0 | insufficient | False |
| r | dist 0-0.05 m, dpsi 45-181 deg | 0.61 [0.49, 0.70] | 1385 | 0/134/1113/0/78/60 | exists | False |
| r | dist 0.05-0.2 m, dpsi 0-5 deg | 0.46 [0.31, 0.62] | 2143 | 14/0/2129/0/0/0 | insufficient_routes | True |
| r | dist 0.05-0.2 m, dpsi 5-15 deg | 0.60 [0.41, 0.77] | 99 | 0/0/99/0/0/0 | insufficient | False |
| r | dist 0.05-0.2 m, dpsi 15-45 deg | 0.21 [-0.42, 0.66] | 234 | 0/0/234/0/0/0 | insufficient_routes | True |
| r | dist 0.05-0.2 m, dpsi 45-181 deg | 0.33 [0.23, 0.42] | 9521 | 0/972/6154/0/1267/1128 | exists | True |
| r | dist 0.2-0.5 m, dpsi 0-5 deg | 0.29 [0.11, 0.49] | 5523 | 63/0/5460/0/0/0 | insufficient_routes | True |
| r | dist 0.2-0.5 m, dpsi 5-15 deg | 0.55 [0.33, 0.74] | 193 | 0/0/193/0/0/0 | insufficient | False |
| r | dist 0.2-0.5 m, dpsi 15-45 deg | 0.36 [-0.42, 0.77] | 567 | 0/0/567/0/0/0 | insufficient_routes | True |
| r | dist 0.2-0.5 m, dpsi 45-181 deg | 0.32 [0.22, 0.41] | 30504 | 0/3651/15036/0/5651/6166 | exists | False |
| r | null: dist > 2 m | 0.09 [0.06, 0.13] | 1441615 | 194784/173966/310627/414930/160887/186421 | not_shown | False |
| s | dist 0-0.05 m, dpsi 0-5 deg | 0.94 [0.00, 0.94] | 1 | 1/0/0/0/0/0 | insufficient | False |
| s | dist 0-0.05 m, dpsi 5-15 deg | 0.00 [0.00, 0.00] | 0 | 0/0/0/0/0/0 | insufficient | False |
| s | dist 0-0.05 m, dpsi 15-45 deg | 0.00 [0.00, 0.00] | 0 | 0/0/0/0/0/0 | insufficient | False |
| s | dist 0-0.05 m, dpsi 45-181 deg | 0.25 [-0.04, 0.49] | 1385 | 0/134/1113/0/78/60 | not_shown | False |
| s | dist 0.05-0.2 m, dpsi 0-5 deg | 0.67 [0.48, 0.82] | 2143 | 14/0/2129/0/0/0 | insufficient_routes | True |
| s | dist 0.05-0.2 m, dpsi 5-15 deg | 0.87 [0.74, 0.89] | 99 | 0/0/99/0/0/0 | insufficient | False |
| s | dist 0.05-0.2 m, dpsi 15-45 deg | 0.18 [-0.53, 0.60] | 234 | 0/0/234/0/0/0 | insufficient_routes | True |
| s | dist 0.05-0.2 m, dpsi 45-181 deg | 0.10 [-0.11, 0.29] | 9521 | 0/972/6154/0/1267/1128 | not_shown | True |
| s | dist 0.2-0.5 m, dpsi 0-5 deg | 0.56 [0.39, 0.70] | 5523 | 63/0/5460/0/0/0 | insufficient_routes | True |
| s | dist 0.2-0.5 m, dpsi 5-15 deg | 0.71 [0.18, 0.82] | 193 | 0/0/193/0/0/0 | insufficient | False |
| s | dist 0.2-0.5 m, dpsi 15-45 deg | 0.03 [-0.46, 0.45] | 567 | 0/0/567/0/0/0 | insufficient_routes | True |
| s | dist 0.2-0.5 m, dpsi 45-181 deg | 0.05 [-0.11, 0.20] | 30504 | 0/3651/15036/0/5651/6166 | not_shown | True |
| s | null: dist > 2 m | -0.02 [-0.04, -0.00] | 1441615 | 194784/173966/310627/414930/160887/186421 | not_shown | True |

## T4 route offsets (K reference)

| ch | N1 | N2 | N3 | N4 | N5 | N6 | verdict | robust |
|---|---|---|---|---|---|---|---|---|
| r | -0.32* | -0.22* | -0.49* | -0.34* | -0.16 | -0.27* | exists | False |
| s | +0.02 | +0.03 | +0.18* | -0.03 | -0.08 | +0.07 | not_shown | True |

(* CI excludes 0)

Verdicts: exists / not_shown / insufficient (n < 200) / insufficient_routes (< 4 routes with >= 30 pairs).
