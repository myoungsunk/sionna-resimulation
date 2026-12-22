import json, hashlib, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; P3 = ROOT / "P3"; REPO = ROOT.parents[1]
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
info = json.loads((P3 / "run_info.json").read_text(encoding="utf-8")); bad = 0; n = 0
for sec, base in (("input_sha256", REPO), ("script_sha256", P3), ("output_sha256", P3)):
    for k, v in info[sec].items():
        n += 1; p = base / k
        if not p.exists(): print("MISSING", sec, k); bad += 1
        elif sha(p) != v: print("MISMATCH", sec, k); bad += 1
srv = info["rt"]["server_files_sha256"]
for k, v in srv.items():
    p = P3 / "runs" / k
    if not p.exists(): p = P3 / "code" / k if (P3 / "code" / k).exists() else P3 / "runs" / k
    n += 1
    if not p.exists(): print("MISSING local copy of server file", k); bad += 1
    elif sha(p) != v: print("MISMATCH server", k); bad += 1
txt = {l.split()[1]: l.split()[0] for l in (P3 / "runs/server_sha256.txt").read_text().splitlines()}
print("server_sha256.txt == run_info:", txt == srv, len(txt))
print("ref pattern_apply local == server ref:", sha(P3 / "code/ref/pattern_apply.py") == [v for k, v in info["rt"]["reference_code_sha256"].items() if k.endswith("pattern_apply.py")][0])
listed = set(info["output_sha256"]) | set(info["script_sha256"])
for p in sorted(P3.rglob("*")):
    r = p.relative_to(P3).as_posix()
    if p.is_file() and r not in listed and not r.startswith(("runs/full/", "runs/gate/", "runs/pilot/")): print("not hashed in run_info:", r)
print("checked", n, "bad", bad)
