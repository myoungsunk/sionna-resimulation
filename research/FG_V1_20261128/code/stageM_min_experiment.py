"""Stage M: minimal experiment (Fable discussion 5, with the four corrections agreed on 2026-12-05).  Rules fixed before the run
in results/stageM/STAGEM_PREREG.md; this docstring repeats the definitions.

Data: corridor sweep, 200 stations, 36 yaw, late rows out (stageP_common.load); N1-N6 packets, late rows out, h_FFD known.
Distance bins (station rho for the sweep, pose rho for N): [0, 1.5), [1.5, 3), [3, 6), [6, inf) m.

Fixed-effect bases (linear, world yaw psi, beta = azimuth tag -> anchor, sin eps = 2.2 / r, sin th = rho / r):
  B    poly(sin eps, 3) x [1, cos b, sin b, cos 2b, sin 2b] x yaw [1, cos m psi, sin m psi, m = 1..6]      260 columns
  Bns  same, nadir-safe: the beta harmonic of order m is multiplied by sin^m th                              260 columns
  BMs  poly(sin eps, 2) x [1, sin th cos b, sin th sin b] x yaw orders 1..4                                  81 columns
Arms (each fitted to target s_fp and to target h_FFD with the SAME linear operator, so h_fit(s) - h_fit(hFFD) = P e_s):
  B00   B,   unweighted
  B10u  B,   weighted 1/sigma^2(bin), no cap                  (rule 1 judgment)
  B10c  B,   weighted, weight ratio capped at 30              (adoption, report)
  B01   Bns, unweighted
  B11   Bns, weighted, no cap
  BM    Bns, GLS with station random effects
  BMs   BMs, GLS with station random effects
Weights: sigma^2(bin) = mean squared s-target residual of the station rows in that bin; start unweighted, reweight twice.
Random effects (BM, BMs): per station j, z(psi) = [1, cos 2psi, sin 2psi], u_j ~ N(0, G_bin), within-station e ~ N(0, s2_bin);
  V_j = Z G Z' + s2 I.  Two-stage moment estimation, 2 iterations: start = weighted fit (B11 weights / BMs basis weighted);
  residual r_j -> u_j = (Z'Z)^-1 Z' r_j, s2_j = |r_j - Z u_j|^2 / (n_j - 3); per bin s2 = mean s2_j,
  G = mean(u u') - s2 mean((Z'Z)^-1), eigenvalues clipped at 0; GLS; repeat.
Quantities on N (bin-wise rms): (a) = h_fit(hFFD) - h_FFD, (b) = h_fit(s) - h_fit(hFFD), tot = s - h_fit(s);
  bias split mean(s - h_fit) = mean(e_s) - mean(a) - mean(b), also by yaw sector (world yaw within +-45 deg of 0/90/180/270).
Predictions (BM, BMs): sigma_fit^2(x) = x' (sum X'V^-1 X)^-1 x at the N pose;  sigma_mp^2(psi, bin) = z' G z + s2.
Effective-sample correction (conditional, rule 2b): phi_bin = lag-1 (0.45 m along x, same y line) correlation of the station
  coefficients u (pooled over the three components, stations of that bin), clipped to [0, 0.9]; kappa = (1 + phi)/(1 - phi);
  corrected sigma_fit^2 = kappa_bin(pose) x sigma_fit^2.
Rules (a bin "passes" a ratio rule if the ratio is in [0.7, 1.4]; "3/4" = at least 3 of 4 bins):
  1  cause of the near-range leak: near-bin rms(b) falls >= 40 % from B00 to B10u -> (i) weighting; from B00 to B01 -> (ii) basis.
     (a) reported only.
  2a estimator: sigma_mp predicted (sweep rows) / sweep e_s rms, 3/4.  Secondary: N packets, mean predicted var vs N e_s rms.
  2b estimator: sigma_fit predicted on N poses / rms of actual (b) on N, 3/4.  If it fails, apply the kappa correction and
     test again; if still failing, BM-GP is triggered (not run by this script).
  3  observation gate on N: z2 = mean((s - h)^2 / R_s) with R_s = sigma_fit^2 (uncorrected if 2b passed uncorrected, else
     corrected) + sigma_mp^2; fail if z2 > 1.4 in more than 1 bin, or |bias| > 0.3 x rms in more than 1 bin.  z2 always reported,
     also split by |dh/dpsi| < 0.3 / rad (fold) vs >= 0.3.
Output (x mode): results/stageM/STAGEM_RESULT.json.
"""
import json
import numpy as np
import pandas as pd
from stageP_common import *

YAW6 = tuple(range(1, 7)); YAW4 = (1, 2, 3, 4)


def sin_th(rho):
    return np.asarray(rho, float) / np.hypot(DZ, np.asarray(rho, float))


