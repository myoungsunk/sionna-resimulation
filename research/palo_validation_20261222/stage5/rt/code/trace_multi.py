"""레인 M: RT1 추적 코드(/rt1/trace_anchor_rot_rt1.py)를 수정 없이 불러와 앵커 후보별로 전 자세를 추적한다.
벽에 가려 직접파가 없는 자리만 이 파일의 nlos_task로 처리한다(솔버 호출은 같고 '직접파 1개' 검사만 뺀다)."""
import argparse, csv, json, platform, random, sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, "/rt1")
import trace_anchor_rot_rt1 as T

WORK = Path("/work"); LOOP = Path("/loop/l1"); MEAS = Path("/legacy/results/trace"); MEAS_ANCHOR = (5.3564, 0.0, 1.8)
CAND = {r["anchor_id"]: tuple(float(r[k]) for k in ("x_m", "y_m", "z_m")) for r in csv.DictReader((WORK / "placement_log.csv").open(encoding="utf-8"))}
T.ANCHORS.update(CAND, meastraj=MEAS_ANCHOR)
spec = T.read(T.STATION / "scene_f6/SCENE.json")
WALLS = [np.array([p, q], float) for k in ("left_wall_xy_m", "right_wall_xy_m") for p, q in zip(spec["map"][k][:-1], spec["map"][k][1:])]


def blocked(a, p):
    """앵커-태그 선분이 벽 패널(바닥에서 천장까지)을 평면도에서 가로지르는가."""
    c = lambda o, u, v: (u[0]-o[0])*(v[1]-o[1]) - (u[1]-o[1])*(v[0]-o[0])
    return any(c(w[0], w[1], a) * c(w[0], w[1], p) < 0 and c(a, p, w[0]) * c(a, p, w[1]) < 0 for w in WALLS)


original_task = T.trace_task


def nlos_task(frozen, core, scene, setup, solver, cfg, bins, task):
    x, y, tag = task["x_m"], task["y_m"], f"position_{task['task']:05d}"
    none = int(core.rt.constants.InteractionType.NONE); fallback = None
    try:
        raw, used = frozen.capture_trace(core, scene, solver, cfg, T.FREQUENCIES, bins, dict(x=x, y=y, tag=tag), setup); raw = dict(raw, node_bins=used)
    except ValueError as e:                                   # RT1 trace_task 와 같은 예외 목록
        if not str(e).startswith((tag + ": PATH_SET_CHANGED_WITH_FREQUENCY", "Conflicting metadata at ", "Unaligned path metadata at ")): raise
        fallback = str(e); scene.receivers["rx"].position = core.mi.Point3f(*setup.robot_position(x, y).tolist())
        keep, T.direct_index = T.direct_index, lambda events, n: 0
        try: raw, _ = T.exact_bins(core, scene, solver, cfg, none)
        finally: T.direct_index = keep
        used = np.arange(len(T.FREQUENCIES))
    if (raw["interactions"] == none).all(axis=1).any(): raise ValueError(f"Direct path where walls block it: {tag}")
    dist = float(np.linalg.norm(setup.anchor_position - setup.robot_position(x, y)))
    if not len(raw["tau"]) or not all(np.isfinite(raw[k]).all() for k in ("tau", "jones", "ang")) or T.C_M_S * raw["tau"].min() < dist - .001:
        raise ValueError(f"Invalid NLoS path tensor: {tag}")
    return raw, dict(task, fallback=fallback, output_nodes=len(used), direct_distance_error_m=None, direct_delay_s=None,
                     first_path_excess_m=float(T.C_M_S * raw["tau"].min() - dist))


def trace_task(frozen, core, scene, setup, solver, cfg, bins, task):
    b = blocked(T.ANCHORS[task["dataset"]][:2], (task["x_m"], task["y_m"]))
    raw, r = (nlos_task if b else original_task)(frozen, core, scene, setup, solver, cfg, bins, task)
    return raw, dict(r, los=not b)


T.trace_task = trace_task


def positions():
    seen = {}
    for r in csv.DictReader((WORK / "ALL_POSES.csv").open(encoding="utf-8")):
        xyz = tuple(float(r[k]) for k in ("x_map_m", "y_map_m", "z_m"))
        if xyz[2] != T.TAG_Z or not (0 < xyz[0] < 12.258 and abs(xyz[1]) < 0.89): raise ValueError(f"Invalid row {r}")
        t = seen.setdefault(int(r["position_idx"]), dict(xyz=xyz, n=0, run=r["run"])); assert t["xyz"] == xyz; t["n"] += 1
    assert sorted(seen) == list(range(len(seen)))
    return seen


def cases(cand, P): return [dict(task=i, dataset=cand, x_m=P[i]["xyz"][0], y_m=P[i]["xyz"][1], z_m=P[i]["xyz"][2], observations=P[i]["n"]) for i in sorted(P)]


