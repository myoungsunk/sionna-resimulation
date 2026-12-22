"""P3 distortion analysis. RT output: per-path channels Hd, Hr. Synthesized: multiplier a on Hr (size and phase)."""
from multiprocessing import Pool
import json, sys, time
import numpy as np, pandas as pd
import p3lib as L

BETA = np.arange(16) * 22.5
RHO = np.array([.05, .1, .2, .3, .5, .7, 1, 1.5, 2, 3, 5])
RHO_TAUS = (0.4, 0.8, 1.2, 1.6, 2.0, 3.0, 6.0)
RUNS = L.P3 / "runs"
KEYS = ["cond", "group", "geom", "material", "r", "phi", "tau_ns"]


NTAP = 120   # taps 0..119 = 0..59.8 ns; both paths arrive within 25 ns, checked against fp_proxy per condition


def cir(h):
    return np.fft.ifft(h * np.hanning(257)[None, :, None], n=1028, axis=1)[:, :NTAP] * 257


def le(c):
    """fp_proxy's rule on precomputed CIRs (IFFT is linear in the paths). c: (..., tap, port) -> s, tap."""
    m = abs(c)
    strong = m.max(axis=-2).argmax(axis=-1)
    ref = np.take_along_axis(m, strong[..., None, None], axis=-1)[..., 0]
    first = (ref >= 0.30 * ref.max(axis=-1, keepdims=True)).argmax(axis=-1)
    return power_s(np.take_along_axis(m, first[..., None, None], axis=-2)[..., 0, :]**2), first


def power_s(p):
    return (p[..., 1] - p[..., 0]) / p.sum(-1)


def init():
    global BANKS, T, COND
    BANKS, T = L.load_banks(), L.load_traces(RUNS / "full")
    COND = pd.read_csv(RUNS / "conditions.csv").set_index("cond")


def one(i):
    c = int(T["cond"][i]); q = COND.loc[c]
    if q.geom == "none":
        return [], None, None
    Hd, Hr = L.path_channels(BANKS, T["jones"][i], T["node"], T["tau"][i], T["ang"][i], L.PSI)
    rho0 = float(np.sqrt((abs(Hr)**2).sum() / (abs(Hd)**2).sum()))
    cd, cr = cir(Hd), cir(Hr); s0, t0 = le(cd); f0 = L.fit(s0)
    m0 = power_s(abs(Hd[:, L.MID])**2)
    sr = le(cr)[0]; fr = L.fit(sr)                    # polarization seen by the reflected path alone
    for ours, h in ((s0, Hd), (sr, Hr), (le(cd + cr)[0], Hd + Hr), (le(cd + 1j * .3 / rho0 * cr)[0], Hd + 1j * .3 / rho0 * Hr)):
        assert abs(ours - L.s_le(h)).max() < 1e-9, c          # identical to the original detector
    head = dict(cond=c, group=q.group, geom=q.geom, material=q.material, r=q.r, phi=q.phi, tau_ns=q.tau_ns)
    base = head | dict(rho_nat=rho0, b_los=f0[0], eta_los=f0[1], psi0_los=f0[2], u_los=np.sqrt((f0[3]**2).mean()),
                       eta_refl=fr[1], psi0_refl=fr[2], dpsi_refl=(fr[2] - f0[2] + 90) % 180 - 90,
                       tap_lead_ns=float(np.median((T["tau"][i, 0] - t0 / (1028 * 1.95e6)) * 1e9)))
    jobs = [("rt", rho0, 0.0)]
    if q.group in ("main", "f6dim"):
        jobs += [("nat", rho0, b) for b in BETA]
    if q.group == "main":
        jobs += [("rho0.3", .3, b) for b in BETA]
        if any(abs(q.tau_ns - x) < 1e-9 for x in RHO_TAUS):
            jobs += [("sweep", x, b) for x in RHO for b in BETA]
    if q.group == "fine" and c == fine_start(c):
        jobs += [("synth", rho0, -b) for b in BETA]
    rows = []
    for k in range(0, len(jobs), 16):
        part = jobs[k:k + 16]
        a = np.array([x / rho0 * np.exp(1j * np.deg2rad(b)) for _, x, b in part])
        w = a[:, None, None, None]
        ss, tt = le(cd[None] + w * cr[None])
        led = L.distortion(ss, s0)
        late = ((tt - t0) > 1).mean(1)
        mid = L.distortion(power_s(abs(Hd[None, :, L.MID] + a[:, None, None] * Hr[None, :, L.MID])**2), m0)
        inc = L.distortion(power_s(abs(Hd[:, L.MID])**2 + abs(a[:, None, None] * Hr[None, :, L.MID])**2), m0)
        for j, (kind, x, b) in enumerate(part):
            rows.append(dict(cond=c, kind=kind, rho=x, beta=b, late_frac=late[j]) | {n: v[j] for n, v in led.items()}
                        | {"mid_" + n: mid[n][j] for n in ("db", "deta", "dpsi0", "ds_rms", "eta")}
                        | {"inc_" + n: inc[n][j] for n in ("deta", "dpsi0", "ds_rms")})
    return rows, base, s0


def fine_start(c):
    q = COND.loc[c]
    g = COND[(COND.group == "fine") & (COND.geom == q.geom) & (COND.r == q.r)]
    return min(g.index[abs(g.tau_ns - t).to_numpy().argmin()] for t in (.6, 1.2, 1.8) if 0 <= q.tau_ns - t < .16)


if __name__ == "__main__":
    start = time.time(); init(); n = len(T["cond"])
    assert n == len(COND)
    with Pool(8, initializer=init) as pool:
        res = pool.map(one, range(n), chunksize=8)
    base = pd.DataFrame([r[1] for r in res if r[1]]); rows = pd.DataFrame([x for r in res for x in r[0]])
    # Gate 2: the direct path inside the reflector scenes equals the direct FFD evaluation (theory-lane code).
    import meas_ffd_forward as M
    bank = M._DirectBank([L.BANK_DIR / f"{p}_bank.npz" for p in M.PORTS], "npz_257"); worst = 0.0
    seen = {}
    for r in res:
        if r[1]: seen.setdefault((r[1]["r"], r[1]["phi"]), []).append(r[2])
    for (r, phi), s in seen.items():
        st = np.column_stack((np.full(72, 5.3564 + r * np.cos(np.deg2rad(phi))), np.full(72, r * np.sin(np.deg2rad(phi))), np.deg2rad(L.PSI)))
        worst = max(worst, float(abs(np.array(s) - bank.q_map(st)).max()))
    gate = dict(direct_vs_ffd_max_abs=worst, n_condition=len(base), status="PASS" if worst < 1e-4 else "FAIL")
    (RUNS / "direct_vs_ffd.json").write_text(json.dumps(gate, indent=1)); print(gate)
    base.to_csv(RUNS / "conditions_base.csv", index=False, float_format="%.6g")
    rows.merge(base, on="cond").to_csv(RUNS / "distortion_all.csv.gz", index=False, float_format="%.6g")
    print(len(rows), "rows", round(time.time() - start), "s")
