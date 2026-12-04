"""Inventory of the raw RT channel data that VERIFY_LOS_PLAN.md needs (run on Snowball; reads headers only, changes nothing).
Specification: SNOWBALL_HANDOFF_LOS_DATA_CHECK.md.

usage:
  python3 snowball_los_data_check.py --set N=<DIR> --set SWEEP=<DIR> [--set R=<DIR>] [--set OFFICE=<DIR>]
                                     --output ../results/los_data_check [--depth 6] [--no-sha]
  Each --set names one data set and the folder that holds its RT results (the folder may hold several cases).

What it does, per set:
  walks the folder (to --depth), and for every .npy / .npz / .json / .csv / .csv.gz / .h5 / .pkl file records the relative
  path, size, and for arrays the shape and dtype read from the header (the array itself is not loaded);
  classifies each file by name into one of the items of the specification:
      FULL     full-channel frequency response            (h_full, hrf, *_full*)
      DIRECT   direct-path-only frequency response        (*direct*, *_los*, h_los, los_only, clean_h; not los_exists, not clean_hrf)
      LOSFLAG  per-pose flag that the direct path exists  (los_exists)
      PATHS    per-path list (delay, amplitude, type)     (*path*, *tau*, *mpc*)
      FREQ     frequency grid                             (freq*)
      SAMPLES  pose list                                  (samples*, *pose*)
      CONFIG   scene / RT settings                        (*config*, *scene*, *manifest*, *settings*)
  inside an .npz, each member array is classified by its own name the same way (e.g. the release corridor
  R*_B0_Full_10__evaluator.npz holds clean_H = direct-only, R*_B0_Full_10__online.npz holds Hrf = Full and clean_Hrf, which is
  NOT direct-only: its s equals Hrf; it is listed as FULL_ALIAS);
  computes sha256 of the FULL, DIRECT, LOSFLAG, PATHS, FREQ and SAMPLES files (skip with --no-sha);
  checks shapes: a FULL array is expected as (N, 257, 2, T) complex with T >= 1; a DIRECT array in the same folder must have
  the same shape; the expected N per set is listed in EXPECT below (a mismatch is reported, it does not stop the run).
Output (x mode, never overwritten): OUT/LOS_DATA_CHECK.json and a printed status table (FOUND / MISSING per set and item).
A name-based class is only a candidate: the report lists every file so that a wrong guess can be corrected by hand.
"""
import argparse, datetime, hashlib, json, platform, re, sys, zipfile
from pathlib import Path
import numpy as np

EXT = (".npy", ".npz", ".json", ".csv", ".csv.gz", ".h5", ".hdf5", ".pkl")
ITEMS = ["FULL", "DIRECT", "LOSFLAG", "PATHS", "FREQ", "SAMPLES", "CONFIG"]
CHANNEL = {"FULL", "DIRECT", "FULL_ALIAS"}
HASHED = {"FULL", "DIRECT", "LOSFLAG", "PATHS", "FREQ", "SAMPLES"}
RULES = [("LOSFLAG", r"los_?exists"),
         ("FULL_ALIAS", r"clean_?hrf"),
         ("DIRECT", r"direct|h_?los(?![a-z])|_los(?![a-z])|los_?only|clean_?h(?![a-z])"),
         ("FULL", r"h_?full|hrf|_full"),
         ("PATHS", r"path|tau|mpc"),
         ("FREQ", r"freq"),
         ("SAMPLES", r"sample|pose"),
         ("CONFIG", r"config|scene|manifest|setting")]
# expected number of poses per case (specification section 2); None = not fixed
EXPECT = {"N": {"N1": 953, "N2": 941, "N3": 1341, "N4": 1274, "N5": 918, "N6": 962},
          "SWEEP": {"total_rows": 7200, "stations": 200, "yaws": 36},
          "R": {"R2": 979, "R4": 742, "R5": 1415},
          "OFFICE": {"O01": 192, "O02": 207, "O03": 412},
          "OFFICE_SWEEP": {"total_rows": 1260, "stations": 35, "yaws": 36}}
N_F = 257


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def classify(rel):
    name = rel.lower()
    for item, pat in RULES:
        if re.search(pat, name):
            return item
    return None


def npy_header(f):
    version = np.lib.format.read_magic(f)
    shape, _, dtype = (np.lib.format.read_array_header_1_0(f) if version == (1, 0) else np.lib.format.read_array_header_2_0(f))
    return list(shape), str(dtype)


