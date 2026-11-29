"""Dense-RT CIR feature extraction with the frozen N1-N6 extractor (same SHA-256 checks), then DENSE_RT_OBS.csv.

usage: python3 dense_rt_extract.py RESULTS --feature-source FEATURE_PY --reference-frequencies FREQ_NPY
  RESULTS: completed RT results dir with FREQUENCIES_HZ.npy and cases/D<kk>_aB_m0/{SAMPLES.json, H_full.npy}
           (H_full: complex128, shape (n, n_freq, 2, 2), same as N1-N6)
  FEATURE_PY / FREQ_NPY: the same files passed to extract_n1_n6_cir.py for N1-N6.
Output: research/FG_V1_20261128/dense_rt/DENSE_RT_OBS.csv and DENSE_RT_EXTRACT_REPORT.json (refuses to overwrite).
"""
import argparse, csv, hashlib, json, runpy
from pathlib import Path
import numpy as np
from common import FGV1, I

N1N6 = Path(I) / "dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/code/extract_n1_n6_cir.py"
X = runpy.run_path(str(N1N6))           # load_extractor (SHA-checked), extract_batch, MEASURED
COLS = ("segment_id", "case", "route", "source_route", "bin", "pose_id", "global_pose_id", "s_m", "x_eval", "y_eval", "z_eval", "yaw_eval_rad",
        "s_fp", "range_m", "fp_tap", "valid")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("results", type=Path)
ap.add_argument("--feature-source", type=Path, required=True); ap.add_argument("--reference-frequencies", type=Path, required=True)
a = ap.parse_args()
extract, ref = X["load_extractor"](a.feature_source, a.reference_frequencies)
f = np.load(a.results / "FREQUENCIES_HZ.npy", allow_pickle=False)
if f.dtype != ref.dtype or not np.array_equal(f, ref): raise ValueError("RT frequency grid differs from frozen V1 grid")
out = FGV1 / "dense_rt" / "DENSE_RT_OBS.csv"
cases = []
with open(out, "x", newline="") as fh:
    w = csv.writer(fh); w.writerow(COLS)
    for folder in sorted((a.results / "cases").glob("D*_aB_m0")):
        S = json.loads((folder / "SAMPLES.json").read_text()); H = np.load(folder / "H_full.npy", mmap_mode="r", allow_pickle=False)
        if H.shape != (len(S), len(f), 2, 2) or H.dtype != np.complex128: raise ValueError(f"bad H shape/dtype {folder.name}: {H.shape} {H.dtype}")
        sid = int(folder.name[1:3])
        for i0 in range(0, len(S), 64):
            m = X["extract_batch"](extract, H[i0:i0 + 64], f)
            for k, s in enumerate(S[i0:i0 + 64]):
                w.writerow((sid, s["case"], s["route"], s["source_route"], s["bin"], s["pose_id"], s["global_pose_id"], s["s_m"],
                            s["x"], s["y"], s["z"], s["yaw"], m["s_fp"][k].item(), m["range_m"][k].item(), m["tap"][k].item(), bool(m["valid"][k])))
        cases.append(dict(case=folder.name, rows=len(S), samples_sha256=sha(folder / "SAMPLES.json"), h_full_sha256=sha(folder / "H_full.npy")))
rep = dict(status="PASS", rows=sum(c["rows"] for c in cases), cases=cases, frequencies_sha256=sha(a.results / "FREQUENCIES_HZ.npy"),
           extractor_sha256=sha(a.feature_source), adapter_sha256=sha(__file__), obs_sha256=sha(out), numpy=np.__version__)
(FGV1 / "dense_rt" / "DENSE_RT_EXTRACT_REPORT.json").write_text(json.dumps(rep, indent=1)); print(json.dumps(rep)[:400])
