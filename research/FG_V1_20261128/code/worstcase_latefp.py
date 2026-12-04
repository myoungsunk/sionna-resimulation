"""Worst-case packets for packet-quality weighting: late first path (e_r > 1 m).  Output results/WORSTCASE_LATEFP.json (x mode).
Sets: N1-N6 routes, R2/R4/R5 (aB_m0 Full), 200-station corridor sweep, Office routes (anchor (5, 2.2, 2.65)).
Reports counts, geometry (distance, anchor bearing in the body frame), the regime-filter view (P(NLOS)), the V1-feature
AUROC for the event on the corridor sets, and for R2/R4/R5 the native vs B detector taps from the PALO zip (packets.csv.gz).
"""
import sys, json, hashlib, datetime
import numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score
from common import I, OUT
import fgu

fo = OUT + "/WORSTCASE_LATEFP.json"; MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); DZ = float(MOD["dz"]); G1 = I.rsplit("/INTEGRITY_DIAG_001", 1)[0]
ZIP = sys.argv[1] if len(sys.argv) > 1 else "/tmp/qszip/x/pulse/metrics/packets.csv.gz"
FE = ["abs_s_fp", "delay_rms_ns", "early4", "early16", "peak_diff_ns", "detector_delay_span_ns", "detector_s_span", "log_fp_power", "eta_fp_win80",
      "jones_diversity", "tap_pol_var80", "s_diff4"]
P = dict(N=I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz",
         R=G1 + "/MOUNT45_VALIDATION_20261116/frozen_inputs/OFFICE_CORRIDOR_TRANSFER_FIX_20261026/6a69a36ad0f5_OBSERVATION_FEATURES_LABELS.csv.gz",
         sweep=I + "/dist_unc_m8/step3_sweep/dev_02/code/SWEEP_FEATURES.csv.gz", office=I + "/dist_unc_m8/office_transfer/OFFICE_ROUTE_FEATURES.csv.gz")


def prep(d, ax, ay, name):
    d = d.copy(); rho = np.hypot(d.x_eval - ax, d.y_eval - ay); d["er"] = d.range_m - np.sqrt(rho ** 2 + DZ ** 2)
    yaw = d.yaw_eval_rad if "yaw_eval_rad" in d else np.radians(d.yaw_deg)
    d["bearing_deg"] = np.degrees(np.angle(np.exp(1j * (np.arctan2(ay - d.y_eval, ax - d.x_eval) - yaw)))); d["rho"] = rho; d["set"] = name
    pn, _ = fgu.regime_pnlos(d.range_m.to_numpy(), d.log_fp_power.to_numpy(), MOD["power_baseline"]); d["pnlos"] = pn; return d


r = pd.read_csv(P["R"]); s = pd.read_csv(P["sweep"]); s = s[s["valid"].astype(bool)]
A = pd.concat([prep(pd.read_csv(P["N"]), 10, 0, "N"), prep(r[r.case.str.endswith("aB_m0") & (r.channel == "full")], 10, 0, "R"), prep(s, 10, 0, "sweep"),
               prep(pd.read_csv(P["office"]), 5, 2.2, "office")], ignore_index=True)
A["late"] = A.er > 1.0; L = A[A.late]; C = A[A.set != "office"]
out = dict(note=__doc__, counts={k: dict(late=int(v.late.sum()), rows=int(len(v))) for k, v in A.groupby("set")},
           office_late_los=int((L.set.eq("office") & L.los.eq(True)).sum()) if "los" in L else None,
           corridor_late=L[L.set != "office"][["set", "route", "pose_id", "x_eval", "y_eval", "er", "s_fp", "abs_s_fp", "bearing_deg", "pnlos",
                                              "detector_delay_span_ns", "detector_s_span", "jones_diversity", "delay_rms_ns"]].round(4).to_dict("records"),
           corridor_late_max_pnlos=float(L[L.set != "office"].pnlos.max()),
           auroc_corridor={f: float(roc_auc_score(C.late[np.isfinite(C[f])], C[f][np.isfinite(C[f])])) for f in FE})
Z = pd.read_csv(ZIP); Z = Z[Z.env == "Corridor"]; zz = Z.pivot_table(index=["route", "pose_id"], columns="detector", values="full_tap")
out["corridor_native_minus_B_tap_hist"] = {str(int(k)): int(v) for k, v in (zz["native"] - zz["B"]).value_counts().sort_index().items()}
out["R_late_native_vs_B"] = [dict(route=row.route, pose_id=int(row.pose_id), rows=Z[(Z.route == row.route) & (Z.pose_id == row.pose_id)][["detector", "full_tap", "los_tap", "s_fp", "e_s_mp"]].to_dict("records"))
                             for row in L[L.set == "R"].itertuples()]
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
out["manifest"] = dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), sha256={k: sha(v) for k, v in {**P, "zip_packets": ZIP, "script": __file__}.items()})
with open(fo, "x") as fh: json.dump(out, fh, indent=1, default=str)
print(json.dumps({k: out[k] for k in ("counts", "office_late_los", "corridor_late_max_pnlos", "corridor_native_minus_B_tap_hist")}))
print({k: round(v, 3) for k, v in out["auroc_corridor"].items()})
for x in out["corridor_late"]: print({k: x[k] for k in ("set", "route", "pose_id", "x_eval", "er", "s_fp", "bearing_deg", "pnlos", "detector_delay_span_ns", "jones_diversity")})
