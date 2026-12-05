"""Stage T (2026-12-05, exploratory): anchor TX1 (-45 deg port) on N1-N6 as a second anchor polarisation in the same room.
Inputs: results/n1n6_tx1_v1/OBSERVATION_FEATURES.csv.gz (TX1 s_fp, Snowball commit 066162e4), TX0 inputs as stageP_common,
FFD banks (native/, copies of the repository-root LFS objects).

Part 1  h_FFD for TX1: wideband CIR from the banks with the anchor transmitting on LP_minus45 (same ANCHOR_ROTATION), native30
        FP tap, as source_model.py.  Checked by recomputing TX0 against N_HFFD.csv.gz.  Written: results/stageT/N_HFFD_TX1.csv.gz,
        SWEEP_HFFD_TX1.csv.gz (sweep poses, for when the TX1 sweep s arrives).
Part 2  the two ports on N: e_s per port, corr(e_s0, e_s1), rms(h0 + h1), rms(s0 + s1) by distance bin.
Part 3  anchor mount-rotation sensitivity: h_FFD with the anchor turned by delta about its boresight (0.5, 1, 2, 5 deg), rms of
        the change of h on N, TX0 and TX1, against e_s.
Part 4  patch model (stageP S2 structure, port -45 = mirror, anchor port +45 for TX0, mirror for TX1), weighted least squares
        (one reweight by bin 1/sigma^2 of the s residual, ratio cap 30), started from stageP S2|ALL200|s_fp:
          J0  fit: sweep TX0 (all stations, yaw 30 deg)                     -> in-room "transfer" to N TX1 (port change only)
          J1  fit: sweep TX0 + N TX0 (every 8th packet)                     -> N TX1
          J2  fit: sweep TX0 + N TX0 + N TX1 (every 8th packet each)        -> both ports
          J2h same rows, target h_FFD (capacity, no multipath)
          J2d J2 plus an anchor-rotation parameter for TX1 rows; TX1 data = s1 + [h1_FFD(delta = 2 deg) - h1_FFD(0)] (injected)
        Reported on all N packets of both ports (late rows out): rms(h - h_FFD), rms(s - h), bias; sweep TX0 rms(h - h_FFD).
Output (x mode): results/stageT/STAGET_TX1.json and the two CSVs.  Runtime: several tens of minutes (Part 4).
"""
import json, sys, time
import numpy as np
import pandas as pd
from scipy.optimize import least_squares
from stageP_common import *
from stageP_ffd_structure import load_banks, bank_pattern

OUT_T = BASE / "results/stageT"
TX1_FEAT = BASE / "results/n1n6_tx1_v1/OBSERVATION_FEATURES.csv.gz"


def rz(d):
    c, s = np.cos(d), np.sin(d); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def geo_r(x, y, yaw, delta=0.0):
    """stageP_common.geo with the anchor frame RA @ Rz(delta) (rotation about the anchor boresight)"""
    Ran = RA @ rz(delta)
    x = np.asarray(x, float); y = np.asarray(y, float); yaw = np.asarray(yaw, float)
    k = np.stack([x - AX, y - AY, np.full_like(x, TZ - AZ)], 1); dist = np.linalg.norm(k, axis=1); k /= dist[:, None]
    tha, pha, ta, pa = sph(k @ Ran); ta = ta @ Ran.T; pa = pa @ Ran.T
    c, s = np.cos(yaw), np.sin(yaw)
    dlt = np.stack([-(c * k[:, 0] + s * k[:, 1]), -(-s * k[:, 0] + c * k[:, 1]), -k[:, 2]], 1)
    tht, pht, tt, pt = sph(dlt)
    rot = lambda v: np.stack([c * v[:, 0] - s * v[:, 1], s * v[:, 0] + c * v[:, 1], v[:, 2]], 1)
    tt, pt = rot(tt), rot(pt)
    dots = {("t", "t"): np.sum(ta * tt, 1), ("t", "p"): np.sum(ta * pt, 1), ("p", "t"): np.sum(pa * tt, 1), ("p", "p"): np.sum(pa * pt, 1)}
    return dict(tha=tha, pha=pha, ta=ta, pa=pa, tht=tht, pht=pht, tt=tt, pt=pt, dots=dots, D=dist / C0 * 1e9 / DT, n=len(x), dist=dist)