def design_g(x, y, psi, yaw_orders, b_orders, deg, nadir_safe):
    x = np.asarray(x, float); y = np.asarray(y, float); rho = np.hypot(x - AX, y - AY)
    V = np.vander(sin_eps(rho), deg + 1, increasing=True)
    b = beta(x, y); st = sin_th(rho); W = [np.ones_like(b)]
    for m in range(1, b_orders + 1):
        f = st ** m if nadir_safe else 1.0
        W += [f * np.cos(m * b), f * np.sin(m * b)]
    W = np.stack(W, 1); B = basis(np.asarray(psi, float), yaw_orders)
    return np.einsum("nv,nw,nb->nvwb", V, W, B).reshape(len(V), -1)


BASES = {"B": dict(yaw_orders=YAW6, b_orders=2, deg=3, nadir_safe=False),
         "Bns": dict(yaw_orders=YAW6, b_orders=2, deg=3, nadir_safe=True),
         "BMs": dict(yaw_orders=YAW4, b_orders=1, deg=2, nadir_safe=True)}


def zbasis(psi):
    return np.stack([np.ones_like(psi), np.cos(2 * psi), np.sin(2 * psi)], 1)


class Fit:
    """weighted LS (scalar weights per bin) or GLS with station random effects; same operator applied to both targets"""
    def __init__(self, sw, basis_name, mode, cap=None, iters=2):
        self.bk = BASES[basis_name]; self.mode = mode; self.cap = cap
        self.sw = sw; self.X = design_g(sw.x_eval, sw.y_eval, sw.yaw_rad, **self.bk)
        self.rb = sw.rb.to_numpy(); self.ys = sw.s_fp.to_numpy(); self.yh = sw.h_ffd.to_numpy()
        self.st = sw.groupby(["x_eval", "y_eval"]).indices
        self.history = []
        if mode == "ols":
            self.w = np.ones(len(sw)); self._wls()
        elif mode == "wls":
            self.w = np.ones(len(sw)); self._wls()
            for _ in range(iters):
                self._reweight(); self._wls()
        elif mode == "gls":
            self.w = np.ones(len(sw)); self._wls()
            for _ in range(iters):                          # B11-type start: two reweights
                self._reweight(); self._wls()
            for _ in range(iters):
                self._moments(); self._gls()
        self.res_s = self.ys - self.X @ self.ps

    def _reweight(self):
        r = self.ys - self.X @ self.ps
        s2 = pd.Series(r ** 2).groupby(self.rb).mean()
        w = 1.0 / s2.reindex(self.rb).to_numpy()
        if self.cap:
            w = np.maximum(w, w.max() / self.cap)
        self.w = w / w.max(); self.history.append({"sigma_bin": {b: float(np.sqrt(s2[b])) for b in LAB}})

    def _wls(self):
        Xw = self.X * self.w[:, None]
        A = self.X.T @ Xw; self.Ainv = np.linalg.pinv(A)
        self.ps = self.Ainv @ (Xw.T @ self.ys); self.ph = self.Ainv @ (Xw.T @ self.yh)

    def _moments(self):
        r = self.ys - self.X @ self.ps; U = {}; S2 = {}; ZZi = {}
        for key, idx in self.st.items():
            Z = zbasis(self.sw.yaw_rad.to_numpy()[idx]); zz = np.linalg.inv(Z.T @ Z); u = zz @ Z.T @ r[idx]
            U[key] = u; S2[key] = float(np.sum((r[idx] - Z @ u) ** 2) / (len(idx) - 3)); ZZi[key] = zz
        self.U = U; self.G = {}; self.s2 = {}
        for b in LAB:
            keys = [k for k, idx in self.st.items() if self.rb[idx[0]] == b]
            s2 = float(np.mean([S2[k] for k in keys]))
            G = np.mean([np.outer(U[k], U[k]) for k in keys], 0) - s2 * np.mean([ZZi[k] for k in keys], 0)
            ev, evec = np.linalg.eigh(G); G = (evec * np.maximum(ev, 0)) @ evec.T
            self.G[b] = G; self.s2[b] = s2
        self.history.append({"s2": dict(self.s2), "G_diag": {b: np.diag(self.G[b]).tolist() for b in LAB}})

    def _gls(self):
        p = self.X.shape[1]; A = np.zeros((p, p)); bs = np.zeros(p); bh = np.zeros(p)
        psi = self.sw.yaw_rad.to_numpy()
        for key, idx in self.st.items():
            b = self.rb[idx[0]]; Z = zbasis(psi[idx]); Vj = Z @ self.G[b] @ Z.T + self.s2[b] * np.eye(len(idx))
            Vi = np.linalg.inv(Vj); Xj = self.X[idx]; XV = Xj.T @ Vi
            A += XV @ Xj; bs += XV @ self.ys[idx]; bh += XV @ self.yh[idx]
        self.Ainv = np.linalg.pinv(A); self.ps = self.Ainv @ bs; self.ph = self.Ainv @ bh

    def predict(self, x, y, psi, which="s"):
        X = design_g(x, y, psi, **self.bk); return X @ (self.ps if which == "s" else self.ph)

    def pred_var(self, x, y, psi):
        X = design_g(x, y, psi, **self.bk); return np.einsum("ij,jk,ik->i", X, self.Ainv, X)

    def mp_var(self, psi, rb):
        Z = zbasis(np.asarray(psi, float))
        return np.array([z @ self.G[b] @ z + self.s2[b] for z, b in zip(Z, rb)])

    def kappa(self):
        """lag-1 (0.45 m along x, same y line) correlation of the station coefficients u, per bin"""
        out = {}
        byline = {}
        for key in self.U:
            byline.setdefault(round(key[1], 3), []).append(key)
        for b in LAB:
            num = 0.0; d1 = 0.0; d2 = 0.0
            for line in byline.values():
                line = sorted(line)
                for k0, k1 in zip(line[:-1], line[1:]):
                    if abs(k1[0] - k0[0] - 0.45) > 1e-6 or self.rb[self.st[k0][0]] != b:
                        continue
                    u0 = self.U[k0]; u1 = self.U[k1]; num += u0 @ u1; d1 += u0 @ u0; d2 += u1 @ u1
            phi = float(np.clip(num / np.sqrt(d1 * d2), 0, 0.9)) if d1 > 0 else 0.0
            out[b] = {"phi": phi, "kappa": (1 + phi) / (1 - phi)}
        return out


