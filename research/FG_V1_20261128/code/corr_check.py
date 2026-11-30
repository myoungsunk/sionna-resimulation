"""Correlation existence check for the range and s observation errors (plan agreed in chat 2026-11-30).

Data
  D1  N1-N6 RT drive, truth pose per packet. eps = z - h_FFD(truth) - mu, two mean references:
        K : the K = 10 station table of STAGEU_MODEL.json (the U0 view)      D : dense 200-station kriging (mu_sweep_tiefix)
      u = eps / sigma(rho) with the route's LORO fold model (sigma_r 4-bin, sigma_s,geo).
  D2  200-station sweep (36 yaws), residual against the K table, the K stations excluded.
  Note: RT observations carry no injected noise, so every correlation here is the structure of an error field in
  (x, y, psi) sampled along the path.
Questions / tests
  T1 (Q1) short correlation by motion class (rot: in-place rotation, rad / tan: straight motion mostly along / across
          the anchor direction, still), lags 1-20 inside homogeneous segments; integral scale kappa = 1 + 2 sum c(l)+.
  T2 (Q2) separable exponential kernels c = w exp(-sum_v Delta_v / L_v) on pair products (lag <= 300), variables
          d (path), rho, beta (anchor bearing), psi (yaw), alpha = psi - beta; LORO: fit on 5 routes, MSE of u_i u_j on the
          held-out route. A variable is adopted if dropping it from the full model {d, rho, beta, psi} raises the held-out
          MSE in >= 4/6 routes.
  T2' (Q2) the same lengths measured directly on D2: yaw only (same station), position only (same yaw; radial and
          tangential neighbours). Consistent if within a factor 2 of the T2 pooled fit.
  T3 (Q3) revisits: pairs > 300 packets apart and < 0.5 m apart, by distance x |dpsi|; null = pairs > 300 apart, > 2 m.
  T4 (Q4) route mean of u, moving-block bootstrap.
  T5     variants: raw (not standardized), D reference, tap-switch packets removed, LOS only (P(NLOS) <= 0.2).
Rules (preregistered): "exists" = bootstrap 95 % CI excludes 0 and |c| >= 0.1 and the same sign in >= 4/6 routes;
  a cell with n < 200 pairs is "insufficient"; a route counts only with >= 30 pairs in the cell, and a cell with fewer than
  4 such routes is "insufficient_routes" (the 4/6 rule cannot be evaluated; reported, not decided);
  a conclusion that flips in any T5 variant is "not confirmed".
Bootstrap: blocks of 50 consecutive packets (about 5 integral scales of s), B resamples (env CORR_B, default 1000).
Output: results/corr_check/CORR_CHECK.json and CORR_CHECK.md (never overwritten; env CORR_OUT overrides the folder).
Inputs: OBSERVATION_FEATURES.csv.gz, N_HFFD.csv.gz (corr_check_prep.py), STAGEU_MODEL.json, sweep features + kriging.
"""
import os, sys, json, math, time, hashlib, datetime, platform
import numpy as np, pandas as pd
from scipy.optimize import least_squares
from common import I, OUT
import mu_sweep_tiefix as MS

T0 = time.time(); B = int(os.environ.get("CORR_B", 1000)); OD = os.environ.get("CORR_OUT", OUT + "/corr_check"); os.makedirs(OD, exist_ok=True)
FJ, FM = OD + "/CORR_CHECK.json", OD + "/CORR_CHECK.md"
assert not os.path.exists(FJ), FJ
RNG = np.random.default_rng(20261130); ROUTES = ["N1", "N2", "N3", "N4", "N5", "N6"]; BLK = 50
MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); TAB = np.array(MOD["mu_table"]["rows"]); AN = np.array(MOD["anchor"][:2]); DZ = float(MOD["dz"])
PB = MOD["power_baseline"]; RB4 = np.array([0, 1.5, 3, 6, 99.])
FEAT = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"
HFFD = OUT + "/corr_check/N_HFFD.csv.gz"
wrap = lambda a: (a + np.pi) % (2 * np.pi) - np.pi


