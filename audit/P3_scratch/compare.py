import sys, numpy as np, pandas as pd
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width", 250)
ROOT = Path(__file__).resolve().parents[2]; P3 = ROOT / "P3"
me = pd.read_csv(Path(__file__).parent / "my_rows.csv.gz"); th = pd.read_csv(P3 / "runs/distortion_all.csv.gz")
cond = pd.read_csv(P3 / "runs/conditions.csv")
for d in (me, th): d["seq"] = d.groupby("cond").cumcount()
j = me.merge(th, on=["cond", "seq"], suffixes=("", "_p3")); assert len(j) == len(me) == len(th), (len(j), len(me), len(th))
assert (j.kind == j.kind_p3).all() and np.allclose(j.beta, j.beta_p3)
print("ROW-LEVEL rows", len(j), "conditions", j.cond.nunique())
for c in ("db", "deta", "dpsi0", "du_rms", "ds_rms", "eta", "late_frac", "mid_ds_rms", "mid_dpsi0", "mid_deta", "inc_ds_rms", "rho_nat", "eta_los"):
    e = j[c] - j[c + "_p3"]
    if "dpsi" in c: e = (e + 90) % 180 - 90
    tol = 2e-6 * j[c + "_p3"].abs() + 1e-9
    print(f"  {c:11s} max|diff| {e.abs().max():.3g}  n beyond 6-digit rounding {(e.abs() > 5 * tol).sum()}")
big = j[((j.dpsi0 - j.dpsi0_p3 + 90) % 180 - 90).abs() > 1e-3]; print("  dpsi0 diffs >1e-3 deg:", len(big), big[["cond", "kind", "rho", "beta", "dpsi0", "dpsi0_p3", "eta"]].head(8).to_string() if len(big) else "")
# >=20 spread conditions, RT output rows
m = cond[cond.geom != "none"]; pick = pd.concat([m[m.group == "main"].groupby(["geom", "material"]).sample(4, random_state=7), m[m.group != "main"].groupby(["group", "geom"]).sample(1, random_state=7)])
t = j[(j.kind == "rt") & j.cond.isin(pick.cond)]
print("\nSAMPLE (kind=rt, mine | P3):"); print(t[["cond", "group", "geom", "material", "r", "phi", "tau_ns", "rho_nat", "dpsi0", "dpsi0_p3", "deta", "deta_p3", "db", "db_p3", "du_rms", "du_rms_p3"]].to_string(index=False, float_format=lambda v: "%.5g" % v))

d = me.merge(cond[["cond", "group", "geom", "material", "r", "phi", "tau_ns"]], on="cond"); d["stable"] = (d.eta >= .1) & (d.eta_los >= .1)
e0 = d.eta - d.deta; d["dC"] = d.eta * np.cos(2 * np.deg2rad(d.dpsi0)) - e0; d["dT"] = d.eta * np.sin(2 * np.deg2rad(d.dpsi0))
rms = lambda x: float(np.sqrt(np.mean(np.square(x)))) if len(x) else np.nan
def coll(g, f=2.0):
    ok = g[g.stable]; C, T = (g.dC**2).mean(), (g.dT**2).mean()
    return pd.Series(dict(dpsi_rms=rms(ok.dpsi0), deta_rms=rms(g.deta), deta_mean=g.deta.mean(), ds_rms=rms(g.ds_rms), ds_max=g.ds_rms.max(), late=g.late_frac.mean(), mid_ds=rms(g.mid_ds_rms), inc_ds=rms(g.inc_ds_rms),
        mid_dpsi=rms(g[g.mid_eta >= .1].mid_dpsi0), C=C, T=T, nunst=(~g.stable).sum(), rho_nat=g.rho_nat.iloc[0]))
K = ["cond", "group", "geom", "material", "r", "phi", "tau_ns", "kind", "rho"]
c = d[d.kind.isin(["nat", "rho0.3", "sweep"])].groupby(K)[list(d.columns)].apply(coll).reset_index(); main = c[c.group == "main"]
nat, eq, sw = (main[main.kind == k] for k in ("nat", "rho0.3", "sweep"))
print("\n(1) metal sweep tau=0.4: median over 16 positions of beta-RMS |dpsi0| and dpsi/rho")
x = sw[(sw.material == "metal") & np.isclose(sw.tau_ns, .4)].groupby(["geom", "rho"]).dpsi_rms.agg(["median", "min", "max"]).reset_index(); x["per_rho"] = x["median"] / x.rho; print(x.to_string(index=False, float_format=lambda v: "%.3g" % v))
print("  rho0.3-kind cross-check:", eq[(eq.material == "metal") & np.isclose(eq.tau_ns, .4)].groupby("geom").dpsi_rms.median().round(3).to_dict())
print("\n(2) rho=0.3: median over positions of worst-beta RMS(ds) by tau")
mm = eq.groupby(["geom", "material", "tau_ns"]).ds_max.median().unstack("tau_ns"); print(mm.round(4).to_string())
b = []
for (g, m_, r, p), x in eq.sort_values("tau_ns").groupby(["geom", "material", "r", "phi"]):
    bad = x[x.ds_max >= .01].tau_ns; aft = x[x.tau_ns > (bad.max() if len(bad) else 0)].tau_ns; b.append((g, m_, aft.min() if len(aft) else np.inf))
