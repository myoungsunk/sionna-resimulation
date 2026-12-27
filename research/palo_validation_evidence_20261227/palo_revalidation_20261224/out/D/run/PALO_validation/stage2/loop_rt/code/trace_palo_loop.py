"""RT1 추적 코드(/rt1/trace_anchor_rot_rt1.py)를 수정 없이 불러와 입력 위치만 바꿔 실행한다."""
import argparse, csv, json, platform, random, sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, "/rt1")
import trace_anchor_rot_rt1 as T

T.ANCHORS["palo_loop"] = T.ANCHORS["dynamic_8runs"]
WORK = Path("/work"); L0 = [0, 675, 1349, 2024, 2698]     # RT1의 B 구간(0..2698)을 등간격으로 고른 5개
COUNT = dict(l1=4723, l2=946)


def load(kind):
    if kind == "l0":
        return [T.inputs()[i] for i in L0]
    name, key = dict(l1=("LOOP_POSES.csv", "position_idx"), l2=("ROT_POSES.csv", "rot_position_idx"))[kind]
    seen = {}
    for r in csv.DictReader((WORK / name).open(encoding="utf-8")):
        xyz = tuple(float(r[k]) for k in ("x_map_m", "y_map_m", "z_m"))
        if xyz[2] != T.TAG_Z or not (0 < xyz[0] < 12.258 and abs(xyz[1]) < 0.89):
            raise ValueError(f"Invalid row {r}")
        t = seen.setdefault(int(r[key]), dict(task=int(r[key]), dataset="palo_loop", x_m=xyz[0], y_m=xyz[1], z_m=xyz[2], observations=0))
        assert (t["x_m"], t["y_m"], t["z_m"]) == xyz
        t["observations"] += 1
    assert sorted(seen) == list(range(COUNT[kind]))
    return [seen[i] for i in sorted(seen)]


def compare(out, cases):
    """L0 기준: 경로 수 동일, 지연 차 <= 1e-12 s, 편파 전달 행렬 상대차 <= 1e-6 (노드×경로별 Frobenius)."""
    rows = []
    for t in cases:
        name = f"trace/position_{t['task']:05d}.npz"
        with np.load(T.Path("/rt1/rt1") / name) as a, np.load(out / name) as b:
            r = dict(position=t["task"], x_m=t["x_m"], y_m=t["y_m"], paths_ref=a["tau"].size, paths_new=b["tau"].size,
                     fields_equal=sorted(a.files) == sorted(b.files), sha_ref=T.sha(T.Path("/rt1/rt1") / name), sha_new=T.sha(out / name))
            same = r["fields_equal"] and all(a[k].shape == b[k].shape for k in a.files)
            r["shapes_equal"] = same
            if same:
                r["bitwise_fields"] = [k for k in a.files if np.array_equal(a[k], b[k])]
                r["events_equal"] = all(np.array_equal(a[k], b[k]) for k in ("interactions", "objects", "present", "node_bins"))
                r["max_dtau_s"] = float(abs(a["tau"] - b["tau"]).max())
                n = np.linalg.norm(a["jones"], axis=(-2, -1)); d = np.linalg.norm(a["jones"] - b["jones"], axis=(-2, -1))
                r["max_rel_jones"] = float((d[n > 0] / n[n > 0]).max()); r["max_abs_where_ref_zero"] = float(d[n == 0].max(initial=0))
            r["PASS"] = bool(same and r["events_equal"] and r["max_dtau_s"] <= 1e-12 and r["max_rel_jones"] <= 1e-6 and r["max_abs_where_ref_zero"] == 0)
        rows.append(r)
    _, _, versions = T.runtime()
    T.write(out / "L0_COMPARE.json", dict(status="PASS" if all(r["PASS"] for r in rows) else "FAIL", versions=versions, python=platform.python_version(), rows=rows))
    print((out / "L0_COMPARE.json").read_text())
    return 0 if all(r["PASS"] for r in rows) else 1


def verify(out, cases, native, kind):
    receipts, missing = [], []
    for t in cases:
        p = out / f"trace/position_{t['task']:05d}.json"
        ok = p.exists() and all((r := T.read(p))[k] == v for k, v in t.items()) and T.sha(out / r["path"]) == r["sha256"]
        receipts.append(r) if ok else missing.append(t["task"])
    failures = [json.loads(l) for f in sorted((out / "failures").glob("*.jsonl")) for l in f.read_text().splitlines()]
    files = [WORK / "trace_palo_loop.py", WORK / "run_palo_loop.sh", WORK / "LOOP_POSES.csv", WORK / "ROT_POSES.csv", Path(T.__file__), T.PLAN_PATH,
             T.STATION / "M7_RT_CONFIG.json", T.STATION / "scene_f6/SCENE.json", *sorted((T.STATION / "scene_f6").glob("*.ply")), T.LEGACY / "run_f6_rt.py",
             *(Path("/original") / n for n in ("run_tb3_g1_pilot.py", "run_tb3_g8_pilot.py", "tb3_paths_near.py"))]
    files += [Path(m.__file__) for n, m in sys.modules.items() if (n.startswith("rf_b_trace") or n.startswith("qclean_uwb")) and getattr(m, "__file__", None) and Path(m.__file__) not in files]
    _, core, versions = T.runtime()
    files.append(Path(core.__file__))
    T.write(out / "RUN_MANIFEST.json", dict(status="COMPLETE" if not missing else "INCOMPLETE", kind=kind, image=T.IMAGE, completed_utc=T.utc_now(), versions=versions,
            python=platform.python_version(), locations=len(receipts), missing_tasks=missing, failure_log=failures, anchor_xyz_m=T.ANCHORS["palo_loop"], tag_z_m=T.TAG_Z,
            solver_config=native, adaptive_count=sum(r["fallback"] is None for r in receipts), exact_count=sum(r["fallback"] is not None for r in receipts),
            max_direct_distance_error_m=max(r["direct_distance_error_m"] for r in receipts), sum_elapsed_s=sum(r["elapsed_s"] for r in receipts),
            input_code_sha256={str(p): T.sha(p) for p in files}, receipts=receipts))
    print(json.dumps(dict(kind=kind, done=len(receipts), missing=missing, failures=len(failures))))
    return 1 if missing else 0


p = argparse.ArgumentParser(); p.add_argument("kind", choices=("l0", "l1", "l2")); p.add_argument("--worker", type=int); p.add_argument("--workers", type=int); p.add_argument("--finish", action="store_true")
a = p.parse_args(); native = T.config(); cases = load(a.kind); out = WORK / a.kind; (out / "trace").mkdir(parents=True, exist_ok=True); (out / "failures").mkdir(exist_ok=True)
if a.finish:
    sys.exit(compare(out, cases) if a.kind == "l0" else verify(out, cases, native, a.kind))
random.Random(20261213).shuffle(cases); mine = cases[a.worker::a.workers]
# 한 위치의 실패가 같은 작업자의 나머지 위치를 막지 않게 한다. 실패 위치는 다시 돌리지 않고 기록한다.
while mine:
    try:
        T.tracer(False, mine, out, out / "trace", cases, native); break
    except Exception as e:
        bad = next(t for t in mine if not (out / f"trace/position_{t['task']:05d}.json").exists())
        with (out / f"failures/worker_{a.worker}.jsonl").open("a") as f:
            f.write(json.dumps(dict(task=bad["task"], error=f"{type(e).__name__}: {e}")) + "\n")
        mine = mine[mine.index(bad) + 1:]
