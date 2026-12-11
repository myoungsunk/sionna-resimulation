# RA-SWFG · Track B core

Question `RA-SWFG-20261211`. The code and input pins are in [track_b.yaml](track_b.yaml). This checkout provides factor linearizations, the fixed-prior frontend, the adaptive correlation calculation and Schur/covariance primitives. This is the core-preflight stage. The production graph loop, LORO fit, B0–B3 evaluation and adoption report are pending. The supplied manifest has seed 0 only.

| File | Interface |
| --- | --- |
| [factors.py](factors.py) | DR residual with previous/current pose and bias Jacobian blocks, range and polarization residuals, independent scalar gates |
| [weighting.py](weighting.py) | Range+DR callback and degeneracy fallback, adjacent-frame correlation and energy gate, Huber/Cauchy/GNC-GM derivatives |
| [marginal.py](marginal.py) | Frozen boundary quadratic, Schur elimination, inverse block of the undamped information matrix |
| [preflight.py](preflight.py) | Input receipt checks, Native LoS derivatives at both mounts, DR and slant-range checks, synthetic Schur audit |

Use the frozen transition for DR. The packet's `gy` is an angle increment in radians and the bias is in rad/s. The source's arc includes its sinc correction. Mount angle is applied once by the SourceFFD observation model.

The frozen RF packet contains raw range, so its factor evaluates slant distance plus the source timing offset `B_OLD`. The horizontal form in the handoff is the zero-height, zero-offset special case, or requires a separately validated observation conversion. Replay historical MB mean and joint gate for B0/A1 parity. The Track B graph receives the raw observations and uses scalar gates at its fixed prior. B1 versus A1 therefore includes a frontend change along with the window change. B2 versus B1 and B3 versus B2 can hold the frontend and remaining configuration fixed.

## Sliding window integration

1. Predict the next state and covariance with the frozen DR transition and append the predicted pose to the window. Evaluate the range gate, then the polarization gate at that same prediction. Record the masks for the lifetime of each factor.
2. Maintain two boundary priors. Use the Range+DR-only prior for the anchor sub-solve and the full prior for the joint MAP solve. Compute the heading/bias information after eliminating position nuisance directions, and calibrate the threshold using a fixed parameter scaling on LORO development routes. In the explicitly flagged degenerate case, pass the extended previous MAP trajectory to the alpha estimator. Log this fallback since it can carry earlier polarization influence.
3. Call `estimate_from_anchor` with the admitted frames and nominal polarization variance. Its callback solves the Range+DR problem for two or three iterations. Pass packet sequence indices so a missing or rejected row contributes no adjacent pair. Use one fixed alpha per final window solve. Use alpha 1 for B1 and the energy-gated alpha for B2/B3. The unit tests check the low-energy case and the upper cap. Whether Native LoS and Full windows occupy those regimes needs replay evidence.
4. Assemble whitened residuals and Jacobian blocks using the selected DR covariance and RF nominal variances. When solving with IRLS, multiply both each scalar residual and its Jacobian by the square root of its weight. Accept LM trial steps using the corresponding robust objective. If the GNC scale changes, evaluate the current and trial states at the same scale. Apply the weight floor in a degenerate window. For final covariance, solve for the latest pose and shared bias block using the undamped weighted Hessian.
5. Slide from a growing to a fixed window by eliminating only the oldest pose. Freeze the departing factors' Jacobians at their stored first estimates and their robust weights at marginalization. Map each quadratic to the same reference before adding it. Update the two boundary priors separately.

```text
for each of {Range+DR, full MAP}:
    H, g = previous frozen boundary prior at the chosen reference
    add frozen H, g for factors incident to the departing pose
    new_prior = marginalize(H, g, reference, oldest_pose_columns, heading_indices)
    remap the retained columns to pose IDs and the shared bias
    retire the absorbed factors and keep retained-only factors live
```

The Schur convention is `H delta + g = 0`. The retained information is `H_rr - H_ro solve(H_oo, H_or)`, with gradient `g_r - H_ro solve(H_oo, g_o)`. Use the current prior gradient `g_ref + H delta` with wrapped heading differences. The helper reports rank deficiency without adding information. The preflight's positive-definite result applies to its synthetic fixture. A live prior and the final Hessian still require their own conditioning and consistency checks.

LORO calibration must pin the DR noise model, including cross-track uncertainty if using a full 3D Cholesky factor, nominal RF variances and the degeneracy threshold. The implementation needs four additional paired seed inputs with a documented perturbation recipe before the five-seed adoption evaluation.

## Verify

```powershell
python -B -m unittest discover -s research/RA_SWFG_20261211 -p 'test_*.py'
python -B -m research.RA_SWFG_20261211.preflight --inputs PAIRED_INPUTS_JSON --reflect REFLECT_ROOT --out NEW_DIR
```

The preflight uses the twelve Native LoS B0 trajectories at seed 0. It compares analytic and centered heading differences against the pinned threshold at every sample. It checks tap/strong-port changes and writes the results and synthetic Schur diagnostics with the input and code hashes to `jacobian_and_marg_audit.json`.