def mu_K(rho, psi):
    a0, a2, b2, mr = (np.interp(rho, TAB[:, 0], TAB[:, j]) for j in (1, 2, 3, 4)); return mr, a0 + a2 * np.cos(2 * psi) + b2 * np.sin(2 * psi)


def sig(rho, f):
    sr = np.asarray(f["sigma_r_4bin"])[np.clip(np.searchsorted(RB4, rho, side="right") - 1, 0, 3)]
    kn = np.asarray(f["elev_knots_deg"])[::-1]; th = np.asarray(f["log_sigma2_s_at_elev_knots"])[::-1]
    return sr, np.sqrt(np.exp(np.interp(np.degrees(np.arctan2(DZ, rho)), kn, th)))


def pnlos(zr, logP, p_stay=0.95):                    # same filter as fgu.regime_pnlos (copied: no gtsam on the runner)
    dP = logP - (PB["c0"] + PB["c1"] * np.log10(np.maximum(zr, 1e-3))); sl = PB["sigma_dP_LOS"]
    lik = np.c_[np.exp(-0.5 * (dP / sl) ** 2), np.exp(-0.5 * ((dP + 1.2) / sl) ** 2)]
    T = np.array([[p_stay, 1 - p_stay], [1 - p_stay, p_stay]]); p = np.array([.95, .05]); out = np.empty(len(dP))
    for k in range(len(dP)):
        if k: p = T.T @ p
        p = p * lik[k] + 1e-300; p /= p.sum(); out[k] = p[1]
    return out