def ratio_pass(r):
    ok = [0.7 <= v <= 1.4 for v in r.values()]
    return {"ratios": r, "bins_in_range": int(sum(ok)), "pass": bool(sum(ok) >= 3)}


def main():
    OUT2 = BASE / "results/stageM"; OUT2.mkdir(parents=True, exist_ok=True); fo = OUT2 / "STAGEM_RESULT.json"
    if fo.exists():
        raise SystemExit(f"exists, not overwritten: {fo}")
    sw, n = load(); sw = sw[~sw.late].copy(); nn = n[~n.late].copy(); rb = nn.rb.to_numpy()
    s = nn.s_fp.to_numpy(); ht = nn.h_s.to_numpy(); es = nn.e_s.to_numpy()
    sec = ((np.degrees(np.mod(nn.yaw_eval_rad.to_numpy() + np.pi / 4, 2 * np.pi)) // 90).astype(int) % 4) * 90
    arms = {"B00": ("B", "ols", None), "B10u": ("B", "wls", None), "B10c": ("B", "wls", 30), "B01": ("Bns", "ols", None),
            "B11": ("Bns", "wls", None), "BM": ("Bns", "gls", None), "BMs": ("BMs", "gls", None)}
    res = {"prereg": "results/stageM/STAGEM_PREREG.md", "N_e_s_rms": rms_by_bin(es, rb), "sweep_e_s_rms": rms_by_bin(sw.e_s, sw.rb),
           "arms": {}}
    F = {}
    for name, (bn, mode, cap) in arms.items():
        f = Fit(sw, bn, mode, cap); F[name] = f
        hS = f.predict(nn.x_eval, nn.y_eval, nn.yaw_eval_rad, "s"); hH = f.predict(nn.x_eval, nn.y_eval, nn.yaw_eval_rad, "h")
        a = hH - ht; b = hS - hH; tot = s - hS
        bias = {bb: {"total": float(np.mean(tot[rb == bb])), "mean_e_s": float(np.mean(es[rb == bb])),
                     "mean_a": float(np.mean(a[rb == bb])), "mean_b": float(np.mean(b[rb == bb])),
                     "by_yaw_sector": {int(q): {"n": int(((rb == bb) & (sec == q)).sum()),
                                                "mean_e_s": float(np.mean(es[(rb == bb) & (sec == q)])) if ((rb == bb) & (sec == q)).any() else None,
                                                "mean_a": float(np.mean(a[(rb == bb) & (sec == q)])) if ((rb == bb) & (sec == q)).any() else None,
                                                "mean_b": float(np.mean(b[(rb == bb) & (sec == q)])) if ((rb == bb) & (sec == q)).any() else None}
                                       for q in (0, 90, 180, 270)}} for bb in LAB}
        res["arms"][name] = {"basis": bn, "mode": mode, "cap": cap, "n_param": f.X.shape[1], "history": f.history,
                             "rms_a": rms_by_bin(a, rb), "rms_b": rms_by_bin(b, rb), "rms_tot": rms_by_bin(tot, rb),
                             "sweep_insample_resid": rms_by_bin(f.res_s, sw.rb), "bias": bias}
        print(name, "a", {k: round(v, 4) for k, v in res["arms"][name]["rms_a"].items()}, "b", {k: round(v, 4) for k, v in res["arms"][name]["rms_b"].items()},
              "tot", {k: round(v, 4) for k, v in res["arms"][name]["rms_tot"].items()}, flush=True)
    # rule 1
    nb = lambda k: res["arms"][k]["rms_b"]["0-1.5"]
    r1 = {"near_b": {k: nb(k) for k in ("B00", "B10u", "B10c", "B01", "B11")},
          "drop_weighting_uncapped": 1 - nb("B10u") / nb("B00"), "drop_weighting_cap30": 1 - nb("B10c") / nb("B00"),
          "drop_basis": 1 - nb("B01") / nb("B00")}
    r1["cause_i_weighting"] = bool(r1["drop_weighting_uncapped"] >= 0.40); r1["cause_ii_basis"] = bool(r1["drop_basis"] >= 0.40)
    res["rule1"] = r1
    # rules 2 and 3
    eps = np.radians(0.5)
    for name in ("BM", "BMs"):
        f = F[name]; out = {}
        sw_mp = f.mp_var(sw.yaw_rad.to_numpy(), sw.rb.to_numpy())
        out["rule2a_sigma_mp_sweep"] = ratio_pass({bb: float(np.sqrt(np.mean(sw_mp[sw.rb.to_numpy() == bb])) / res["sweep_e_s_rms"][bb]) for bb in LAB})
        n_mp = f.mp_var(nn.yaw_eval_rad.to_numpy(), rb)
        out["rule2a_secondary_N"] = {bb: float(np.sqrt(np.mean(n_mp[rb == bb])) / res["N_e_s_rms"][bb]) for bb in LAB}
        pv = f.pred_var(nn.x_eval, nn.y_eval, nn.yaw_eval_rad); b_act = res["arms"][name]["rms_b"]
        out["rule2b_sigma_fit"] = ratio_pass({bb: float(np.sqrt(np.mean(pv[rb == bb])) / b_act[bb]) for bb in LAB})
        kap = f.kappa(); out["kappa"] = kap; kv = np.array([kap[bb]["kappa"] for bb in rb])
        corrected = not out["rule2b_sigma_fit"]["pass"]
        out["rule2b_corrected"] = ratio_pass({bb: float(np.sqrt(np.mean((kv * pv)[rb == bb])) / b_act[bb]) for bb in LAB}) if corrected else None
        out["bm_gp_triggered"] = bool(corrected and not out["rule2b_corrected"]["pass"])
        hS = f.predict(nn.x_eval, nn.y_eval, nn.yaw_eval_rad, "s")
        slope = (f.predict(nn.x_eval, nn.y_eval, nn.yaw_eval_rad + eps) - f.predict(nn.x_eval, nn.y_eval, nn.yaw_eval_rad - eps)) / (2 * eps)
        fold = np.abs(slope) < 0.3
        def z2(Rs):
            e2 = (s - hS) ** 2 / Rs
            return ({bb: float(np.mean(e2[rb == bb])) for bb in LAB},
                    {bb: {"fold": float(np.mean(e2[(rb == bb) & fold])) if ((rb == bb) & fold).any() else None,
                          "non_fold": float(np.mean(e2[(rb == bb) & ~fold])) if ((rb == bb) & ~fold).any() else None} for bb in LAB})
        Rs_u = pv + n_mp; Rs_c = kv * pv + n_mp
        zu, zuf = z2(Rs_u); zc, zcf = z2(Rs_c)
        primary = zc if corrected else zu
        bias_ok = {bb: abs(res["arms"][name]["bias"][bb]["total"]) <= 0.3 * res["arms"][name]["rms_tot"][bb] for bb in LAB}
        out["rule3"] = {"z2_uncorrected": zu, "z2_uncorrected_fold_split": zuf, "z2_corrected": zc, "z2_corrected_fold_split": zcf,
                        "primary": "corrected" if corrected else "uncorrected", "bins_over_1p4": int(sum(v > 1.4 for v in primary.values())),
                        "bias_ok": bias_ok, "fold_share": {bb: float(fold[rb == bb].mean()) for bb in LAB}}
        out["rule3"]["pass"] = bool(out["rule3"]["bins_over_1p4"] <= 1 and sum(bias_ok.values()) >= 3)
        res["arms"][name]["rules"] = out
        print(name, json.dumps({k: v for k, v in out.items() if k.startswith("rule2")}, default=str)[:900], flush=True)
        print(name, "z2 primary", {k: round(v, 3) for k, v in primary.items()}, "rule3 pass", out["rule3"]["pass"], flush=True)
    res["manifest"] = manifest(__file__, [OUT2 / "STAGEM_PREREG.md"])
    with open(fo, "x") as fh:
        json.dump(res, fh, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    print("rule1", json.dumps(r1))


if __name__ == "__main__":
    main()
