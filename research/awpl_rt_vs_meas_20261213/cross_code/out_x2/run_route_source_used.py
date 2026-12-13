def zidx(dx):
    a = np.abs(dx)
    return np.where(a < 0.8, 0, np.where(a < 2.0, 1, 2))


def hs(x, psi):
    dx = np.clip(x - AX, DXK[0], DXK[-1])
    c2, s2 = np.cos(2 * psi), np.sin(2 * psi)
    a, b = np.interp(dx, DXK, AK), np.interp(dx, DXK, BK)
    inr = (x - AX > DXK[0]) & (x - AX < DXK[-1])
    hx = np.interp(dx, DXK, dC0) + np.interp(dx, DXK, dA) * c2 + np.interp(dx, DXK, dB) * s2
    return np.interp(dx, DXK, C0K) + a * c2 + b * s2, np.where(inr, hx, 0.0), -2 * a * s2 + 2 * b * c2


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def run_route(R, arm, arw_deg, rss_zone, rrr_zone):
    R = R.sort_values("sequence_index").reset_index(drop=True)
    S = len(SEEDS); rng = [np.random.default_rng(int(s)) for s in SEEDS]
    xt, yt, pt, tt = R.x_m.values, R.y_m.values, np.deg2rad(R.yaw_deg.values), R.time_s.values
    hz = HZ - R.z_m.values
    ARW, BSIG = np.deg2rad(arw_deg), np.deg2rad(0.01)
    bt = np.array([g.normal(0, BSIG) for g in rng])
    X = np.zeros((S, 4))
    X[:, 0] = xt[0] + np.array([g.normal(0, 0.1) for g in rng])
    X[:, 1] = yt[0] + np.array([g.normal(0, 0.1) for g in rng])
    X[:, 2] = pt[0] + np.array([g.normal(0, np.deg2rad(3)) for g in rng])
    P = np.zeros((S, 4, 4)); P[:, 0, 0] = P[:, 1, 1] = 0.01; P[:, 2, 2] = np.deg2rad(3) ** 2; P[:, 3, 3] = BSIG ** 2
    N = len(R); E = np.zeros((N, S, 3)); NE = np.zeros((N, S)); PPsi = np.zeros((N, S))
    nis = {0: [[], [], []], 1: [[], [], []]}
    info = np.zeros((2, 3))
    ups = (["r"] if arm in ("H1", "H2", "H2c", "H2p") else []) + (["s"] if arm in ("H2", "H2c", "H2p", "H2s") else [])
    for k in range(N):
        if k > 0:
            dtk = max(tt[k] - tt[k - 1], 1e-3)
            pm = pt[k - 1] + wrap(pt[k] - pt[k - 1]) / 2
            ds = (xt[k] - xt[k - 1]) * np.cos(pm) + (yt[k] - yt[k - 1]) * np.sin(pm)
            dpsi = wrap(pt[k] - pt[k - 1])
            dsm = ds * (1 + np.array([g.normal(0, 0.01) for g in rng]))
            dpm = dpsi + bt * dtk + np.array([g.normal(0, ARW * np.sqrt(dtk)) for g in rng])
            dpe = dpm - X[:, 3] * dtk; psim = X[:, 2] + dpe / 2
            c, s = np.cos(psim), np.sin(psim)
            X[:, 0] += dsm * c; X[:, 1] += dsm * s; X[:, 2] = wrap(X[:, 2] + dpe)
            F = np.tile(np.eye(4), (S, 1, 1)); F[:, 0, 2] = -dsm * s; F[:, 1, 2] = dsm * c; F[:, 2, 3] = -dtk
            Q = np.zeros((S, 4, 4)); qs = (0.01 * ds) ** 2 + 1e-6
            Q[:, 0, 0] = qs * c * c + 1e-6; Q[:, 1, 1] = qs * s * s + 1e-6; Q[:, 0, 1] = Q[:, 1, 0] = qs * c * s
            Q[:, 2, 2] = ARW ** 2 * dtk; Q[:, 3, 3] = 1e-12 * dtk
            P = F @ P @ F.transpose(0, 2, 1) + Q
        for u in ups:
            Hr = np.zeros((S, 4))
            if not np.isfinite((R.r_fp if u == 'r' else R.s_fp).values[k]): continue
            if u == "r":
                zm = R.r_fp.values[k] + np.array([g.normal(0, SIG_RP) for g in rng])
                dxe, dye = X[:, 0] - AX, X[:, 1] - AY; rh = np.sqrt(dxe ** 2 + dye ** 2 + hz[k] ** 2); zi = zidx(dxe)
                hval = rh + np.interp(np.clip(dxe, DXK[0], DXK[-1]), DXK, RBK)
                Hr[:, 0], Hr[:, 1] = dxe / rh, dye / rh; Rv = rrr_zone[zi]; j = 0
            else:
                zm = R.s_fp.values[k] + np.array([g.normal(0, SIG_SP) for g in rng])
                hval, hx, hp = hs(X[:, 0], X[:, 2]); Hr[:, 0], Hr[:, 2] = hx, hp; zi = zidx(X[:, 0] - AX)
                Rv = {"H2": rss_zone[zi], "H2s": rss_zone[zi], "H2c": np.full(S, RSS_POOL),
                      "H2p": np.full(S, SIG_SP ** 2)}[arm]; j = 1
            nu = zm - hval
            PH = np.einsum("sij,sj->si", P, Hr); Sinn = np.einsum("si,si->s", Hr, PH) + Rv; nis_k = nu ** 2 / Sinn
            ok = nis_k <= GATE
            for zz in range(3):
                nis[j][zz].extend(nis_k[zi == zz].tolist())
            K = PH / Sinn[:, None]; K[~ok] = 0
            P0 = P[:, 2, 2].copy()
            X = X + K * nu[:, None]; X[:, 2] = wrap(X[:, 2])
            IKH = np.tile(np.eye(4), (S, 1, 1)) - np.einsum("si,sj->sij", K, Hr)
            P = IKH @ P @ IKH.transpose(0, 2, 1) + np.einsum("si,sj->sij", K, K) * Rv[:, None, None]
            gain = 1 / P[:, 2, 2] - 1 / P0
            for zz in range(3):
                info[j, zz] += gain[zi == zz].sum() / S
        e = np.stack([X[:, 0] - xt[k], X[:, 1] - yt[k], wrap(X[:, 2] - pt[k])], 1); E[k] = e
        NE[k] = np.einsum("si,sij,sj->s", e, np.linalg.inv(P[:, :3, :3]), e); PPsi[k] = P[:, 2, 2]
    eh = np.rad2deg(E[:, :, 2]); exy = np.hypot(E[:, :, 0], E[:, :, 1])
    per = pd.DataFrame(dict(seed=SEEDS, head_rmse=np.sqrt((eh ** 2).mean(0)), xy_rmse=np.sqrt((exy ** 2).mean(0)),
                            nees3=NE.mean(0), pose95=(NE < 7.815).mean(0),
                            head95=((E[:, :, 2] ** 2 / PPsi) < 3.841).mean(0),
                            mirror=((np.abs(eh) > 30).mean(0) > 0.10).astype(int)))
    ex = {f"nis_{'r' if j == 0 else 's'}_{z}": (np.mean(nis[j][i]) if nis[j][i] else np.nan)
          for j in (0, 1) for i, z in enumerate(["near", "mid", "far"])}
    ex.update({f"info_{'r' if j == 0 else 's'}_{z}": info[j, i] for j in (0, 1) for i, z in enumerate(["near", "mid", "far"])})
    return per, ex


