"""Record inputs, scripts, commands and output hashes for P4 (post-processing only)."""
import hashlib, importlib.metadata as im, json, platform
from datetime import datetime, timezone
import p4lib as P
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest(); rel = lambda p, b: str(p.relative_to(b)).replace("\\", "/"); D, Q = P.P4, P.REPO
ROOTS = [Q / "artifacts/F6_MEASTRAJ_RT_GITHUB_20261213/data/F6_RF_PACKAGE_MEASTRAJ_20261212" / k for k in ("B", "C2")] + [Q / "artifacts/F6_RF_PACKAGE_20261210" / k for k in ("B", "C2", "C", "D")]
srv = [l.split() for l in (D / "server_raw_h/SERVER_SHA256SUMS").read_text().splitlines()]
bad = [f for h, f in srv if sha(D / "server_raw_h" / f.lstrip("*")) != h]; assert not bad, bad
info = dict(stage="P4 corridor RT multipath distortion (existing RT outputs, no new RT)", written_utc=datetime.now(timezone.utc).isoformat(), host="local Windows", python=platform.python_version(),
    packages={k: im.version(k) for k in ("numpy", "scipy", "pandas", "matplotlib")}, cwd="P4/code",
    commands=[f"python -B {n}.py" for n in ("check_server_copy", "station", "traj_trace", "check_paths", "maps", "compare", "tables_extra", "group_nodup", "figures", "write_run_info")],
    server=dict(host="Snowball", dir="/home/KMS/F6_ANCHOR_ROT_RT1_20261213_GDgQlRTt", access="read only (tar, sha256sum)", copy_commands=(D / "code/copy_from_server.sh").read_text(encoding="utf-8").splitlines(), raw_h_files=len(srv), raw_h_mismatch=len(bad), trace_check=json.loads((D / "runs/trace_sha_check.json").read_text())),
    anchors_m=dict(center_meas_plan=P.RT_ANCHOR.tolist(), short_runs_and_traces=P.V4_ANCHOR.tolist()),
    input_sha256={rel(p, Q): sha(p) for p in [P.ZIP, Q / "meas_ffd_forward.py", *sorted(P.L3.BANK_DIR.glob("LP_*45_bank.npz")), D / "server_trace/rt1/RUN_MANIFEST.json", D / "server_trace/DYNAMIC_8RUNS_POSES.csv", D / "server_raw_h/SERVER_SHA256SUMS",
        D.parent / "P0/runs/pose_levels/pose_levels_899.csv", *[D.parent / f"P3/{n}" for n in ("code/p3lib.py", "code/ref/pattern_apply.py", "runs/condition_summary.csv", "runs/conditions.csv")], *sorted((D.parent / "P3/runs/full").glob("*.npz")), *[r / n for r in ROOTS for n in ("H_LoS.npy", "H_full.npy", "POSES.csv")]]},
    script_sha256={rel(p, D): sha(p) for p in sorted((D / "code").glob("*.*"))}, document_sha256={n: sha(D / n) for n in ("RESULTS_KO.md", "P4_RT_HANDOVER.md")},
    output_sha256={rel(p, D): sha(p) for p in sorted([*(D / "runs").glob("*.*"), *(D / "figures").glob("*.png")])})
(D / "run_info.json").write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8"); print(len(info["input_sha256"]), "inputs", len(info["output_sha256"]), "outputs, server mismatches", len(bad))
