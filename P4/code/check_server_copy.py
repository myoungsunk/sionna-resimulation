"""sha256 of the copied traces vs the server run manifest. Writes runs/trace_sha_check.json."""
import hashlib, json
from pathlib import Path
D = Path(__file__).resolve().parents[1]; T = D / "server_trace/rt1"; rec = json.loads((T / "RUN_MANIFEST.json").read_text())["receipts"]
bad = sum(hashlib.sha256((T / r["path"]).read_bytes()).hexdigest() != r["sha256"] for r in rec)
(D / "runs/trace_sha_check.json").write_text(json.dumps(dict(n=len(rec), mismatch=bad))); print(len(rec), "traces,", bad, "mismatches"); assert bad == 0