# ------------------------------------------------------------------------------------------------ D1 assembly
o = pd.read_csv(FEAT); H = pd.read_csv(HFFD); R = {}
for rt in ROUTES:
    g = o[o.route == rt].sort_values("pose_id").reset_index(drop=True); h = H[H.route == rt].set_index("pose_id").loc[g.pose_id]
    x, y, psi = g.x_eval.to_numpy(), g.y_eval.to_numpy(), g.yaw_eval_rad.to_numpy(); rho = np.hypot(x - AN[0], y - AN[1]); beta = np.arctan2(y - AN[1], x - AN[0])
    q = np.c_[x, y, psi]; mrD = MS.krige_s(q, lab="e_r")[0]; msD = MS.krige_s(q)[0]; mrK, msK = mu_K(rho, psi); sr, ss = sig(rho, MOD["folds"][rt])
    er = g.range_m.to_numpy() - h.h_r.to_numpy(); es = g.s_fp.to_numpy() - h.h_s.to_numpy()
    path = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]; dps = np.r_[0, np.abs(wrap(np.diff(psi)))]; dsp = np.r_[0, np.hypot(np.diff(x), np.diff(y))]
    drh = np.r_[0, np.abs(np.diff(rho))]; frac = np.where(dsp > 1e-9, drh / np.maximum(dsp, 1e-9), 0)
    cls = np.full(len(g), "other", dtype=object)
    cls[(dsp < .005) & (np.degrees(dps) > .5)] = "rot"; cls[(dsp < .005) & (np.degrees(dps) <= .5)] = "still"
    st = (dsp >= .005) & (np.degrees(dps) < .5); cls[st & (frac > .7)] = "rad"; cls[st & (frac < .3)] = "tan"
    tap = g.fp_tap.to_numpy(); tsw = np.r_[False, tap[1:] != tap[:-1]]
    R[rt] = dict(n=len(g), rho=rho, beta=beta, psi=psi, path=path, cls=cls, tsw=tsw | np.r_[tsw[1:], False], los=pnlos(g.range_m.to_numpy(), g.log_fp_power.to_numpy()) <= .2,
                 u={"K": {"r": (er - mrK) / sr, "s": (es - msK) / ss}, "D": {"r": (er - mrD) / sr, "s": (es - msD) / ss}},
                 raw={"r": er - mrK, "s": es - msK}, blk=np.arange(len(g)) // BLK)
NB = {rt: R[rt]["blk"].max() + 1 for rt in ROUTES}; BOFF = np.cumsum([0] + [NB[r] for r in ROUTES])[:-1]; BOFF = dict(zip(ROUTES, BOFF)); NBT = sum(NB.values())


def variant_u(rt, ch, var):
    d = R[rt]; u = d["raw"][ch] / np.std(d["raw"][ch]) if var == "raw" else d["u"]["D" if var == "D" else "K"][ch]   # raw: one scale per route
    keep = np.ones(d["n"], bool)
    if var == "notap": keep &= ~d["tsw"]
    if var == "los": keep &= d["los"]
    return u, keep


def ratio_ci(num, den, blk, cell, ncell, route_idx):
    """pooled ratio sum(num)/sum(den) per cell, block-bootstrap CI, per-route point values, n"""
    Sn = np.zeros((NBT, ncell)); Sd = np.zeros((NBT, ncell)); Cn = np.zeros((NBT, ncell)); np.add.at(Sn, (blk, cell), num); np.add.at(Sd, (blk, cell), den); np.add.at(Cn, (blk, cell), 1)
    pt = Sn.sum(0) / np.maximum(Sd.sum(0), 1e-300); n = Cn.sum(0).astype(int)
    W = RNG.multinomial(NBT, np.full(NBT, 1 / NBT), size=B).astype(float); bs = (W @ Sn) / np.maximum(W @ Sd, 1e-300)
    lo, hi = np.nanpercentile(bs, 2.5, axis=0), np.nanpercentile(bs, 97.5, axis=0)
    per = np.full((len(ROUTES), ncell), np.nan); pn = np.zeros((len(ROUTES), ncell), int)
    for ri, rt in enumerate(ROUTES):
        m_ = route_idx == ri
        if m_.any():
            a = np.zeros(ncell); b = np.zeros(ncell); np.add.at(a, cell[m_], num[m_]); np.add.at(b, cell[m_], den[m_]); np.add.at(pn[ri], cell[m_], 1)
            per[ri] = np.where(pn[ri] >= 30, a / np.maximum(b, 1e-300), np.nan)        # a route counts only with >= 30 pairs in the cell
    return pt, lo, hi, (per, pn), n


def verdict(pt, lo, hi, per, n):
    if n < 200: return "insufficient"
    if np.sum(~np.isnan(per)) < 4: return "insufficient_routes"          # the 4/6-route rule cannot be evaluated
    same = int(np.sum(np.sign(per[~np.isnan(per)]) == np.sign(pt)))
    return "exists" if (lo > 0 or hi < 0) and abs(pt) >= .1 and same >= 4 else "not_shown"


def cells_out(pt, lo, hi, per, n, labels):
    per, pn = per
    return {lab: dict(c=float(pt[i]), ci=[float(lo[i]), float(hi[i])], per_route=[None if np.isnan(v) else float(v) for v in per[:, i]],
                      n_per_route=pn[:, i].tolist(), n=int(n[i]), verdict=verdict(pt[i], lo[i], hi[i], per[:, i], n[i])) for i, lab in enumerate(labels)}


# ------------------------------------------------------------------------------------------------ T1
CLS = ["rot", "rad", "tan", "still"]; LAGS = list(range(1, 21))


def T1(var):
    out = {}
    for ch in ("r", "s"):
        num, den, blk, cell, rix = [], [], [], [], []
        for ri, rt in enumerate(ROUTES):
            d = R[rt]; u, keep = variant_u(rt, ch, var); c = d["cls"]
            for ci, cl in enumerate(CLS):
                isc = (c == cl) & keep; run = np.zeros(d["n"], int)          # run[k] = consecutive steps of class cl ending at k
                for k in range(1, d["n"]): run[k] = run[k - 1] + 1 if isc[k] else 0
                for li, l in enumerate(LAGS):
                    k = np.flatnonzero((run >= l) & keep); k = k[keep[k - l]]
                    if not len(k): continue
                    num.append(u[k] * u[k - l]); den.append((u[k] ** 2 + u[k - l] ** 2) / 2); blk.append(d["blk"][k - l] + BOFF[rt]); cell.append(np.full(len(k), ci * len(LAGS) + li)); rix.append(np.full(len(k), ri))
        pt, lo, hi, per, n = ratio_ci(*(np.concatenate(v) for v in (num, den, blk, cell)), len(CLS) * len(LAGS), np.concatenate(rix))
        res = {}
        for ci, cl in enumerate(CLS):
            sl = slice(ci * len(LAGS), (ci + 1) * len(LAGS)); c_ = pt[sl]; nn = n[sl]
            ok = nn >= 200; first_neg = next((i for i, v in enumerate(c_) if ok[i] and v < 0), len(c_))
            kap = float(1 + 2 * np.sum(np.where(ok[:first_neg], np.maximum(c_[:first_neg], 0), 0)))
            res[cl] = dict(c=c_.tolist(), ci_lo=lo[sl].tolist(), ci_hi=hi[sl].tolist(), n=nn.tolist(), kappa=kap,
                           lag1=cells_out(pt[sl][:1], lo[sl][:1], hi[sl][:1], (per[0][:, sl][:, :1], per[1][:, sl][:, :1]), nn[:1], ["lag1"])["lag1"])
        out[ch] = res
    return out


# ------------------------------------------------------------------------------------------------ pairs for T2 / T3
def pair_feats(rt, i, j):
    d = R[rt]; db = np.abs(wrap(d["beta"][j] - d["beta"][i])); dp = np.abs(wrap(d["psi"][j] - d["psi"][i]))
    da = np.abs(wrap((d["psi"][j] - d["beta"][j]) - (d["psi"][i] - d["beta"][i]))); rb = (d["rho"][i] + d["rho"][j]) / 2
    return dict(d=np.abs(d["path"][j] - d["path"][i]), rho=np.abs(d["rho"][j] - d["rho"][i]), beta=db, psi=dp, alpha=da, dg=np.abs(d["path"][j] - d["path"][i]) * rb / np.sqrt(rb ** 2 + DZ ** 2))


def lag_pairs(n, maxlag):
    i, j = np.triu_indices(n, 1); k = (j - i) <= maxlag; return i[k], j[k]


MODELS = {"d": ["d"], "dg": ["dg"], "rho": ["rho"], "d+rho": ["d", "rho"], "geo": ["rho", "beta", "psi"], "geo_alpha": ["rho", "beta", "alpha"],
          "full": ["d", "rho", "beta", "psi"], "full-d": ["rho", "beta", "psi"], "full-rho": ["d", "beta", "psi"], "full-beta": ["d", "rho", "psi"], "full-psi": ["d", "rho", "beta"]}
INIT = dict(d=.1, dg=.1, rho=.1, beta=.1, psi=.3, alpha=.3)


def fit_kernel(F, prod, vars_, two=False):
    X = np.stack([F[v] for v in vars_], 1)
    if not two:
        f = lambda p: p[0] * np.exp(-(X / np.exp(p[1:])).sum(1)) - prod
        p0 = np.r_[.5, np.log([INIT[v] for v in vars_])]; lb = np.r_[0, np.full(len(vars_), np.log(1e-4))]; ub = np.r_[1, np.full(len(vars_), np.log(1e4))]
    else:                                               # w1 exp(-d/L1) + w2 exp(-(rho/Lr + beta/Lb + psi/Lp))
        f = lambda p: p[0] * np.exp(-X[:, 0] / np.exp(p[2])) + p[1] * np.exp(-(X[:, 1:] / np.exp(p[3:])).sum(1)) - prod
        p0 = np.r_[.3, .3, np.log([.05, .1, .1, .3])]; lb = np.r_[0, 0, np.full(4, np.log(1e-4))]; ub = np.r_[1, 1, np.full(4, np.log(1e4))]
    r = least_squares(f, p0, bounds=(lb, ub), max_nfev=400); return r.x


def pred_kernel(F, p, vars_, two=False):
    X = np.stack([F[v] for v in vars_], 1)
    if not two: return p[0] * np.exp(-(X / np.exp(p[1:])).sum(1))
    return p[0] * np.exp(-X[:, 0] / np.exp(p[2])) + p[1] * np.exp(-(X[:, 1:] / np.exp(p[3:])).sum(1))


def T2(var, maxlag=300, nsub=150000):
    out = {}
    for ch in ("r", "s"):
        P = {}
        for rt in ROUTES:
            u, keep = variant_u(rt, ch, var); i, j = lag_pairs(R[rt]["n"], maxlag); k = keep[i] & keep[j]; i, j = i[k], j[k]
            F = pair_feats(rt, i, j); P[rt] = (F, u[i] * u[j])
        def stack(rts, sub):
            F = {v: np.concatenate([P[r][0][v] for r in rts]) for v in INIT}; y = np.concatenate([P[r][1] for r in rts])
            if sub and len(y) > nsub: s = RNG.choice(len(y), nsub, replace=False); F = {v: F[v][s] for v in F}; y = y[s]
            return F, y
        mse = {m: {} for m in list(MODELS) + ["two", "null"]}; fits = {}
        for ho in ROUTES:
            Ftr, ytr = stack([r for r in ROUTES if r != ho], True); Fte, yte = stack([ho], False); mse["null"][ho] = float(np.mean(yte ** 2))
            for mname, vs in MODELS.items():
                p = fit_kernel(Ftr, ytr, vs); mse[mname][ho] = float(np.mean((yte - pred_kernel(Fte, p, vs)) ** 2))
            p = fit_kernel(Ftr, ytr, ["d", "rho", "beta", "psi"], two=True); mse["two"][ho] = float(np.mean((yte - pred_kernel(Fte, p, ["d", "rho", "beta", "psi"], True)) ** 2))
        Fa, ya = stack(ROUTES, True)
        for mname, vs in MODELS.items():
            p = fit_kernel(Fa, ya, vs); fits[mname] = dict(w=float(p[0]), L={v: float(np.exp(p[1 + k])) for k, v in enumerate(vs)})
        p = fit_kernel(Fa, ya, ["d", "rho", "beta", "psi"], two=True)
        fits["two"] = dict(w_path=float(p[0]), w_geo=float(p[1]), L_path=float(np.exp(p[2])), L={v: float(np.exp(p[3 + k])) for k, v in enumerate(["rho", "beta", "psi"])})
        adopt = {}
        for v in ("d", "rho", "beta", "psi"):
            worse = [mse[f"full-{v}"][r] > mse["full"][r] for r in ROUTES]; adopt[v] = dict(n_routes_worse_without=int(sum(worse)), adopted=bool(sum(worse) >= 4))
        gain = {m: {r: float(1 - mse[m][r] / mse["null"][r]) for r in ROUTES} for m in mse if m != "null"}   # explained fraction of E[(u_i u_j)^2]
        out[ch] = dict(heldout_mse=mse, heldout_explained=gain, pooled_fit=fits, adoption=adopt)
    return out


# ------------------------------------------------------------------------------------------------ T2' sweep
def T2s():
    SW = MS.SW.copy(); Kpos = [s["pos"] for s in MOD["stations"]]; SW = SW[~SW.pos.isin(Kpos)].copy()
    mr, ms = mu_K(SW.rho.to_numpy(), SW.psi.to_numpy()); f = MOD["folds"]
    srs = np.mean([sig(SW.rho.to_numpy(), f[r])[0] for r in ROUTES], 0); sss = np.mean([sig(SW.rho.to_numpy(), f[r])[1] for r in ROUTES], 0)
    SW["ur"] = (SW.e_r - mr) / srs; SW["us"] = (SW.e_s - ms) / sss; SW["bet"] = np.arctan2(SW.y_eval - AN[1], SW.x_eval - AN[0])
    st = SW.groupby("pos").agg(x=("x_eval", "first"), y=("y_eval", "first"), rho=("rho", "first")).reset_index(); sid = {p: i for i, p in enumerate(st.pos)}
    U = {ch: np.full((len(st), 36), np.nan) for ch in ("r", "s")}
    for _, r_ in SW.iterrows():
        yi = int(round((r_.yaw_deg % 360) / 10)) % 36; U["r"][sid[r_.pos], yi] = r_.ur; U["s"][sid[r_.pos], yi] = r_.us
    out = {}
    for ch in ("r", "s"):
        u = U[ch]; v = np.nanmean(u ** 2)
        yaw = {}
        for dl in range(1, 19):
            a = u * np.roll(u, -dl, axis=1); yaw[dl * 10] = float(np.nanmean(a) / v)
        # position only: same yaw, station pairs within 1.5 m, radial vs tangential
        X = st[["x", "y"]].to_numpy(); i, j = np.triu_indices(len(st), 1); dist = np.hypot(*(X[j] - X[i]).T); k = dist <= 1.5; i, j, dist = i[k], j[k], dist[k]
        frac = np.abs(st.rho.to_numpy()[j] - st.rho.to_numpy()[i]) / dist; prod = np.nanmean(u[i] * u[j], 1) / v
        edges = [0, .2, .35, .5, .7, 1., 1.5]; pos_ = {}
        for nm, m_ in (("radial", frac > .7), ("tangential", frac < .3)):
            b = np.digitize(dist[m_], edges) - 1; pos_[nm] = {f"{edges[q]}-{edges[q + 1]}": dict(c=float(np.nanmean(prod[m_][b == q])) if (b == q).any() else None, n=int((b == q).sum())) for q in range(len(edges) - 1)}
        def fitL(xs, cs):
            xs, cs = np.asarray(xs, float), np.asarray(cs, float); ok = np.isfinite(cs)
            r = least_squares(lambda p: p[0] * np.exp(-xs[ok] / np.exp(p[1])) - cs[ok], [max(cs[ok][0], .1), 0.], bounds=([0, -8], [2, 8])); return dict(w=float(r.x[0]), L=float(np.exp(r.x[1])))
        Lpsi = fitL(np.radians(list(yaw)), list(yaw.values()))
        mids = [(edges[q] + edges[q + 1]) / 2 for q in range(6)]
        Lrad = fitL(mids, [pos_["radial"][k_]["c"] if pos_["radial"][k_]["c"] is not None else np.nan for k_ in pos_["radial"]])
        Ltan = fitL(mids, [pos_["tangential"][k_]["c"] if pos_["tangential"][k_]["c"] is not None else np.nan for k_ in pos_["tangential"]])
        out[ch] = dict(yaw_only_c=yaw, position_only=pos_, L_psi_rad=Lpsi, L_radial_m=Lrad, L_tangential_m=Ltan, n_stations=len(st))
    return out


# ------------------------------------------------------------------------------------------------ T3 revisits, T4 offsets
DE = [0, .05, .2, .5]; PE = [0, 5, 15, 45, 181]


def T3(var):
    out = {}
    for ch in ("r", "s"):
        num, den, blk, cell, rix = [], [], [], [], []
        for ri, rt in enumerate(ROUTES):
            d = R[rt]; u, keep = variant_u(rt, ch, var); i, j = np.triu_indices(d["n"], 301); k = keep[i] & keep[j]; i, j = i[k], j[k]
            x = d["rho"] * np.cos(d["beta"]); y = d["rho"] * np.sin(d["beta"]); dist = np.hypot(x[j] - x[i], y[j] - y[i]); dp = np.degrees(np.abs(wrap(d["psi"][j] - d["psi"][i])))
            near = dist < .5; c = np.full(len(i), -1); bd = np.digitize(dist, DE) - 1; bp = np.digitize(dp, PE) - 1
            c[near] = bd[near] * (len(PE) - 1) + bp[near]; c[dist > 2] = (len(DE) - 1) * (len(PE) - 1)
            m_ = c >= 0; i, j, c = i[m_], j[m_], c[m_]
            num.append(u[i] * u[j]); den.append((u[i] ** 2 + u[j] ** 2) / 2); blk.append(d["blk"][i] + BOFF[rt]); cell.append(c); rix.append(np.full(len(i), ri))
        nc = (len(DE) - 1) * (len(PE) - 1) + 1
        pt, lo, hi, per, n = ratio_ci(*(np.concatenate(v) for v in (num, den, blk, cell)), nc, np.concatenate(rix))
        labs = [f"dist {DE[a]}-{DE[a + 1]} m, dpsi {PE[b]}-{PE[b + 1]} deg" for a in range(len(DE) - 1) for b in range(len(PE) - 1)] + ["null: dist > 2 m"]
        out[ch] = cells_out(pt, lo, hi, per, n, labs)
    return out


def T4(var):
    out = {}
    for ch in ("r", "s"):
        res = {}
        for rt in ROUTES:
            u, keep = variant_u(rt, ch, var); u = u[keep]; nb = int(np.ceil(len(u) / BLK)); bm = np.array([u[b * BLK:(b + 1) * BLK].mean() for b in range(nb)]); bw = np.array([len(u[b * BLK:(b + 1) * BLK]) for b in range(nb)])
            idx = RNG.integers(0, nb, size=(B, nb)); bs = (bm[idx] * bw[idx]).sum(1) / bw[idx].sum(1)
            lo, hi = np.percentile(bs, [2.5, 97.5]); res[rt] = dict(mean=float(u.mean()), ci=[float(lo), float(hi)], excludes0=bool(lo > 0 or hi < 0))
        sg = np.sign([res[r]["mean"] for r in ROUTES]); maj = np.sign(sg.sum()) if sg.sum() else 0.
        res["verdict"] = "exists" if sum(res[r]["excludes0"] and np.sign(res[r]["mean"]) == maj for r in ROUTES) >= 4 and np.mean([abs(res[r]["mean"]) for r in ROUTES]) >= .1 else "not_shown"
        out[ch] = res
    return out


# ------------------------------------------------------------------------------------------------ run
VARS = ["K", "raw", "D", "notap", "los"]; RES = dict(T1={}, T2={}, T3={}, T4={})
for v in VARS:
    RES["T1"][v] = T1(v); RES["T3"][v] = T3(v); RES["T4"][v] = T4(v); print("T1/T3/T4", v, round(time.time() - T0), flush=True)
for v in (VARS if os.environ.get("CORR_T2_ALL", "1") == "1" else ["K"]):
    RES["T2"][v] = T2(v); print("T2", v, round(time.time() - T0), flush=True)
RES["T2s"] = T2s(); print("T2s", round(time.time() - T0), flush=True)

# robustness of the main verdicts (T1 lag-1 per class, T3 cells, T4) across T5 variants; T2 adoption across variants
rob = {}
for ch in ("r", "s"):
    for cl in CLS:
        vs = {v: RES["T1"][v][ch][cl]["lag1"]["verdict"] for v in VARS}; rob[f"T1 {ch} {cl} lag1"] = dict(by_variant=vs, confirmed=len(set(x for x in vs.values() if x != "insufficient")) == 1)
    for lab in RES["T3"]["K"][ch]:
        vs = {v: RES["T3"][v][ch][lab]["verdict"] for v in VARS}; rob[f"T3 {ch} {lab}"] = dict(by_variant=vs, confirmed=len(set(x for x in vs.values() if x != "insufficient")) == 1)
    vs = {v: RES["T4"][v][ch]["verdict"] for v in VARS}; rob[f"T4 {ch}"] = dict(by_variant=vs, confirmed=len(set(vs.values())) == 1)
    for var in ("d", "rho", "beta", "psi"):
        vs = {v: RES["T2"][v][ch]["adoption"][var]["adopted"] for v in RES["T2"]}; rob[f"T2 {ch} adopt {var}"] = dict(by_variant=vs, confirmed=len(set(vs.values())) == 1)
# T2' consistency with the T2 pooled 'geo' fit (K variant)
cons = {}
for ch in ("r", "s"):
    g = RES["T2"]["K"][ch]["pooled_fit"]["geo"]["L"]; sw = RES["T2s"][ch]; rmed = float(np.median(np.concatenate([R[r]["rho"] for r in ROUTES])))
    pairs = dict(psi=(g["psi"], sw["L_psi_rad"]["L"]), radial_rho=(g["rho"], sw["L_radial_m"]["L"]), tangential=(g["beta"] * rmed, sw["L_tangential_m"]["L"]))
    cons[ch] = {k: dict(T2=float(a), sweep=float(b), ratio=float(a / b) if b else None, within_2x=bool(b and .5 <= a / b <= 2)) for k, (a, b) in pairs.items()}
    cons[ch]["note"] = f"tangential T2 length = L_beta x median rho ({rmed:.2f} m)"
RES["T2s_consistency"] = cons; RES["robustness"] = rob
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
RES["manifest"] = dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), wall_s=time.time() - T0, B=B, block=BLK, python=platform.python_version(),
                       numpy=np.__version__, pandas=pd.__version__, host=platform.node(), argv=sys.argv, github_run=os.environ.get("GITHUB_RUN_ID"),
                       sha256={os.path.basename(p): sha(p) for p in [__file__, FEAT, HFFD, OUT + "/STAGEU_MODEL.json", MS._base.D + "/SWEEP_FEATURES.csv.gz", MS._base.D + "/KRIGE_PARAMS.json", MS.__file__]})
