"""Cross-pol leakage of the dual-LP antenna pair from the VNA 2x2 switch sweep (raw_data_0724).
usage: python vna_xpol_calibrate.py <raw_data_0724 dir> <out dir>
Reads the LoS reference (S21, four switch states) and the Open sessions (S11 per tag-switch branch).
Port naming: p10/p11 = tag switch branches, p20/p21 = anchor switch branches. Strong (co) pairs: (p11,p20), (p10,p21).
b = S(p10,p20)/S(p11,p20) = leakage seen with anchor port p20; a = S(p11,p21)/S(p10,p21) = with anchor port p21.
Direct path gated +-1 ns, band 6.24-6.74 GHz. Tag-branch phase difference removed with the Open reflection (one way = half round trip).
The Two_short sessions are not used: in each, one port reflects 89 ps / 178 ps away from the others."""
import sys, glob, os, numpy as np, pandas as pd
R, OUT = sys.argv[1].rstrip("/") + "/", sys.argv[2]; os.makedirs(OUT, exist_ok=True)
def rd(f):
    a = np.loadtxt(f, comments=("!", "#")); return a[:, 0], {"s11": a[:, 1] + 1j * a[:, 2], "s21": a[:, 3] + 1j * a[:, 4], "s22": a[:, 7] + 1j * a[:, 8]}
def td(fr, s, zp=8):
    N = len(fr); df = fr[1] - fr[0]; return np.arange(zp * N) / (zp * N * df), np.fft.ifft(s * np.hanning(N), zp * N)
def gate(fr, s, t0, hw):
    N = len(fr); t, h = td(fr, s); w = np.hanning(N)
    return np.fft.fft(np.where(np.abs(t - t0) < hw, h, 0))[:N] / np.where(w > 0.05, w, np.nan)
def sess(pat): return sorted(glob.glob(R + pat))[0]
rows = []
for dist, op, los in [(1350, "*1350/Open*220459", "*1350/LoS*222143"), (1800, "*1800/Open*010442", "*1800/LoS*005842")]:
    F = {os.path.basename(f)[-11:-4]: rd(f) for f in sorted(glob.glob(sess(op) + "/*.s2p"))[:4]}
    ow = {}
    for side, key, states in [("tag", "s11", ("p10_p20", "p11_p20")), ("anchor", "s22", ("p10_p20", "p10_p21"))]:
        g = []
        for st in states:
            fr, S = F[st]; t, h = td(fr, S[key]); m = (t > 2e-9) & (t < t.max() / 2); k = np.argmax(np.abs(h) * m); g.append(gate(fr, S[key], t[k], 0.7e-9))
        band = (fr > 6.24e9) & (fr < 6.74e9); ratio = g[1] / g[0]
        slope = np.polyfit(fr[band], np.unwrap(np.angle(ratio[band])), 1)[0]; fc = fr[band].mean(); phc = np.angle(np.nanmean(ratio[band]))
        n = np.round((2 * np.pi * fc * slope / (2 * np.pi) - phc) / (2 * np.pi)); ow[side] = (phc + 2 * np.pi * n) / 2
    G = {}
    for f in sorted(glob.glob(sess(los) + "/*.s2p"))[:4]:
        fr, S = rd(f); G[os.path.basename(f)[-11:-4]] = S["s21"]
    t, h = td(fr, G["p11_p20"]); t0 = t[np.argmax(np.abs(h[: len(h) // 2]))]; band = (fr > 6.24e9) & (fr < 6.74e9)
    g = {s: gate(fr, v, t0, 1e-9) for s, v in G.items()}
    pw = {s: 10 * np.log10(np.nanmean(np.abs(v[band]) ** 2)) for s, v in g.items()}
    cr = lambda x, c: np.nanmean(g[x][band] * np.conj(g[c][band])) / np.nanmean(np.abs(g[c][band]) ** 2)
    b = cr("p10_p20", "p11_p20") * np.exp(1j * ow["tag"]); a = cr("p11_p21", "p10_p21") * np.exp(-1j * ow["tag"])
    rows.append(dict(d_mm=dist, xpd_p20_dB=pw["p11_p20"] - pw["p10_p20"], xpd_p21_dB=pw["p10_p21"] - pw["p11_p21"], co_imbalance_dB=pw["p11_p20"] - pw["p10_p21"],
                     branch_oneway_tag_deg=np.degrees(ow["tag"]), branch_oneway_anchor_deg=np.degrees(ow["anchor"]),
                     a_re=a.real, a_im=a.imag, a_abs=abs(a), a_deg=np.degrees(np.angle(a)), b_re=b.real, b_im=b.imag, b_abs=abs(b), b_deg=np.degrees(np.angle(b)),
                     antisym_re=((a - b) / 2).real, antisym_im=((a - b) / 2).imag, sym_abs=abs((a + b) / 2), sym_deg=np.degrees(np.angle((a + b) / 2)),
                     rotation_equiv_deg=np.degrees(np.arctan(((a - b) / 2).real))))
D = pd.DataFrame(rows); D.round(4).to_csv(OUT + "/vna_xpol_leakage.csv", index=False); print(D.round(3).T.to_string())
