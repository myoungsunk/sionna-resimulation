"""Sensitivity: in3 without the P8 session (README_KO in the bench package marks in3 as 16/17 passed, P8 excluded)."""
import glob, re, os, json, numpy as np, pandas as pd, sys
sys.argv = ["", "raw"]; exec(open("code/bench_compression.py").read().split("rec = []")[0].replace("ROOT = sys.argv[1].rstrip(\"/\") + \"/\"; OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True)", "ROOT='raw/'"))
rows = []
for f in sorted(glob.glob("raw/in3/**/rx_records.csv", recursive=True)):
    s = os.path.basename(os.path.dirname(f)); P = int(re.search(r"_P(\d)", s).group(1))
    d = pd.read_csv(f, encoding="utf-8-sig"); d = d[(d.cir_bytes == 3968) & (d.cir_crc_ok == True)]; k = np.floor(d.fp_index)
    d = d[(k >= 320) & (k <= 960) & d.type.isin(["A1", "A2", "B"])]
    fp = 10*np.log10((d.f1**2+d.f2**2+d.f3**2)/d.rxpacc**2)-113.77; rx = 10*np.log10(d.cir_pwr*2**17/d.rxpacc**2)-113.77
    rows.append(pd.DataFrame(dict(P=P, port=np.where(d.type=="B","B","A"), fp=fp.values, rx=rx.values)))
T = pd.concat(rows); T = T[T.P != 8]; T["fc"] = fp_recal(T.fp.values, T.rx.values)
out = {"rx_min_noP8": float(T.rx.min()), "rx_max_noP8": float(T.rx.max()), "n": len(T)}
for c in ["fp", "fc"]:
    G = T.groupby(["P", "port"])[c].median().unstack(); D = G.A - G.B; out[c + "_range"] = float(D.max() - D.min())
out["shrink_pct"] = 100*(1-out["fc_range"]/out["fp_range"]); json.dump(out, open("out/bench/in3_noP8.json","w")); print(out)
