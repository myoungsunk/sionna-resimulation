# FG-V1 P1–P3 traces

The archives contain the original Snowball trace files for the N-route runs. Each trace is a NumPy `.npz` file with `x`, `P`, and `nees` arrays.

| Phase | Archive | Traces |
|---|---|---:|
| P1 · S-GM | `P1_TRACES.tar.gz` | 3,600 |
| P2 · N1–N6 main evaluation | `P2_TRACES.tar.gz` | 1,920 |
| P3 · Initial-heading evaluation | `P3_TRACES.tar.gz` | 3,120 |

Use Git LFS to download the archives. Run these commands from the repository root, changing `P1` to `P2` or `P3` as needed.

```bash
git lfs pull --include="research/FG_V1_20261128/results/stage45/trace_archives/*.tar.gz"
tar -xzf research/FG_V1_20261128/results/stage45/trace_archives/P1_TRACES.tar.gz -C research/FG_V1_20261128
```

[Artifact manifest](../ARTIFACT_MANIFEST.json) links each trace to its result JSON and records both SHA-256 digests. [Execution receipt](../provenance/EXECUTION_RECEIPT.json) records the verified counts. The [near-tie patch](../provenance/near_tie.patch) records the change applied to the source revision for this run.

The original P3 summaries report `missing 240` per setting because their summary code expects seeds 10–29. P3 scheduled seeds 10–19. All 3,120 scheduled P3 runs have both a result and a trace.
