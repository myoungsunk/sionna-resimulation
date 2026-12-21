"""Probe timing of Loop txn 4022 from raw R30 tag_raw.rfb5 (path to CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip as argv[1])."""
import json, sys, zipfile, importlib.util
from pathlib import Path
spec = importlib.util.spec_from_file_location("lp", Path(__file__).resolve().parents[2] / "ports_compression/code/loop_probe_inclusion.py")
src = open(spec.origin).read().split("b = json.load")[0]; ns = {}; exec(src.replace("RAW, OUT = sys.argv[1], sys.argv[2]", ""), ns)
z = zipfile.ZipFile(sys.argv[1])
for n in sorted(x for x in z.namelist() if x.startswith("R30_drive/r30_b_loop3_rf/") and x.endswith("tag_raw.rfb5")):
    for ev in ns["rfb5_results"](z.read(n)):
        if ev["txn"] == 4022:
            print(n); print(json.dumps({k: v for k, v in ev.items() if k != "rx"}, default=str)[:600])
            for rx in ev["rx"]: print({k: rx.get(k) for k in ("type", "ctrl", "esp_us", "fp_index", "fp_dbm_uncorrected", "rx_dbm_uncorrected", "cir_pwr", "rxpacc", "cir_saturated_samples")})
