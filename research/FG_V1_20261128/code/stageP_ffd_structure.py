"""Stage P: what the antenna FFD says about the structure a reference model for h_s needs (exploratory diagnostic; uses the FFD,
so none of this is a fit input of the SWB models).
  1. azimuth harmonics |c_m(theta)| of the port +45 / -45 far field at the centre frequency (patch structure)
  2. h_FFD reproduced from the banks (wideband CIR, native30 FP tap) on the centre-line sweep stations
  3. the same banks read three other ways: centre-frequency narrowband s, band-power s, peak-tap s
  4. mechanism: band-power s shifted in atanh by -(d ln g/dt at the 30 % point) x (group delay +45 - -45)
  5. capacity of truncated harmonic sets (exact in frequency / one delay per term / no dispersion), wideband FP tap
  6. narrowband exact-pattern s on N1-N6
Output (x mode): results/stageP/STAGEP_FFD_STRUCTURE.json.  Needs the two LFS banks (about 0.5 GB in memory).
"""
import json
import numpy as np
from stageP_common import *

MS = np.arange(-4, 5)


def load_banks():
    B = {}
    for nm, p in BANKS.items():
        z = np.load(p)
        assert np.allclose(z["freqs_hz"], FREQ) and z["e_theta"].shape == (NF, 181, 361)
        B[nm] = (z["e_theta"], z["e_phi"])
    return B


def harmonics(B):
    """c_m(f, theta) for m = -4..4, e(phi) = sum c_m e^{i m phi} on the 1-degree grid (phi from -180 deg, seam dropped)"""
    C = {}
    for nm, comps in B.items():
        C[nm] = []
        for e in comps:
            Fh = np.fft.fft(e[:, :, :-1], axis=2) / 360.0
            C[nm].append(np.stack([Fh[:, :, m % 360] * np.exp(1j * m * np.pi) for m in MS], -1).astype(np.complex64))
    return C


def pattern_from(C, nm, mset):
    idx = [int(np.where(MS == m)[0][0]) for m in mset]
    def pat(th, ph):
        tt = np.clip(np.degrees(th), 0, 180 - 1e-9); it = np.floor(tt).astype(int); wt = tt - it
        out = []
        for cm in C[nm]:
            c = (1 - wt)[None, :, None] * cm[:, it][:, :, idx] + wt[None, :, None] * cm[:, it + 1][:, :, idx]
            out.append(np.einsum("fnm,nm->fn", c, np.exp(1j * np.outer(ph, np.array(mset)))))
        return out
    return pat


def bank_pattern(B, nm):
    def pat(th, ph):
        tt = np.clip(np.degrees(th), 0, 180 - 1e-9); pp = (np.degrees(ph) + 180) % 360
        it = np.floor(tt).astype(int); ip = np.floor(pp).astype(int); wt = tt - it; wp = pp - ip
        out = []
        for e in B[nm]:
            a = e[:, it, ip]; b = e[:, it, ip + 1]; c = e[:, it + 1, ip]; d = e[:, it + 1, ip + 1]
            out.append(((1 - wt) * ((1 - wp) * a + wp * b) + wt * ((1 - wp) * c + wp * d)).astype(complex))
        return out
    return pat


def channel(G, patp, patm):
    """(N, 257, 2) received spectra of the two tag ports, anchor port +45, same frame conventions as source_model.py"""
    k = G["k"]; c, s = G["c"], G["s"]
    tha, pha, ta, pa = sph(k @ RA); et, ep = patp(tha, pha)
    E = (et[..., None] * ta[None] + ep[..., None] * pa[None]) @ RA.T
    dlt = np.stack([-(c * k[:, 0] + s * k[:, 1]), -(-s * k[:, 0] + c * k[:, 1]), -k[:, 2]], 1)
    tht, pht, tt, pt = sph(dlt)
    El = np.stack([c * E[..., 0] + s * E[..., 1], -s * E[..., 0] + c * E[..., 1], E[..., 2]], -1)
    delay = np.exp(-2j * np.pi * (FREQ - FREQ[0])[:, None] * G["dist"][None] / C0) / FREQ[:, None]
    H = []
    for pat in (patp, patm):
        a, b = pat(tht, pht); h = a[..., None] * tt[None] + b[..., None] * pt[None]
        H.append(np.sum(h * El, -1) * delay)
    return np.stack(H, -1).transpose(1, 0, 2)


def readings(H):
    cir = np.fft.ifft(H * WIN[None, :, None], n=NT, axis=1) * NF
    pw = np.abs(cir) ** 2; i = np.arange(len(H))
    pk = pw.sum(2).argmax(1); q = pw[i, pk]
    bp = (np.abs(H) ** 2).sum(1)
    return s_fp_from_cir(cir), (q[:, 0] - q[:, 1]) / q.sum(1), (bp[:, 0] - bp[:, 1]) / bp.sum(1)