b = pd.DataFrame(b, columns=["geom", "material", "tsep"]); print("  full separation (rho0.3) per geom/material min/median/max:\n", b.groupby(["geom", "material"]).tsep.agg(["min", "median", "max"]).to_string())
for thr in (.005, .02):
    bb = []
    for (g, m_, r, p), x in eq.sort_values("tau_ns").groupby(["geom", "material", "r", "phi"]):
        bad = x[x.ds_max >= thr].tau_ns; aft = x[x.tau_ns > (bad.max() if len(bad) else 0)].tau_ns; bb.append((g, aft.min() if len(aft) else np.inf))
    print("  threshold", thr, pd.DataFrame(bb, columns=["geom", "t"]).groupby("geom").t.median().to_dict())
print("\n(3) fine sweep (RT, plane really moved) vs synthesized phase")
f = d[(d.group == "fine") & (d.kind == "rt")].sort_values("cond").copy(); f["tau0"] = np.select([f.tau_ns < 1, f.tau_ns < 1.5], [.6, 1.2], 1.8); f["k"] = f.groupby(["geom", "r", "tau0"]).cumcount()
y = d[(d.group == "fine") & (d.kind == "synth")].copy(); y["tau0"] = y.tau_ns.round(1); y["k"] = (-y.beta / 22.5).round().astype(int)
jj = f.merge(y, on=["geom", "r", "tau0", "k"], suffixes=("", "_syn")); print("  pairs", len(jj), "nonstable", (~jj.stable).sum())
pp = lambda v: (v.max() - v.min()) / 2
print(jj.groupby(["geom", "tau0", "r"]).agg(rho=("rho_nat", "first"), amp=("dpsi0", pp), amp_syn=("dpsi0_syn", pp), mn=("dpsi0", "min"), mx=("dpsi0", "max"), mean=("dpsi0", "mean"), dtau_span_ns=("tau_ns", lambda v: v.max() - v.min())).round(3).to_string())
e = jj.dpsi0 - jj.dpsi0_syn; print("  synth-RT dpsi0: RMS %.3f max %.3f deg | excluding k=0 (identical by construction): RMS %.3f | by tau0:" % (rms(e), e.abs().max(), rms(e[jj.k > 0])), jj.assign(e=e).groupby("tau0").e.apply(rms).round(3).to_dict(), "by geom:", jj.assign(e=e).groupby("geom").e.apply(rms).round(3).to_dict())
print("  one cycle path length c/f_mid = %.2f cm ; tau step total %.4f ns" % (299792458 / 6.5e9 * 100, 15 / 16 / 6.5))
print("\n(4) material, tau<=1.0: median of per-condition beta-RMS |dpsi0|")
for k, x in (("nat", nat), ("rho0.3", eq)):
    t = x[x.tau_ns <= 1.0].groupby(["geom", "material"])[["rho_nat", "dpsi_rms", "deta_rms"]].median(); print(k); print(t.round(4).to_string())
    for g in ("floor", "wall"): print("   ", g, "metal/plasterboard dpsi ratio %.2f, max/min over 3 materials %.2f" % (t.loc[(g, "metal"), "dpsi_rms"] / t.loc[(g, "plasterboard"), "dpsi_rms"], t.loc[g].dpsi_rms.max() / t.loc[g].dpsi_rms.min()))
print("\n(5) type classification (nat, ds_rms>=thr; factor f)")
for thr in (.01, .005, .02, 0.0):
    for fac in (2.0, 1.5, 3.0):
        n = nat[nat.ds_rms >= thr].copy(); n["v"] = np.where(n.C > fac * n["T"], "contrast", np.where(n["T"] > fac * n.C, "phase", "similar"))
        n["grp"] = np.where(n.geom == "wall", "wall", np.where(n.phi.abs() == 45, "floor±45", "floor0/90"))
        print("  thr", thr, "f", fac, "n", len(n), n.groupby(["grp", "v"]).size().unstack(fill_value=0).to_dict("index"))
print("  unstable nat phases", int(nat.nunst.sum()), "of", 16 * len(nat), "; sweep worst per (geom,mat,tau,rho) group:", int(sw.groupby(["geom", "material", "tau_ns", "rho"]).nunst.sum().max()))
print("\n(6) tau=6 ns, metal: median over positions of fraction of psi whose first tap moved >1 tap later")
print(sw[np.isclose(sw.tau_ns, 6)].groupby(["geom", "material", "rho"]).late.median().unstack("rho").round(3).to_string())
print("  wall metal tau6 rho1.5 median dpsi_rms:", sw[np.isclose(sw.tau_ns, 6) & (sw.material == "metal") & (sw.rho == 1.5)].groupby("geom").dpsi_rms.median().round(1).to_dict())
print("\n(7) rho0.3 metal: 30% LE vs single-frequency (median over positions of beta-RMS of RMS(ds))")
print(eq[eq.material == "metal"].groupby(["geom", "tau_ns"])[["ds_rms", "mid_ds", "inc_ds", "mid_dpsi"]].median().round(4).loc[(slice(None), [0.2, 0.4, 1.0, 1.8, 3.0, 6.0]), :].assign(ratio=lambda t: t.mid_ds / t.ds_rms).to_string())
print("\n(a-table spot) metal sweep medians dpsi/deta:"); print(sw[(sw.material == "metal") & sw.tau_ns.round(1).isin([.4, 1.2, 3.0]) & sw.rho.isin([.1, .3, .5, 1, 2])].groupby(["geom", "tau_ns", "rho"])[["dpsi_rms", "deta_rms", "deta_mean"]].median().round(3).unstack("rho").to_string())
