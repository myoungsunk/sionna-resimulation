"""Heading CRLB of one reading at the nadir (measurement noise only) and the measured single-reading error."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common2 import *
st = 'R5/campaign_p012/P001'; d = POSES[POSES.station == st]; q = lsq(d.psi_deg.values, d.s_PRIMARY.values); eta = np.hypot(q[1], q[2]); ph = np.arctan2(q[2], q[1])
res = d.s_PRIMARY.values-design(d.psi_deg.values)@q
rt = pd.read_csv(RT/'rt_p1r5_per_sweep.csv').set_index('sweep').loc[st]; cb = pd.read_csv(KP/'results/s01_sweep_combos.csv'); cb = cb[cb.new_name == st]
t = pd.read_csv(KP/'inputs/sweep/sweep_txn.csv'); t = t[t.new_name == st].merge(cb[['rf_dir', 'psi_deg', 's_var', 'n']], on='rf_dir')
D2 = np.angle(np.exp(1j*(2*np.deg2rad(t.psi_deg)-ph))); ok = np.abs(np.sin(D2)) >= .7
err = np.rad2deg((np.sign(D2)*np.arccos(np.clip((t.s_fp-q[0])/eta, -1, 1))-D2)/2)[ok]; g = 1/np.sin(D2[ok])**2; v = t.s_var[ok]
bound = lambda e, var: float(np.rad2deg(np.sqrt(np.mean(var*g/(2*e)**2))))
T = pd.DataFrame([('readings', ok.sum()), ('headings', t.rf_dir[ok].nunique()), ('repeats per heading, median', t.n[ok].median()), ('noise SD of s, rms over headings', np.sqrt(v.mean())),
  ('RT residual from three-coefficient fit', rt.A_res_rms), ('RT contrast eta', rt.A_eta), ('measured residual from fit, rms', rms(res)), ('measured contrast eta', eta),
  ('CRLB, RT response, deg', bound(rt.A_eta, v)), ('CRLB, measured contrast, deg', bound(eta, v)), ('measured error, noise part (scatter within heading), deg', rms(err-err.groupby(t.rf_dir[ok]).transform('mean'))), ('measured error, total, deg', rms(err))], columns=['quantity', 'value'])
print(T.to_string(index=False)); T.to_csv(OUT/'nadir_crlb.csv', index=False)
