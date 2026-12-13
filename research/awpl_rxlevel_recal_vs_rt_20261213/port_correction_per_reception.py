"""Per-reception FP correction by port, CURRENT vs PRIMARY / SENS, for the B and C2 drives (checks the README B-near sentence).

Reads the raw tag captures (tag_raw.rfb5, Git LFS, data/b_c2_r13_20261211 at b2438d9; SHA256 as pinned in drive_recal.py)
with the parser and curves of research/awpl_rxlevel_recal_mw_20261213/recal.py, rebuilds each transaction exactly as
drive_recal.py (ok txns, both ports received, mW mean per port), and checks the rebuilt s against rf_txn_<run>_recal.csv.
Zone and RT first-path levels come from drive_txn_vs_rt_firstpath.csv.

usage: python -I port_correction_per_reception.py <recal code dir> <b_c2_r13_20261211 dir> <dir with drive_txn_vs_rt_firstpath.csv> <out dir>
writes port_correction_per_reception.csv (run x zone x port x fp_unc band), port_level_per_txn_summary.csv (run x zone)
"""
import hashlib
import sys
from pathlib import Path
import numpy as np
import pandas as pd

CODE, DATA, TXD, OUT = (Path(a) for a in sys.argv[1:5])
sys.path.insert(0, str(CODE))
from recal import fp_current, fp_recal, rfb5_results   # noqa: E402

RAW = {
    "B": [(DATA / "RECOVERY_B_R13_20261211/capture/rf_stream/route_001/route_207603670/point_0001/attempt_01/tag_raw.rfb5",
           "6b010476f7c9e9c3fa06f453a5d69ef2d7343d1cc74d1d52ac4f5655d4e94b12"),
          (DATA / "RECOVERY_B_R13_20261211/capture/rf_stream/route_001.piece_0002/tag_raw.rfb5",
           "1f186f99aba5f09e742b0ef00c39d794f1d9dfdc68ead931437ad1008ee38561")],
    "C2": [(DATA / "C2/collection/capture/rf_stream/route_001/route_1489517081/point_0001/attempt_01/tag_raw.rfb5",
            "847238ff03ca36b8027dcc35d0f7a43e9a51d067168134665c23654b35fe5c14")],
}
MODES = ("CURRENT", "PRIMARY", "SENS")
TX = pd.read_csv(TXD / "drive_txn_vs_rt_firstpath.csv")
REC, TXS = [], []
for run, files in RAW.items():
    ev = {}
    for p, sha in files:
        b = p.read_bytes(); assert hashlib.sha256(b).hexdigest() == sha, p
        for e in rfb5_results(b):
            ev[e["txn"]] = e                       # later B piece supersedes, as drive_recal.py
    m = pd.read_csv(CODE / "out" / f"rf_txn_{run}_recal.csv"); m = m[(m.ok == True) & m.s_common_valid.astype(bool)]
    z = TX[TX.run == run].set_index("txn")
    for _, row in m.iterrows():
        t = int(row.txn); e = ev[t]; lev = {}
        for port in "AB":
            rx = [r for r in e["rx"] if r["type"][:1] == port and r.get("received") and r.get("fp_dbm") is not None]
            fp = np.array([r["fp_dbm_uncorrected"] for r in rx], float); lv = np.array([r["rx_dbm_uncorrected"] for r in rx], float)
            cor = {"CURRENT": fp_current(fp), "PRIMARY": fp_recal(fp, lv, "PRIMARY"), "SENS": fp_recal(fp, lv, "SENS")}
            for k in range(len(fp)):
                REC.append(dict(run=run, txn=t, zone=z.zone[t], port=port, fp_unc=fp[k], rx_unc=lv[k],
                                **{f"corr_{c}_db": cor[c][k] - fp[k] for c in MODES}))
            lev[port] = {c: 10 * np.log10(np.mean(10 ** (cor[c] / 10))) for c in MODES}
            lev[port]["unc"] = 10 * np.log10(np.mean(10 ** (fp / 10)))
        s = {c: round((10 ** (lev["A"][c] / 10) - 10 ** (lev["B"][c] / 10)) / (10 ** (lev["A"][c] / 10) + 10 ** (lev["B"][c] / 10)), 5) for c in MODES}
        TXS.append(dict(run=run, txn=t, zone=z.zone[t], **{f"{p}_{c}_dbm": lev[p][c] for p in "AB" for c in (*MODES, "unc")},
                        **{f"s_{c}_rebuilt": s[c] for c in MODES}, **{f"s_{c}": row[f"s_{c}"] for c in MODES},
                        rt_fp_AminusB_db=z.rt_fp_A_db[t] - z.rt_fp_B_db[t], s_rt_fp=z.s_rt_fp[t]))
R, T = pd.DataFrame(REC), pd.DataFrame(TXS)
for c in MODES:
    d = np.abs(T[f"s_{c}_rebuilt"] - T[f"s_{c}"]).max(); print(f"rebuilt s_{c} vs rf_txn_*_recal.csv: max |delta| {d:.2e}"); assert d < 1e-6
R["band"] = np.where(R.fp_unc > -88, "fp_unc > -88", "fp_unc <= -88")
rows = []
for keys, g in pd.concat([R, R.assign(band="all")]).groupby(["run", "zone", "port", "band"]):
    rows.append(dict(zip(["run", "zone", "port", "band"], keys), n_rec=len(g), fp_unc_mean=g.fp_unc.mean(), rx_unc_mean=g.rx_unc.mean(),
                     **{f"corr_{c}_mean_db": g[f"corr_{c}_db"].mean() for c in MODES}))
P = pd.DataFrame(rows); P.to_csv(OUT / "port_correction_per_reception.csv", index=False)
S = []
for keys, g in pd.concat([T, T.assign(zone="all")]).groupby(["run", "zone"]):
    r = dict(run=keys[0], zone=keys[1], n_txn=len(g), rt_fp_AminusB_db=g.rt_fp_AminusB_db.mean(), s_rt_fp_mean=g.s_rt_fp.mean())
    for c in (*MODES, "unc"):
        r[f"A_{c}_dbm"] = g[f"A_{c}_dbm"].mean(); r[f"B_{c}_dbm"] = g[f"B_{c}_dbm"].mean(); r[f"AminusB_{c}_db"] = (g[f"A_{c}_dbm"] - g[f"B_{c}_dbm"]).mean()
    for c in MODES:
        r[f"s_{c}_mean"] = g[f"s_{c}"].mean()
    S.append(r)
S = pd.DataFrame(S); S.to_csv(OUT / "port_level_per_txn_summary.csv", index=False)
pd.set_option("display.width", 250)
print(P.round(2).to_string()); print(S.round(3).T.to_string())