RES["doc"] = __doc__
with open(FJ, "x") as fh: json.dump(RES, fh, indent=1, default=float)

# ------------------------------------------------------------------------------------------------ markdown summary
L = ["# Correlation check (range r, polarization s) — summary", "", f"B = {B}, block {BLK} packets, wall {time.time() - T0:.0f} s. Full numbers: CORR_CHECK.json.", ""]
L += ["## T1 short correlation by motion class (K reference): lag-1 c [95% CI] (n), integral scale kappa", "", "| ch | class | lag-1 | n | kappa | verdict | robust over T5 |", "|---|---|---|---|---|---|---|"]
for ch in ("r", "s"):
    for cl in CLS:
        x = RES["T1"]["K"][ch][cl]; l1 = x["lag1"]; L.append(f"| {ch} | {cl} | {l1['c']:.2f} [{l1['ci'][0]:.2f}, {l1['ci'][1]:.2f}] | {l1['n']} | {x['kappa']:.1f} | {l1['verdict']} | {rob[f'T1 {ch} {cl} lag1']['confirmed']} |")
L += ["", "## T2 which variables carry the correlation (K reference, LORO drop-one from {d, rho, beta, psi})", "", "| ch | variable | routes worse without | adopted | robust over T5 | pooled L (full model) |", "|---|---|---|---|---|---|"]
for ch in ("r", "s"):
    for var in ("d", "rho", "beta", "psi"):
        a = RES["T2"]["K"][ch]["adoption"][var]; Lv = RES["T2"]["K"][ch]["pooled_fit"]["full"]["L"][var]
        L.append(f"| {ch} | {var} | {a['n_routes_worse_without']}/6 | {a['adopted']} | {rob[f'T2 {ch} adopt {var}']['confirmed']} | {Lv:.3g} |")
