"""One position: per-path table and distortion of path groups, from an existing trace."""
import numpy as np
import p4lib as P
L = P.L3
BETA = np.exp(1j * np.deg2rad(np.arange(16) * 22.5))


def basis_fit(s, psi):
    B = np.column_stack((np.ones(len(psi)), np.cos(2 * np.deg2rad(psi)), np.sin(2 * np.deg2rad(psi))))
    c = s @ B / np.array([len(psi), len(psi) / 2, len(psi) / 2])
    return c[..., 0], np.hypot(c[..., 1], c[..., 2]), np.rad2deg(np.arctan2(c[..., 2], c[..., 1])) / 2, s - c @ B.T


def distortion(s, s0, psi):
    """Same decomposition as P3 p3lib.distortion, for any uniform psi grid."""
    b0, e0, p0, u0 = basis_fit(s0, psi); b, e, p, u = basis_fit(s, psi)
    d = (p - p0 + 90) % 180 - 90
    r = dict(db=b - b0, deta=e - e0, dpsi0=d, du_rms=np.sqrt(((u - u0)**2).mean(-1)), ds_rms=np.sqrt(((s - s0)**2).mean(-1)), eta=e,
             dC=e * np.cos(2 * np.deg2rad(d)) - e0, dT=e * np.sin(2 * np.deg2rad(d)))
    assert np.allclose(r["db"]**2 + (r["dC"]**2 + r["dT"]**2) / 2 + r["du_rms"]**2, r["ds_rms"]**2, atol=1e-9)
    return r


GROUPS = {"full": lambda q: np.ones(len(q["lab"]), bool), "nodup": lambda q: ~q["dup"], "floor": lambda q: q["lab"] == "floor", "wall": lambda q: np.isin(q["lab"], ["left", "right"]) & ~q["dup"],
          "ceiling": lambda q: q["lab"] == "ceiling", "end": lambda q: np.isin(q["lab"], ["rear", "curtain"]), "multi": lambda q: np.char.startswith(q["lab"], "multi"),
          "transmitted": lambda q: q["lab"] == "transmitted", "early2": lambda q: q["tau"] < 2.0, "late2": lambda q: q["tau"] >= 2.0, "late4": lambda q: q["tau"] >= 4.0}


def position(bk, t, psi, yaws, phases=False):
    """psi: uniform grid (deg); yaws: actual headings. Returns (path rows, group rows, s at yaws)."""
    lab = np.array([P.label(e, o) for e, o in zip(t["ev"], t["ob"])]); i0 = int(np.flatnonzero(lab == "direct")[0])
    seq = ["".join({1: "R", 4: "T"}.get(int(a), "?") + P.NAMES[int(b)] + ">" for a, b in zip(e, o) if a) for e, o in zip(t["ev"], t["ob"])]
    tau = (t["tau"] - t["tau"][i0]) * 1e9
    # Duplicate: same ordered surfaces and same delay (< 1 ps) as an earlier path at a common frequency node.
    dup = np.zeros(len(lab), bool)
    for a in range(len(lab)):
        for b in range(a):
            if seq[a] == seq[b] and abs(tau[a] - tau[b]) < 1e-3 and (t["present"][:, a] & t["present"][:, b]).any(): dup[a] = True; break
    q = dict(lab=lab, tau=tau, dup=dup)
    h = P.path_channels(bk, t, np.r_[psi, yaws]); n = len(psi)
    hd = h[i0]; rho = np.sqrt((abs(h[:, :n])**2).sum((1, 2, 3)) / (abs(hd[:n])**2).sum())
    s0 = L.s_le(hd); k_d = P.tap(hd[:n])
    amp = np.sqrt((abs(P.at_tap(h[:, :n], k_d))**2).sum((1, 2))); kappa = amp / amp[i0]     # leakage at the direct-only 30% tap
    rows = []
    for i in range(len(lab)):
        if i == i0: continue
        r = dict(label=lab[i], seq=seq[i], tau_ns=tau[i], rho=rho[i], kappa=kappa[i], dup=dup[i], present=t["present"][:, i].mean())
        if phases:
            d1 = distortion(L.s_le(hd[:n] + h[i, :n])[None], s0[:n][None], psi); r |= {"one_" + k: float(d1[k][0]) for k in ("ds_rms", "dpsi0", "deta")}
            sb = np.array([L.s_le(hd[:n] + b * h[i, :n]) for b in BETA]); dd = distortion(sb, s0[:n][None], psi)
            r |= {"ph_" + k: float(np.sqrt((dd[k]**2).mean())) for k in ("ds_rms", "dpsi0", "deta")}
        rows.append(r)
    grp, sy = [], {"direct": s0[n:]}
    for g, f in GROUPS.items():
        m = f(q); m[i0] = True
        H = h[m].sum(0); s = L.s_le(H); sy[g] = s[n:]
        d = distortion(s[:n][None], s0[:n][None], psi); f0 = basis_fit(s0[:n][None], psi)
        grp.append(dict(group=g, n_path=int(m.sum() - 1), rho_sum=float(np.sqrt((rho[m]**2).sum() - 1).real) if m.sum() > 1 else 0.0, **{k: float(v[0]) for k, v in d.items()}, eta_los=float(f0[1][0]), psi0_los=float(f0[2][0]),
                        tap_shift=float((P.tap(H[:n]) - k_d != 0).mean())))
    return rows, grp, sy, s0