def m0_list(P):
    s = {k: [i for i in sorted(P) if P[i]["run"] == k] for k in ("Loop", "B", "C2")}
    pick = {k: [v[j] for j in np.linspace(0, len(v) - 1, 5).astype(int)] for k, v in s.items()}; first = s["B"][0]
    loop = [(c, LOOP / f"trace/position_{c['task']:05d}.npz") for c in cases("C0", P) if c["task"] in pick["Loop"]]
    meas = [(c, MEAS / f"position_{c['task'] - first:03d}.npz") for c in cases("meastraj", P) if c["task"] in pick["B"] + pick["C2"]]
    return loop + meas


def compare(P):
    rows = []
    for t, ref in m0_list(P):
        new = WORK / f"m0/trace/position_{t['task']:05d}.npz"
        with np.load(ref) as a, np.load(new) as b:
            eq = sorted(k for k in set(a.files) | set(b.files) if k in a.files and k in b.files and a[k].dtype == b[k].dtype and np.array_equal(a[k], b[k]))
            rows.append(dict(position=t["task"], run=P[t["task"]]["run"], anchor=T.ANCHORS[t["dataset"]], ref=str(ref), sha_ref=T.sha(ref), sha_new=T.sha(new), byte_identical=T.sha(ref) == T.sha(new),
                             unequal_fields=sorted((set(a.files) | set(b.files)) - set(eq)), exact_format="bin_path_offsets" in a.files))
    ok = all(r["byte_identical"] for r in rows)
    T.write(WORK / "m0/M0_COMPARE.json", dict(status="PASS" if ok else "FAIL", rows=rows)); print((WORK / "m0/M0_COMPARE.json").read_text()); return 0 if ok else 1


def run(assign, all_cases, out, native, worker):
    (out / "trace").mkdir(parents=True, exist_ok=True); (out / "failures").mkdir(exist_ok=True)
    while assign:
        try: T.tracer(False, assign, out, out / "trace", all_cases, native); return
        except Exception as e:
            bad = next(t for t in assign if not (out / f"trace/position_{t['task']:05d}.json").exists())
            with (out / f"failures/worker_{worker}.jsonl").open("a") as f: f.write(json.dumps(dict(task=bad["task"], error=f"{type(e).__name__}: {e}")) + "\n")
            assign = assign[assign.index(bad) + 1:]


def finish(cand, P, native):
    out = WORK / cand; C = cases(cand, P); rec, missing = [], []
    for t in C:
        p = out / f"trace/position_{t['task']:05d}.json"
        if p.exists() and all((r := T.read(p))[k] == v for k, v in t.items()) and T.sha(out / r["path"]) == r["sha256"]: rec.append(r)
        else: missing.append(t["task"])
    fails = [json.loads(l) for f in sorted((out / "failures").glob("*.jsonl")) for l in f.read_text().splitlines()]
    _, core, versions = T.runtime()
    files = [WORK / n for n in ("trace_multi.py", "run_multi.sh", "ALL_POSES.csv", "placement_log.csv")] + [Path(T.__file__), T.STATION / "M7_RT_CONFIG.json", T.STATION / "scene_f6/SCENE.json",
             *sorted((T.STATION / "scene_f6").glob("*.ply")), T.LEGACY / "run_f6_rt.py", Path(core.__file__), Path(core.P.__file__), *(Path("/original") / n for n in ("run_tb3_g1_pilot.py", "run_tb3_g8_pilot.py", "tb3_paths_near.py"))]
    T.write(out / "RUN_MANIFEST.json", dict(status="INCOMPLETE" if missing else "COMPLETE", candidate=cand, anchor_xyz_m=CAND[cand], tag_z_m=T.TAG_Z, image=T.IMAGE, completed_utc=T.utc_now(), versions=versions, python=platform.python_version(),
            locations=len(rec), missing_tasks=missing, failure_log=fails, los_count=sum(r["los"] for r in rec), exact_count=sum(r["fallback"] is not None for r in rec), sum_elapsed_s=sum(r["elapsed_s"] for r in rec),
            max_direct_distance_error_m=max((r["direct_distance_error_m"] for r in rec if r["los"]), default=None), solver_config=native, input_code_sha256={str(p): T.sha(p) for p in files}, receipts=rec))
    (out / "SERVER_SHA256SUMS").write_text("".join(f"{r['sha256']}  {r['path']}\n" for r in rec))
    print(json.dumps(dict(candidate=cand, done=len(rec), missing=len(missing), failures=len(fails), los=sum(r["los"] for r in rec)))); return 1 if missing else 0


p = argparse.ArgumentParser(); p.add_argument("kind", help="m0, all, 또는 --finish와 함께 후보 이름"); p.add_argument("--worker", type=int); p.add_argument("--workers", type=int); p.add_argument("--limit", type=int); p.add_argument("--finish", action="store_true")
a = p.parse_args(); native = T.config(); P = positions()
if a.finish: sys.exit(compare(P) if a.kind == "m0" else finish(a.kind, P, native))
if a.kind == "m0":
    C = [t for t, _ in m0_list(P)]; run(C[a.worker::a.workers], C, WORK / "m0", native, a.worker)
else:
    for cand in CAND:
        C = cases(cand, P); random.Random(20261213).shuffle(C); run(C[a.worker::a.workers][:a.limit], C, WORK / cand, native, a.worker)