L += ["", "Held-out explained fraction of E[(u_i u_j)^2], mean over routes:", ""]
for ch in ("r", "s"):
    g = RES["T2"]["K"][ch]["heldout_explained"]; L.append(f"- {ch}: " + ", ".join(f"{m} {np.mean(list(v.values())):.4f}" for m, v in g.items()))
L += ["", "## T2' sweep (direct) vs T2 pooled geo fit", "", "| ch | length | T2 | sweep | ratio | within 2x |", "|---|---|---|---|---|---|"]
for ch in ("r", "s"):
    for k, v in cons[ch].items():
        if k != "note": L.append(f"| {ch} | {k} | {v['T2']:.3g} | {v['sweep']:.3g} | {v['ratio']:.2f} | {v['within_2x']} |")
L += ["", "## T3 revisits (> 300 packets apart, K reference)", "", "| ch | cell | c [95% CI] | n | pairs per route N1..N6 | verdict | robust |", "|---|---|---|---|---|---|---|"]
for ch in ("r", "s"):
    for lab, x in RES["T3"]["K"][ch].items():
        L.append(f"| {ch} | {lab} | {x['c']:.2f} [{x['ci'][0]:.2f}, {x['ci'][1]:.2f}] | {x['n']} | {'/'.join(map(str, x['n_per_route']))} | {x['verdict']} | {rob[f'T3 {ch} {lab}']['confirmed']} |")
L += ["", "## T4 route offsets (K reference)", "", "| ch | " + " | ".join(ROUTES) + " | verdict | robust |", "|---|" + "---|" * (len(ROUTES) + 2)]
for ch in ("r", "s"):
    x = RES["T4"]["K"][ch]; L.append(f"| {ch} | " + " | ".join(f"{x[r]['mean']:+.2f}{'*' if x[r]['excludes0'] else ''}" for r in ROUTES) + f" | {x['verdict']} | {rob[f'T4 {ch}']['confirmed']} |")
L += ["", "(* CI excludes 0)", "", "Verdicts: exists / not_shown / insufficient (n < 200) / insufficient_routes (< 4 routes with >= 30 pairs)."]
open(FM, "x").write("\n".join(L) + "\n"); print("\n".join(L))
