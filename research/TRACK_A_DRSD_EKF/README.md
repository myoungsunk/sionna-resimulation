# Track A v2 A1′

The runner reproduces A0 RMSE by scoring the frozen A0 state traces against the pinned Track A archive. Existing packet parity receipts are checked first. The revised A1 uses range-first scalar Joseph updates, the frozen SourceFFD predictor and observation model, and the Track 0 polarization variance. Both measurement updates use unit weight. The fitted A1′ parameter is the polarization gate threshold. The Jacobian threshold is recovered for provenance and remains inactive during A1′.

Each fold fits the two registered polarization gates in an independent Python process with a read allowlist. The development Native LoS heading limit applies to each development condition. The coverage fallback can only rank candidates that satisfy the Native LoS limit. The runner records any fold with no admissible candidate as blocked, with the corresponding held-out replay omitted.

```text
python -B code/run_a1_prime.py --bundle PAIRED_INPUTS.json --archived ABLATION_SUMMARY.csv --reflect REFLECT_DIR --track0 TRACK0_PARAMS.json --track0-csv TRACK0_ROUTE_CSV_DIR --output NEW_OUTPUT_DIR
```

Use a fresh output directory for each run. The delivery manifest records whether scoring completed, the number of held-out conditions scored and SHA-256 for each artifact. A completed calibration with a blocked scientific gate can exit successfully. S4 window compatibility is calculated for conditions with frozen S4 traces.
