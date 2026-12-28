"""Reflected path versus the image-source formula: delay for every material, Jones matrix for metal (PEC)."""
import json, sys
import numpy as np, pandas as pd
import p3lib as L
t = L.load_traces(sys.argv[1]); cond = pd.read_csv(L.P3 / "runs/conditions.csv").set_index("cond")
A = np.array([5.3564, 0, 1.8]); rows = []
for i, c in enumerate(t["cond"]):
    q = cond.loc[c]
    if q.geom == "none": continue
    tag = np.array([q.x, q.y, 0.232]); n = np.array([0, 0, 1.0]) if q.geom == "floor" else np.array([0, 1.0, 0])
    img = A.copy(); k = int(np.argmax(n)); img[k] = 2 * q.plane - A[k]
    d, l = np.linalg.norm(tag - A), np.linalg.norm(tag - img); kr = (tag - img) / l; ki = kr - 2 * (kr @ n) * n
    # E_r = (2 n n^T - I) E_i on a PEC, for fields transverse to the incident direction.
    J = (2 * np.outer(n, n) - np.eye(3)) @ (np.eye(3) - np.outer(ki, ki)) * L.C0 / t["node"][8] / (4 * np.pi * l)
    got = t["jones"][i, 8, 1]
    rows.append(dict(cond=c, geom=q.geom, material=q.material, r=q.r, phi=q.phi, tau_ns=q.tau_ns,
        inc_deg=np.rad2deg(np.arccos(abs(kr @ n))), dtau_ps=((t["tau"][i, 1] - t["tau"][i, 0]) - (l - d) / L.C0) * 1e12,
        jones_rel_err_vs_pec=np.linalg.norm(got - J) / np.linalg.norm(J), jones_ratio_to_pec=np.linalg.norm(got) / np.linalg.norm(J)))
d = pd.DataFrame(rows); d.to_csv(L.P3 / "runs/path_check.csv", index=False)
m = d[d.material == "metal"]
r = dict(n=len(d), max_abs_dtau_ps=float(d.dtau_ps.abs().max()), metal_n=len(m), metal_max_rel_err=float(m.jones_rel_err_vs_pec.max()))
r["status"] = "PASS" if r["metal_max_rel_err"] < .01 and r["max_abs_dtau_ps"] < .1 else "FAIL"
(L.P3 / "runs/path_check.json").write_text(json.dumps(r, indent=1)); print(r); print(d.head(8).to_string())