def hffd(B, x, y, yaw, tx, delta=0.0, chunk=1500):
    """wideband FP-tap s from the banks; anchor transmits on LP_plus45 (tx 0) or LP_minus45 (tx 1)"""
    pa_ = bank_pattern(B, "LP_plus45" if tx == 0 else "LP_minus45"); pp = bank_pattern(B, "LP_plus45"); pm = bank_pattern(B, "LP_minus45")
    out = []
    for i in range(0, len(x), chunk):
        G = geo_r(np.asarray(x)[i:i + chunk], np.asarray(y)[i:i + chunk], np.asarray(yaw)[i:i + chunk], delta)
        et, ep = pa_(G["tha"], G["pha"]); E = et[..., None] * G["ta"][None] + ep[..., None] * G["pa"][None]
        delay = np.exp(-2j * np.pi * (FREQ - FREQ[0])[:, None] * G["dist"][None] / C0) / FREQ[:, None]
        H = []
        for pat in (pp, pm):
            a, b = pat(G["tht"], G["pht"]); h = a[..., None] * G["tt"][None] + b[..., None] * G["pt"][None]
            H.append(np.sum(h * E, -1) * delay)
        H = np.stack(H, -1).transpose(1, 0, 2)
        out.append(s_fp_from_cir(np.fft.ifft(H * WIN[None, :, None], n=NT, axis=1) * NF))
    return np.concatenate(out)


def s_model(M, p, G, tx):
    """PatchModel.s with the anchor on port +45 (tx 0) or its mirror (tx 1)"""
    C, tau = M.unpack(p); tau_t = tau / DT
    A = M.comps(C, G["tha"], G["pha"], mirror=(tx == 1)); frac = G["D"] - np.round(G["D"]); nrel = np.arange(-12, 13); ports = []
    for mir in (False, True):
        T = M.comps(C, G["tht"], G["pht"], mirror=mir); cir = np.zeros((G["n"], len(nrel)), complex)
        for ja, (ca, _) in enumerate(M.terms):
            for jt, (ct, _) in enumerate(M.terms):
                amp = A[:, ja] * T[:, jt] * G["dots"][(ca, ct)]
                if np.any(amp):
                    cir += amp[:, None] * gtab(nrel[None, :] - frac[:, None] - tau_t[ja] - tau_t[jt])
        ports.append(cir)
    return s_fp_from_cir(np.stack(ports, -1))