def describe(p):
    name = p.name.lower()
    try:
        if name.endswith(".npy"):
            with open(p, "rb") as f:
                shape, dtype = npy_header(f)
            return {"shape": shape, "dtype": dtype}
        if name.endswith(".npz"):
            arrays = {}
            with zipfile.ZipFile(p) as z:
                for member in z.namelist():
                    if member.endswith(".npy"):
                        with z.open(member) as f:
                            shape, dtype = npy_header(f)
                        arrays[member[:-4]] = {"shape": shape, "dtype": dtype}
            return {"arrays": arrays}
    except Exception as e:                          # unreadable header: report, do not stop
        return {"error": repr(e)}
    return {}


def walk(root, depth):
    out = []
    base = len(root.parts)
    for p in sorted(root.rglob("*")):
        if not p.is_file() or len(p.parts) - base > depth:
            continue
        if not p.name.lower().endswith(EXT):
            continue
        out.append(p)
    return out


def shape_notes(set_name, rec):
    """Checks on one FULL / DIRECT array record; returns a list of problems (empty = as expected)."""
    notes = []
    if "shape" in rec:
        cand = [(rec["shape"], rec["dtype"])]
    else:                                           # npz: only members that are channel-like by name or by a 257 axis
        cand = [(a["shape"], a["dtype"]) for k, a in rec.get("arrays", {}).items()
                if classify(k) in CHANNEL or N_F in a["shape"]]
    big = [(s, t) for s, t in cand if len(s) >= 3]
    if not big:
        return ["no channel-like array (>= 3 dimensions, or named as a channel)"]
    for s, t in big:
        if N_F not in s:
            notes.append(f"no axis of length {N_F} in {s}")
        if "complex" not in t:
            notes.append(f"dtype {t} is not complex")
    exp = EXPECT.get(set_name, {})
    for key, n in exp.items():
        if key in rec["path"] and big and big[0][0][0] != n:
            notes.append(f"{key}: first axis {big[0][0][0]}, expected {n}")
    return notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", action="append", default=[], metavar="NAME=DIR")
    ap.add_argument("--output", required=True)
    ap.add_argument("--depth", type=int, default=6)
    ap.add_argument("--no-sha", action="store_true")
    a = ap.parse_args()
    if not a.set:
        ap.error("give at least one --set NAME=DIR")
    report = {"spec": "SNOWBALL_HANDOFF_LOS_DATA_CHECK.md", "sets": {}}
    for spec in a.set:
        name, _, folder = spec.partition("=")
        root = Path(folder)
        entry = {"dir": str(root), "exists": root.is_dir(), "files": [], "status": {}, "problems": []}
        report["sets"][name] = entry
        if not entry["exists"]:
            entry["status"] = {i: "MISSING" for i in ITEMS}
            continue
        for p in walk(root, a.depth):
            rel = str(p.relative_to(root))
            rec = {"path": rel, "bytes": p.stat().st_size, "item": classify(p.name), **describe(p)}   # file name only
            if rec["item"] in HASHED and not a.no_sha:
                rec["sha256"] = sha256(p)
            if "arrays" in rec:                     # per-member classes inside an npz
                rec["member_items"] = {k: classify(k) for k in rec["arrays"]}
            if rec["item"] in CHANNEL:
                for note in shape_notes(name, rec):
                    entry["problems"].append(f"{rel}: {note}")
            entry["files"].append(rec)
        by_item = {i: [r for r in entry["files"] if r["item"] == i or i in r.get("member_items", {}).values()] for i in ITEMS}
        entry["status"] = {i: ("FOUND" if by_item[i] else "MISSING") for i in ITEMS}
        entry["counts"] = {i: len(by_item[i]) for i in ITEMS}
        # a DIRECT array must match the FULL array of the same folder
        full_by_dir = {str(Path(r["path"]).parent): r for r in by_item["FULL"] if "shape" in r}
        for r in by_item["DIRECT"]:
            f = full_by_dir.get(str(Path(r["path"]).parent))
            if f is not None and "shape" in r and r["shape"] != f["shape"]:
                entry["problems"].append(f"{r['path']}: shape {r['shape']} differs from {f['path']} {f['shape']}")
    report["manifest"] = {"utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "argv": sys.argv,
                          "host": platform.node(), "python": platform.python_version(), "numpy": np.__version__,
                          "script_sha256": sha256(__file__)}
    out = Path(a.output)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "LOS_DATA_CHECK.json", "x") as f:
        json.dump(report, f, indent=1)
    print(f"{'set':8s} " + " ".join(f"{i:8s}" for i in ITEMS))
    for name, entry in report["sets"].items():
        print(f"{name:8s} " + " ".join(f"{entry['status'][i]:8s}" for i in ITEMS))
        for note in entry["problems"]:
            print("   !", note)
    print("wrote", out / "LOS_DATA_CHECK.json")


if __name__ == "__main__":
    main()