def main():
    OUT.mkdir(parents=True, exist_ok=True); fo = OUT / "STAGEP_FFD_STRUCTURE.json"
    if fo.exists():
        raise SystemExit(f"exists, not overwritten: {fo}")
    sw, n = load(); centre = station_sets(sw)["K40"]; nn = n[~n.late]
    B = load_banks(); C = harmonics(B); res = {"note": "diagnostic from the FFD; not an input of the SWB fits"}
    # 1. harmonic table at the centre frequency, relative to |E| at boresight of port +45
    ref = float(np.sqrt(np.abs(B["LP_plus45"][0][128, 0]) ** 2 + np.abs(B["LP_plus45"][1][128, 0]) ** 2).mean())
    res["harmonics_centre_f"] = {nm: {comp: {str(t): {f"m{m}": round(float(abs(C[nm][ic][128, t, j]) / ref), 4) for j, m in enumerate(MS)}
                                             for t in (0, 10, 20, 30, 45, 60, 75, 85)}
                                      for ic, comp in enumerate(("e_theta", "e_phi"))} for nm in C}
    # 2-3. reproduce h_FFD and read the banks other ways
    Gc = geo(centre.x_eval, centre.y_eval, centre.yaw_rad); rb = centre.rb.to_numpy(); hf = centre.h_ffd.to_numpy()
    H = channel(Gc, bank_pattern(B, "LP_plus45"), bank_pattern(B, "LP_minus45"))
    sfp, spk, sbp = readings(H)
    res["reproduce_h_ffd_max_abs"] = float(np.abs(sfp - hf).max())
    res["centre_rms_vs_h_ffd"] = {"peak_tap": rms_by_bin(spk - hf, rb), "band_power": rms_by_bin(sbp - hf, rb)}
    def nb(G, fi):
        Bn = {nm: tuple(e[fi:fi + 1] for e in B[nm]) for nm in B}
        Hn = channel(G, bank_pattern(Bn, "LP_plus45"), bank_pattern(Bn, "LP_minus45"))[:, 0]
        q = np.abs(Hn) ** 2; return (q[:, 0] - q[:, 1]) / q.sum(1)
    res["centre_rms_vs_h_ffd"]["narrowband_centre_f"] = rms_by_bin(nb(Gc, 128) - hf, rb)
    # 4. mechanism: inter-port group delay at the leading edge
    w = 2 * np.pi * FREQ; ph = np.unwrap(np.angle(H), axis=1); dph = np.diff(ph, axis=1) / (w[1] - w[0])
    wt = np.abs(H[:, 1:]) * np.abs(H[:, :-1]); tau = -(dph * wt).sum(1) / wt.sum(1); dtau = tau[:, 0] - tau[:, 1]
    g = np.abs(gtab(np.arange(-8, 0.0005, 0.001))); g /= np.abs(GT).max(); i30 = int(np.argmax(g >= 0.3))
    kslope = float(np.gradient(np.log(g), 0.001 * DT * 1e-9)[i30])
    pred = np.tanh(np.arctanh(np.clip(sbp, -0.999999, 0.999999)) - kslope * dtau)
    res["delay_mechanism"] = {"dlng_dt_at_30pct_per_ns": kslope * 1e-9, "dtau_ps_rms": rms_by_bin(dtau * 1e12, rb),
                              "band_power_plus_delay_shift_rms_vs_h_ffd": rms_by_bin(pred - hf, rb)}
    # 5. capacity of truncated harmonic sets
    cap = {}
    def variant(kind):
        if kind == "exact":
            return C
        out = {}
        for nm in C:
            out[nm] = []
            for cm in C[nm]:
                c = cm.astype(complex); c0 = c[128]
                ph_ = np.unwrap(np.angle(c), axis=0); d_ = np.diff(ph_, axis=0) / (w[1] - w[0]); wt_ = np.abs(c[1:]) * np.abs(c[:-1])
                t_ = -(d_ * wt_).sum(0) / np.maximum(wt_.sum(0), 1e-30)
                if kind == "delay":
                    out[nm].append((c0[None] * np.exp(-2j * np.pi * (FREQ - FREQ[128])[:, None, None] * t_[None])).astype(np.complex64))
                else:
                    out[nm].append(np.broadcast_to(c0[None], c.shape).astype(np.complex64))
        return out
    for kind in ("exact", "delay", "no_dispersion"):
        Cv = variant(kind)
        for mset in ([-4, -3, -2, -1, 0, 1, 2, 3, 4], [-3, -1, 0, 1, 3], [-1, 0, 1], [-1, 1]):
            Hv = channel(Gc, pattern_from(Cv, "LP_plus45", mset), pattern_from(Cv, "LP_minus45", mset))
            cap[f"{kind}|m{mset}"] = rms_by_bin(readings(Hv)[0] - hf, rb)
            print(kind, mset, cap[f"{kind}|m{mset}"], flush=True)
    res["capacity_centre_rms_vs_h_ffd"] = cap
    # 6. narrowband exact pattern on N1-N6
    Gn = geo(nn.x_eval, nn.y_eval, nn.yaw_eval_rad)
    res["N_narrowband_exact_rms_vs_h_ffd"] = rms_by_bin(nb(Gn, 128) - nn.h_s.to_numpy(), nn.rb.to_numpy())
    res["N_e_s_rms"] = rms_by_bin(nn.e_s, nn.rb.to_numpy())
    res["manifest"] = manifest(__file__, BANKS.values())
    with open(fo, "x") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({k: res[k] for k in ("reproduce_h_ffd_max_abs", "centre_rms_vs_h_ffd", "delay_mechanism", "N_narrowband_exact_rms_vs_h_ffd")}, indent=1))


if __name__ == "__main__":
    main()
