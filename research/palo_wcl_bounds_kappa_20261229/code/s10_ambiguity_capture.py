"""Heading ambiguity: the four symmetric candidate trajectories under the calibrated model, and EKF capture vs initial heading offset.
ekf_off.py is ekf.py with one line changed so that the existing psi0_off_deg and psi0_sig_deg arguments can be set from outside."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *; import ekf_off as ekf
SEEDS = ekf.SEEDS; i0 = int(np.argmin(np.abs(sx))); psi_a = .5*np.arctan2(B[i0], A[i0]); p0s = np.rad2deg(.5*np.arctan2(B, A))
print('nadir alignment heading %.2f deg ; station psi0 %.1f .. %.1f deg ; station offsets %.3f .. %.3f' % (np.rad2deg(psi_a), p0s.min(), p0s.max(), C0.min(), C0.max()))
KAP = {r: (kap_lag(r, FS, 100, False), kap_lag(r, FR, 50, True)) for r in ('Loop', 'Zigzag')}; rows = []
for route in ('Loop', 'Zigzag'):
    d = load_paper(route); dx, dy, p, V, h = d['x']-AX, d['y']-AY, d['psi'], d['V'], d['h']; U = d['U']; turn = np.rad2deg(np.abs(.5*(U[1:, 2]+U[:-1, 2])*np.diff(U[:, 0])).sum())
    def refl(al): c, s_ = np.cos(2*al), np.sin(2*al); return AX+c*dx+s_*dy, 2*al-p
    for nm, (xa, pa) in {'180-deg rotation about anchor': (AX-dx, p+np.pi), 'reflection about polarization axis': refl(psi_a), 'reflection about perpendicular axis': refl(psi_a+np.pi/2)}.items():
        dh = hs(xa, pa)[0]-h; rows.append(dict(route=route, alternative=nm, rms_ds=np.sqrt(np.mean(dh**2)), discrimination_sigma_white=np.sqrt(np.sum(dh**2/V)), discrimination_sigma_kappa=np.sqrt(np.sum(dh**2/(KAP[route][0]*V))), odometry='turn direction kept' if 'rotation' in nm else 'turn direction flipped (total |turn| %.0f deg)' % turn))
print('A) alternatives that leave every range unchanged: difference of predicted s under the calibrated model'); A_ = pd.DataFrame(rows); print(A_.round(3).to_string(index=False)); A_.to_csv(RES/'s10_candidates.csv', index=False)
res = []
for route in ('Loop', 'Zigzag'):
    ekf.COV['kappa_s'] = KAP[route][0]
    for mode in ('P0 sigma 3 deg (draft)', 'P0 sigma = max(3, offset)'):
        for off in (0, 10, 20, 30, 40, 45, 50, 60, 75, 90, 135, 180):
            ekf.COV['_off'] = float(off); ekf.COV['_sig'] = 3. if mode.startswith('P0 sigma 3') else float(max(3, off)); r, tr, chk = ekf.run(route, 'H2', kr=KAP[route][1]); hh = tr['h']; fin = np.median(hh[int(.8*hh.shape[0]):], 0)
            res.append(dict(route=route, P0=mode, offset_deg=off, head_rmse_med=r.head_rmse.median(), pos_cm_med=100*r.xy_rmse.median(), settled_within_15deg=int((np.abs(fin) < 15).sum()), near_180=int((np.abs(np.abs(fin)-180) < 25).sum()), final_abs_err_med=np.median(np.abs(fin)), final_abs_err_max=np.abs(fin).max()))
    print(route, 'done', flush=True)
R = pd.DataFrame(res); R.to_csv(RES/'s10_initial_offset_capture.csv', index=False); print('B) EKF capture: initial heading offset +/-off alternating over the 20 seeds; settle = median error over the last 20% of the run'); print(R.round(2).to_string(index=False))
