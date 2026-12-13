"""Bench power sweep: chip first-path power vs first-path metrics recomputed from the raw CIR, per port.
usage: python bench_fp_recompute.py <dir with extracted bench sets in3 in4 in5> <out csv>
Levels are 10log10(.../rxpacc^2) without the dBm constant. A_ = port A level, d_ = port A minus port B (dB), median over sessions of a TX step."""
import sys, glob, os, re, numpy as np, pandas as pd
R, OUT = sys.argv[1].rstrip("/") + "/", sys.argv[2]
def load(S):
    d = pd.read_csv(S + "/rx_records.csv"); raw = np.fromfile(S + "/cir_iq.bin", dtype="<i2"); d = d[(d.cir_bytes == 3968) & (d.cir_crc_ok == True)]; out = []
    for _, c in d.iterrows():
        o = int(c.cir_offset) // 2; x = raw[o:o + 1984].astype(float).reshape(-1, 2); p = x[:, 0] ** 2 + x[:, 1] ** 2; k = int(np.floor(c.fp_index)); N = c.rxpacc
        if k < 50 or k > 960: continue
        nz = np.median(p[k - 300:k - 20]); w = p[k - 3:k + 13]; pk = w.max(); ipk = k - 3 + w.argmax()
        out.append(dict(txn=c.txn, type=c.type, lead=ipk - c.fp_index, chip_fp=10 * np.log10((c.f1 ** 2 + c.f2 ** 2 + c.f3 ** 2) / N ** 2), chip_rx=10 * np.log10(c.cir_pwr * 2 ** 17 / N ** 2),
                        chip_fp_cor=c.fp_dbm, chip_rx_cor=c.rx_dbm, cir_peak=10 * np.log10(pk / N ** 2), cir_win=10 * np.log10(max(p[k - 2:k + 11].sum() - 13 * nz, 1) / N ** 2),
                        cir_tot=10 * np.log10(max(p.sum() - len(p) * nz, 1) / N ** 2), cir_first3=10 * np.log10(p[ipk - 1:ipk + 2].sum() / N ** 2), noise=10 * np.log10(nz / N ** 2), pk_amp=np.sqrt(pk)))
    return pd.DataFrame(out)
rows = []
for ds in ["in3", "in4", "in5"]:
    for f in sorted(glob.glob(R + ds + "/**/rx_records.csv", recursive=True)):
        S = os.path.dirname(f); m = re.search(r"_P(\d)", os.path.basename(S))
        if not m: continue
        T = load(S)
        if len(T) == 0: continue
        A = T[T.type.isin(["A1", "A2"])].groupby("txn").mean(numeric_only=True); B = T[T.type == "B"].set_index("txn"); j = A.join(B, lsuffix="_A", rsuffix="_B", how="inner"); r = dict(ds=ds, P=int(m.group(1)), n=len(j))
        for q in ["chip_fp", "chip_fp_cor", "chip_rx", "chip_rx_cor", "cir_peak", "cir_first3", "cir_win", "cir_tot"]: r["A_" + q] = j[q + "_A"].median(); r["d_" + q] = (j[q + "_A"] - j[q + "_B"]).median()
        r.update(lead_A=j.lead_A.median(), lead_B=j.lead_B.median(), pkamp_A=j.pk_amp_A.median(), pkamp_B=j.pk_amp_B.median(), snrB_peak=(j.cir_peak_B - j.noise_B).median()); rows.append(r)
pd.DataFrame(rows).groupby(["ds", "P"]).median(numeric_only=True).reset_index().round(3).to_csv(OUT, index=False)