def main():
    OUT_T.mkdir(parents=True, exist_ok=True); fo = OUT_T / "STAGET_TX1.json"
    if fo.exists():
        raise SystemExit(f"exists, not overwritten: {fo}")
    sw, n = load(); n1 = pd.read_csv(TX1_FEAT)[["route", "pose_id", "s_fp", "range_m", "fp_tap"]]
    n = n.merge(n1.rename(columns={"s_fp": "s1", "range_m": "range1", "fp_tap": "tap1"}), on=["route", "pose_id"], validate="one_to_one")
    B = load_banks(); res = {"note": "exploratory; N1-N6 in the sweep corridor"}
    t0 = time.time()
    # Part 1
    h0 = hffd(B, n.x_eval, n.y_eval, n.yaw_eval_rad, 0); res["check_tx0_vs_N_HFFD_max_abs"] = float(np.abs(h0 - n.h_s).max())
    n["h1"] = hffd(B, n.x_eval, n.y_eval, n.yaw_eval_rad, 1)
    n[["route", "pose_id", "h1"]].rename(columns={"h1": "h_s_tx1"}).to_csv(OUT_T / "N_HFFD_TX1.csv.gz", index=False, float_format="%.9f")
    sw1 = hffd(B, sw.x_eval, sw.y_eval, sw.yaw_rad, 1)
    pd.DataFrame({"x_eval": sw.x_eval, "y_eval": sw.y_eval, "yaw_deg": sw.yaw_deg, "h_s_tx1": sw1}).to_csv(OUT_T / "SWEEP_HFFD_TX1.csv.gz", index=False, float_format="%.9f")
    print("part1", round(time.time() - t0), "s", res["check_tx0_vs_N_HFFD_max_abs"], flush=True)
    # Part 2 (late: either port late by range)
    n["e1"] = n.s1 - n.h1; n["late1"] = (n.range1 - n.h_r) > 1.0
    nn = n[~n.late & ~n.late1].copy(); rb = nn.rb.to_numpy()
    res["N_rows_both_ports_not_late"] = int(len(nn))
    res["part2"] = {"rms_e_s_tx0": rms_by_bin(nn.e_s, rb), "rms_e_s_tx1": rms_by_bin(nn.e1, rb),
                    "corr_e_s_tx0_tx1": {b: float(np.corrcoef(nn.e_s[rb == b], nn.e1[rb == b])[0, 1]) for b in LAB},
                    "rms_h0_plus_h1": rms_by_bin(nn.h_s + nn.h1, rb), "rms_s0_plus_s1": rms_by_bin(nn.s_fp + nn.s1, rb),
                    "rms_e0_plus_e1": rms_by_bin(nn.e_s + nn.e1, rb), "mean_e_s_tx0": mean_by_bin(nn.e_s, rb), "mean_e_s_tx1": mean_by_bin(nn.e1, rb)}
    print("part2", json.dumps(res["part2"]), flush=True)
    # Part 3
    res["part3_rotation"] = {}
    for d in (0.5, 1.0, 2.0, 5.0):
        r = {}
        for tx, href in ((0, nn.h_s.to_numpy()), (1, nn.h1.to_numpy())):
            hd = hffd(B, nn.x_eval, nn.y_eval, nn.yaw_eval_rad, tx, np.radians(d)); r[f"tx{tx}"] = rms_by_bin(hd - href, rb)
        res["part3_rotation"][str(d)] = r; print("part3", d, json.dumps(r), flush=True)
    hinj = hffd(B, nn.x_eval, nn.y_eval, nn.yaw_eval_rad, 1, np.radians(2.0)) - nn.h1.to_numpy()
    # Part 4
    M = PatchModel([-3, -1, 0, 1, 3], [-3, -1, 1, 3])
    p_start = np.array(json.load(open(OUT / "STAGEP_PATCH_PARAMS.json"))["S2|ALL200|s_fp"])
    swk = sw[~sw.late & ((sw.yaw_deg.round().astype(int) % 30) == 0)]
    sub = nn.iloc[::8]
    blocks = {"sw0": (geo_r(swk.x_eval, swk.y_eval, swk.yaw_rad), 0, swk.s_fp.to_numpy(), swk.h_ffd.to_numpy(), swk.rb.to_numpy()),
              "n0": (geo_r(sub.x_eval, sub.y_eval, sub.yaw_eval_rad), 0, sub.s_fp.to_numpy(), sub.h_s.to_numpy(), sub.rb.to_numpy()),
              "n1": (geo_r(sub.x_eval, sub.y_eval, sub.yaw_eval_rad), 1, sub.s1.to_numpy(), sub.h1.to_numpy(), sub.rb.to_numpy())}
    inj_sub = hinj[::8]
    Gn = geo_r(nn.x_eval, nn.y_eval, nn.yaw_eval_rad); Gsw = blocks["sw0"][0]
    arms = {"J0": (["sw0"], "s", False), "J1": (["sw0", "n0"], "s", False), "J2": (["sw0", "n0", "n1"], "s", False),
            "J2h": (["sw0", "n0", "n1"], "h", False), "J2d": (["sw0", "n0", "n1"], "s_inj", True)}
    res["part4"] = {}
    for name, (use, target, with_delta) in arms.items():
        t1 = time.time()
        def ys(bk):
            G, tx, s_, h_, _ = blocks[bk]
            if target == "h":
                return h_
            return s_ + (inj_sub if (target == "s_inj" and bk == "n1") else 0)
        Y = np.concatenate([ys(bk) for bk in use]); RB = np.concatenate([blocks[bk][4] for bk in use])
        def pred(p):
            q = p[:-1] if with_delta else p; out = []
            for bk in use:
                G, tx, _, _, rbk = blocks[bk]
                if with_delta and tx == 1:
                    S = sub if bk.startswith("n") else swk
                    G = geo_r(S.x_eval, S.y_eval, S.yaw_eval_rad if bk.startswith("n") else S.yaw_rad, p[-1])
                out.append(s_model(M, q, G, tx))
            return np.concatenate(out)
        x0 = np.r_[p_start, 0.0] if with_delta else p_start.copy(); w = np.ones(len(Y))
        for it in range(2):
            r = least_squares(lambda p: (pred(p) - Y) * np.sqrt(w), x0, method="trf", x_scale="jac", max_nfev=3000)
            x0 = r.x
            if it == 0:
                s2 = pd.Series((pred(r.x) - Y) ** 2).groupby(RB).mean(); w = 1.0 / s2.reindex(RB).to_numpy(); w = np.maximum(w, w.max() / 30); w /= w.max()
        q = r.x[:-1] if with_delta else r.x
        h0m = s_model(M, q, Gn, 0); h1m = s_model(M, q, Gn, 1); hsw = s_model(M, q, Gsw, 0)
        res["part4"][name] = {"rows": int(len(Y)), "nfev": int(r.nfev), "seconds": round(time.time() - t1), "delta_deg": float(np.degrees(r.x[-1])) if with_delta else None,
                              "N_tx0_h_minus_hFFD": rms_by_bin(h0m - nn.h_s, rb), "N_tx1_h_minus_hFFD": rms_by_bin(h1m - nn.h1, rb),
                              "N_tx0_s_minus_h": rms_by_bin(nn.s_fp - h0m, rb), "N_tx1_s_minus_h": rms_by_bin(nn.s1 - h1m, rb),
                              "N_tx0_bias": mean_by_bin(nn.s_fp - h0m, rb), "N_tx1_bias": mean_by_bin(nn.s1 - h1m, rb),
                              "sweep_tx0_h_minus_hFFD": rms_by_bin(hsw - blocks["sw0"][3], blocks["sw0"][4]), "params": r.x.tolist()}
        print(name, json.dumps({k: v for k, v in res["part4"][name].items() if k != "params"}), flush=True)
    res["manifest"] = manifest(__file__, [TX1_FEAT, OUT / "STAGEP_PATCH_PARAMS.json", *BANKS.values()])
    with open(fo, "x") as f:
        json.dump(res, f, indent=1)
    print("wrote", fo)


if __name__ == "__main__":
    main()
