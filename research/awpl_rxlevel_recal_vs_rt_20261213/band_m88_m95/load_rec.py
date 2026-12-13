"""Dump per-reception (run, txn, zone, port, fp_unc, rx_unc) for B and C2, same selection as port_correction_per_reception.py."""
import hashlib, sys
from pathlib import Path
import numpy as np, pandas as pd
CODE, DATA, TXD, OUT = (Path(a) for a in sys.argv[1:5])
sys.path.insert(0, str(CODE))
from recal import rfb5_results
RAW = {"B": [(DATA / "RECOVERY_B_R13_20261211/capture/rf_stream/route_001/route_207603670/point_0001/attempt_01/tag_raw.rfb5", "6b010476f7c9e9c3fa06f453a5d69ef2d7343d1cc74d1d52ac4f5655d4e94b12"),
             (DATA / "RECOVERY_B_R13_20261211/capture/rf_stream/route_001.piece_0002/tag_raw.rfb5", "1f186f99aba5f09e742b0ef00c39d794f1d9dfdc68ead931437ad1008ee38561")],
       "C2": [(DATA / "C2/collection/capture/rf_stream/route_001/route_1489517081/point_0001/attempt_01/tag_raw.rfb5", "847238ff03ca36b8027dcc35d0f7a43e9a51d067168134665c23654b35fe5c14")]}
TX = pd.read_csv(TXD / "drive_txn_vs_rt_firstpath.csv"); REC = []
for run, files in RAW.items():
    ev = {}
    for p, sha in files:
        b = p.read_bytes(); assert hashlib.sha256(b).hexdigest() == sha
        for e in rfb5_results(b): ev[e["txn"]] = e
    m = pd.read_csv(CODE / "out" / f"rf_txn_{run}_recal.csv"); m = m[(m.ok == True) & m.s_common_valid.astype(bool)]
    z = TX[TX.run == run].set_index("txn")
    for t in m.txn.astype(int):
        for r in ev[t]["rx"]:
            if r["type"][:1] in "AB" and r.get("received") and r.get("fp_dbm") is not None:
                REC.append(dict(run=run, txn=t, zone=z.zone[t], port=r["type"][:1], fp_unc=r["fp_dbm_uncorrected"], rx_unc=r["rx_dbm_uncorrected"],
                                rt_AmB=z.rt_fp_A_db[t] - z.rt_fp_B_db[t], s_rt=z.s_rt_fp[t]))
pd.DataFrame(REC).to_pickle(OUT / "drive_receptions.pkl"); print(len(REC))
