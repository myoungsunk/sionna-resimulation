"""Build the FG-V1 verification package index: package_20261201/MANIFEST.json and DATA_INPUTS.md.
Nothing is copied or moved: code and results stay where they are (committed); this writes an index with sha256 for every
committed code/result file, the git commit, and the provenance of the external inputs that are NOT committed
(LFS-fetched or locally generated). usage: python3 code/build_package.py  (from research/FG_V1_20261128)
"""
import os, json, hashlib, subprocess, datetime, glob
from pathlib import Path

FG = Path(__file__).resolve().parent.parent; REPO = FG.parents[1]; PK = FG / "package_20261201"; PK.mkdir(exist_ok=True)
I = REPO / "research/G1_PACKET_EKF_20261114/CHAR_002/S2_EKF/INTEGRITY_DIAG_001"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
git = lambda *a: subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True).stdout.strip()
tracked = set(git("ls-files", str(FG.relative_to(REPO))).splitlines())
lfs = set(l.split(" ", 2)[-1].strip() for l in git("lfs", "ls-files").splitlines() if l)


def entry(p):
    rel = str(Path(p).resolve().relative_to(REPO)); st = os.stat(p)
    return dict(path=rel, bytes=st.st_size, sha256=sha(p), git_tracked=rel in tracked or bool(git("ls-files", rel)), lfs=rel in lfs)


files = dict(code=[entry(p) for p in sorted(glob.glob(str(FG / "code/*"))) if os.path.isfile(p) and not p.endswith(".pyc")],
             workflows=[entry(p) for p in sorted(glob.glob(str(REPO / ".github/workflows/fgv1-*.yml")))],
             plans=[entry(p) for p in sorted(glob.glob(str(FG / "*.md")))],
             results_top=[entry(p) for p in sorted(glob.glob(str(FG / "results/*.json")))])
runs = {}
for sub in ["stageH/runs", "stageC", "stageV", "stageS", "corr_check", "stageU"]:
    ps = [p for p in sorted(glob.glob(str(FG / "results" / sub / "**/*"), recursive=True)) if os.path.isfile(p)]
    if ps:
        h = hashlib.sha256()
        for p in ps: h.update(sha(p).encode())
        runs[sub] = dict(n_files=len(ps), bytes=sum(os.stat(p).st_size for p in ps), sha256_of_file_hashes=h.hexdigest(),
                         untracked=[str(Path(p).relative_to(REPO)) for p in ps if not git("ls-files", str(Path(p).relative_to(REPO)))][:20])
inputs = [
    ("route observations (RT, N1-N6)", I / "dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"),
    ("200-station yaw sweep (RT)", I / "dist_unc_m8/step3_sweep/dev_02/code/SWEEP_FEATURES.csv.gz"),
    ("FFD bank +45", FG / "native/LP_plus45_bank.npz"), ("FFD bank -45", FG / "native/LP_minus45_bank.npz"),
]
inputs += [(f"packets_n {Path(p).parent.name}/{Path(p).name}", Path(p)) for p in sorted(glob.glob(str(FG / "packets_n/*/*.npz")) + glob.glob(str(FG / "packets_n/B0/seed1[045]/*.npz")))]
inp = []
for label, p in inputs:
    if p.exists():
        e = entry(p); e["label"] = label; inp.append(e)
    else:
        inp.append(dict(label=label, path=str(p.relative_to(REPO)), missing=True, required_action="fetch via git lfs / setup.sh / stage2_prep_packets.py"))
man = dict(package="FG-V1 verification package 2026-12-01", branch=git("rev-parse", "--abbrev-ref", "HEAD"), commit=git("rev-parse", "HEAD"),
           built_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), files=files, result_dirs=runs, external_inputs=inp,
           note="packets_n, native/ (FFD banks, base.json), sur/, traces/ are local and not committed (rebuild: code/setup.sh, code/stage2_prep_packets.py, "
                "code/gen_grid.py). LFS inputs under research/G1_PACKET_EKF_20261114 are referenced by sha256, never re-committed from this folder.")
json.dump(man, open(PK / "MANIFEST.json", "w"), indent=1)
L = ["# 외부 입력 데이터 (이 폴더에 커밋하지 않음)", "", f"commit `{man['commit'][:8]}` 기준, `code/build_package.py`가 생성.", "",
     "| 입력 | 경로 | 크기 | sha256 (앞 16자) | git 추적 | LFS |", "|---|---|---|---|---|---|"]
for e in inp:
    L.append(f"| {e['label']} | `{e['path']}` | " + ("MISSING | – | – | – |" if e.get("missing") else f"{e['bytes']:,} | `{e['sha256'][:16]}` | {e['git_tracked']} | {e['lfs']} |"))
L += ["", "재생성: `code/setup.sh`(native FFD bank, base.json) → `code/stage2_prep_packets.py`(packets_n) → 각 stage 스크립트. 상세 명령은 REPRO.md."]
open(PK / "DATA_INPUTS.md", "w").write("\n".join(L) + "\n")
print("code", len(files["code"]), "results_top", len(files["results_top"]), "result dirs", {k: v["n_files"] for k, v in runs.items()}, "inputs", len(inp),
      "missing", sum(1 for e in inp if e.get("missing")), "untracked results", {k: len(v["untracked"]) for k, v in runs.items()})
