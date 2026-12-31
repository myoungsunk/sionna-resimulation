"""Not used in the letter. Three-coefficient interpolation against raw-curve interpolation, and heading error predicted from other locations."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common2 import *
G = np.arange(0, 360, 1.)
def curve(p, y):
    o = np.argsort(p % 360); p, y = (p % 360)[o], np.asarray(y)[o]; return np.interp(G, np.r_[p[-1]-360, p, p[0]+360], np.r_[y[-1], y, y[0]])
C = np.array([np.mean([curve(d.psi_deg.values, d.s_PRIMARY.values) for d in (POSES[POSES.station == s] for s in v)], 0) for v in VISITS])
at = lambda c, p: np.interp(p % 360, np.r_[G, 360], np.r_[c, c[0]]); pick = lambda u, use: np.array([np.interp(u, U[use], C[use, k]) for k in range(360)])
R = centerline_lolo(); R['raw'] = np.nan
for j in R['loc'].unique(): k = R['loc'] == j; R.loc[k, 'raw'] = at(pick(U[j], np.arange(len(U)) != j), R.psi[k].values)
A = pd.read_csv(IN/'offcenter_predictions.csv', encoding='utf-8-sig'); A['raw'] = np.nan; q = np.stack([np.interp(A.u, U, Q[:, k]) for k in range(3)], 1); assert np.allclose((design(A.psi.values)*q).sum(1), A.E, atol=1e-7)
for u in A.u.unique(): k = A.u == u; A.loc[k, 'raw'] = at(pick(u, np.ones(len(U), bool)), A.psi[k].values)
T = pd.DataFrame([dict(data='centerline, location left out', poses=len(R), three_coefficient=rms(R.s-R.pred), raw_curve=rms(R.s-R.raw)), dict(data='35 stops off the centerline', poses=len(A), three_coefficient=rms(A.s-A.E), raw_curve=rms(A.s-A.raw))]); print(T.round(3).to_string(index=False)); T.to_csv(OUT/'interpolation_comparison.csv', index=False)
eta = np.hypot(q[:, 1], q[:, 2]); D2 = np.angle(np.exp(1j*(2*np.deg2rad(A.psi.values)-np.arctan2(q[:, 2], q[:, 1])))); sl = 2*eta*np.abs(np.sin(D2)); A['err'] = np.rad2deg((np.sign(D2)*np.arccos(np.clip((A.s-q[:, 0])/eta, -1, 1))-D2)/2); A['z'] = zone(A.u); sg = R.groupby('z').res.apply(rms)
A['p2'] = (A.z.map(sg)**2+A.sd**2/A.n)/sl**2; A['n2'] = A.sd**2/sl**2; K = A[np.abs(np.sin(D2)) >= .7]
T = pd.DataFrame([dict(horizontal_distance_m=ZONES[i], poses=len(d), actual_deg=rms(d.err), predicted_deg=np.rad2deg(np.sqrt(d.p2.mean())), one_reading_noise_deg=np.rad2deg(np.sqrt(d.n2.mean()))) for i, d in K.groupby('z')]); print(T.round(1).to_string(index=False)); T.to_csv(OUT/'heldout_heading_error.csv', index=False)
