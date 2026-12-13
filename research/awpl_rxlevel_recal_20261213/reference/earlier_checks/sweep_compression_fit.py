"""Per-station compression exponent g of the measured station sweep (s_meas as published).
usage: python sweep_compression_fit.py <station_sweep_points.csv> <out csv>
Model: s = c0 + amp * (c^g - s^g)/(c^g + s^g), c = cos^2(psi - psi0), s = sin^2(psi - psi0). g = 1 is cos 2(psi - psi0)."""
import sys, numpy as np, pandas as pd
from scipy.optimize import least_squares
P = pd.read_csv(sys.argv[1])
def sg(psi, g, psi0):
    c = np.cos(psi - psi0) ** 2; s = np.sin(psi - psi0) ** 2; return (c ** g - s ** g) / (c ** g + s ** g)
rows = []
for (st, dx), G in P.groupby(["station", "dx_m"]):
    p = np.radians(G.psi_deg.values); y = G.s_meas.values; ok = np.isfinite(y); p, y = p[ok], y[ok]
    X = np.c_[np.ones(len(p)), np.cos(2 * p), np.sin(2 * p)]; c = np.linalg.lstsq(X, y, rcond=None)[0]; r1 = np.sqrt(np.mean((y - X @ c) ** 2)); ps0 = 0.5 * np.arctan2(c[2], c[1]); best = None
    for g0 in (0.4, 0.8, 1.3):
        f = least_squares(lambda q: q[3] + q[2] * sg(p, q[0], q[1]) - y, [g0, ps0, 1.0, 0.0], bounds=([0.05, ps0 - 0.6, 0.3, -0.4], [4, ps0 + 0.6, 1.2, 0.4]))
        if best is None or f.cost < best.cost: best = f
    rows.append(dict(station=st.split("/")[-1], dx=dx, hi_dbm=np.nanpercentile(np.maximum(G.meas_A_dbm, G.meas_B_dbm), 90), eta_cos=np.hypot(c[1], c[2]), rms_cos=r1, g=best.x[0], amp=best.x[2], c0=best.x[3],
                     psi0_cos=np.degrees(ps0), psi0_g=np.degrees(best.x[1]), rms_g=np.sqrt(np.mean(best.fun ** 2))))
pd.DataFrame(rows).sort_values("dx").round(4).to_csv(sys.argv[2], index=False)
