"""Record inputs, scripts, commands, versions and output hashes for P3."""
import hashlib, importlib.metadata as im, json, platform
from datetime import datetime, timezone
import p3lib as L
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
P3, R = L.P3, L.REPO
srv = {l.split()[1]: l.split()[0] for l in (P3 / "runs/server_sha256.txt").read_text().splitlines()}
ref = {l.split()[1]: l.split()[0] for l in (P3 / "runs/server_reference_sha256.txt").read_text().splitlines()}
rt = json.loads((P3 / "runs/full/shard_0.json").read_text())
inputs = [R / "deliverables/AWPL_3ZONE_GITHUB_20261210/payload/run_station_transfer.py", R / "meas_ffd_forward.py",
          *sorted(L.BANK_DIR.glob("LP_*45_bank.npz")), P3.parent / "P0/runs/pose_levels/pose_levels_899.csv"]
info = dict(stage="P3 controlled single reflection", written_utc=datetime.now(timezone.utc).isoformat(),
    rt=dict(host="Snowball", server_dir=(P3 / "runs/server_dir.txt").read_text().strip(), docker_image="rt-dual-engine:s2-deps-r2-20260928",
            image_id="sha256:18a2a931b69ef39a028ee6b81e5e0a9dcb2ae0382d07c0093a22efd266eb3b9f", versions=rt["versions"], solver=rt["solver"], node_bins=rt["node_bins"],
            commands=["bash run_p3.sh pilot 1 0 26 27 30 1400 1470 2500 2720", "bash run_p3.sh gate 1 0 1 ... 25", "bash run_p3.sh full 24"],
            log=(P3 / "runs/full.log").read_text().splitlines(), reference_code_sha256=ref, server_files_sha256=srv),
    analysis=dict(host="local Windows", python=platform.python_version(), packages={k: im.version(k) for k in ("numpy", "scipy", "pandas", "matplotlib")},
        commands=["python make_conditions.py", "python -B check_parity.py ../runs/gate", "python -B check_physics.py ../runs/full", "python -B analyze_p3.py", "python -B report_p3.py", "python -B write_run_info.py"], cwd="P3/code"),
    location_decision=dict(server_time="2026-12-21 03:35 EST", logical_cores=128, load_average=[49.35, 40.16, 27.73], cpu_idle_percent_vmstat_2s=[47, 39, 36],
        mem_available_gb=548, home_free_gb=495, busy_rule="cpu idle < 25% or available RAM < 128 GB or /home free < 50 GB", source="uptime, vmstat 2 4, free -g, df -h; raw output in runs/server_load_raw.txt"),
    checks={k: json.loads((P3 / f"runs/{k}.json").read_text()) for k in ("parity_899", "path_check", "direct_vs_ffd")},
    input_sha256={str(p.relative_to(R)).replace("\\", "/"): sha(p) for p in inputs},
    script_sha256={str(p.relative_to(P3)).replace("\\", "/"): sha(p) for p in sorted((P3 / "code").rglob("*")) if p.is_file()},
    document_sha256={n: sha(P3 / n) for n in ("DESIGN.md", "RESULTS_KO.md", "RUN_LOCATION.md", "SERVER_RAW_H_INVENTORY.md")},
    worker_log_sha256={str(p.relative_to(P3)).replace("\\", "/"): sha(p) for p in sorted((P3 / "runs/server_logs").rglob("*.txt"))},
    output_sha256={str(p.relative_to(P3)).replace("\\", "/"): sha(p) for p in sorted([*(P3 / "runs").glob("*.*"), *(P3 / "figures").glob("*")])})
(P3 / "run_info.json").write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8"); print(len(info["output_sha256"]), "outputs")
