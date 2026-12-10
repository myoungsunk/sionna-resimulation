# AWPL Office Track 2

Corridor-trained FFD correction transferred to Office under shared synthetic hardware distortion. The evaluation crosses two fixed Office protocols (1A and 1B), three hardware conditions, and 0, 1, 3, or 5 Office calibration sweeps. The main metric is RMSE of the dimensionless polarimetric observable $s$.

## T1–T4 results

Protocol 1B, LoS, equal weight per 0.5 m spatial cell within each route.

| Hardware | Injected → fitted yaw offset | Uncorrected FFD | Corridor prior, zero Office sweeps | Direct fit, one sweep | Corridor MAP, one sweep |
| --- | ---: | ---: | ---: | ---: | ---: |
| HW_NOMINAL | 7° → 7.15° | 0.22543 | 0.12287 | 0.12601 | 0.12544 |
| HW_SEVERE | 12° → 12.98° | 0.35742 | 0.17229 | 0.17647 | 0.17551 |

In both protocols, zero-shot Corridor correction outperformed uncorrected FFD and the Corridor radial LUT on the held-out static stations and the Office routes. The paired 95% bootstrap intervals for these RMSE differences were below zero. Against same-budget direct fitting, the extra MAP benefit varied across conditions and was small. The route intervals resample four simulated routes and are exploratory.

## Design and checks

- The injected effects are yaw offset, gain imbalance, differential delay, and complex port leakage. Corridor fits use five training sweeps and seven validation sweeps. The 14 held-out Corridor sweeps supply diagnostics. The Office strict-budget runs have no Office validation sweeps. The runner also evaluates an Office validation oracle.
- Evaluation uses the frozen 1A and 1B station splits and the Office 257-bin direct FFD evaluator. `HW_NONE` reproduced the Track 1 RMSE with a maximum difference of `5.55e-17`. The public parity receipt expresses paths relative to the workspace root.
- `LUT25_2D` is a reference that fits all 25 simulated LoS stations, including test stations. The trajectory samples are outside its training set. The results characterize the injected hardware model in these simulation scenes.

## Files and replay

- [Parity checks and input hashes](results/track2_parity.json)
- [Corridor fits and candidate scores](results/corridor_stage1_fits.csv)
- [Office learning curves](results/learning_curve_metrics.csv)
- [Paired bootstrap statistics](results/test_bootstrap.csv)
- [Track 2 runner](run_office_transfer_track2.py) with the frozen [Office LoS builder](office_los_builder.py) and [Track 1 runner](run_office_transfer_track1.py)

The runner uses Python 3.13.15, NumPy 2.2.4, pandas 2.2.3, and SciPy 1.15.2. A full replay requires the local Corridor RT ZIP, Office H matrices and 257-bin FFD bank, the passed `office_track1_cache_replay`, and sealed `office_track1_results`. Their identities are in the parity receipt. Place the scripts in `deliverables/AWPL_OFFICE_TRACK1_20261210` of the simulation workspace. The runner expects the frozen Corridor replay files in `deliverables/AWPL_3ZONE_GITHUB_20261210/payload`. They are available in this branch's [prior Corridor release](../awpl_3zone_lut5_20261210/).

From the Office scripts folder, reproduce the results into a fresh directory.

```powershell
python run_office_transfer_track2.py office_track1_cache_replay office_track2_results_replay --corridor-zip ../AWPL_Station_Sweep_1_Measurement_RT_20261209.zip --track1-results office_track1_results
```
