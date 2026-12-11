"""Bind the validated B169 prediction partitions and merge their exact CSV values."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
import sys

root, scoped, out = map(Path, sys.argv[1:])
linux = root / "linux_r5" / "r5_audit"
groups = [
    (scoped / "hgb_full_R2_R4.csv", scoped / "hgb_vector_provenance.json",
     root / "run02_verify" / "b169_reproduction_audit.json", "source_audit_sha256"),
    (linux / "hgb_full_R5.csv", linux / "hgb_full_R5_provenance.json",
     linux / "b169_r5_linux_audit.json", "linux_audit_sha256"),
]
fields = ["case", "pose_id", "mu_s_hgb"]
case_counts = {"R2_aA_m0": 979, "R2_aA_m45": 979, "R2_aB_m0": 979,
               "R4_aA_m0": 742, "R4_aB_m0": 742, "R5_aA_m0": 1415, "R5_aB_m0": 1415}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

rows, partitions = [], []
for source, provenance, report, key in groups:
    meta = json.loads(provenance.read_text(encoding="utf-8"))
    audit = json.loads(report.read_text(encoding="utf-8"))
    assert sha(source) == meta["vector_sha256"] and sha(report) == meta[key]
    assert meta["original_run"] == 39544894508
    assert audit["historical_commit"] == "91d7adf40d92bf28269ee2bdbf308b4de4a100db"
    if key == "source_audit_sha256":
        assert all(r["status"] == "PASS" and r["repeat_01_sha256"] == r["repeat_02_sha256"]
                   for r in meta["per_case_evidence"].values())
    else:
        assert audit["status"] == "PASS" and all(s == "PASS" for s in audit["gates"].values())
    with source.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == fields
        part = list(reader)
    partitions.append({"vector_sha256": sha(source), "provenance_sha256": sha(provenance),
                       "audit_sha256": sha(report), "case_counts": dict(Counter(r["case"] for r in part)),
                       "vector_path": str(source), "audit_path": str(report)})
    rows.extend(part)
assert Counter(r["case"] for r in rows) == case_counts
assert all({int(r["pose_id"]) for r in rows if r["case"] == case} == set(range(n))
           for case, n in case_counts.items())
vector = out / "hgb_full_all.csv"
with vector.open("x", encoding="utf-8", newline="") as stream:
    writer = csv.DictWriter(stream, fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
info = {"original_run": 39544894508, "original_code_git_blob": "71b5ff561489c7ca5a4d46f733c122da918e173b",
        "source_partitions": partitions, "rows": len(rows), "vector_sha256": sha(vector),
        "prediction_provenance": "Original HGB pipeline reconstructed and verified against archived metrics. Archived prediction bytes unavailable.",
        "new_training": False}
with (out / "hgb_vector_provenance.json").open("x", encoding="utf-8", newline="\n") as stream:
    json.dump(info, stream, indent=2)
    stream.write("\n")
print(f"{len(rows)} predictions, {info['vector_sha256']}")
