import sys; sys.argv=['x']
from chk import *
C6 = W/'s/c6/research/awpl_c6_range_error_20261217'; PO = pd.read_csv(C6/'inputs/poses.csv'); S22 = pd.read_csv(C6/'calibration/stations_22.csv'); SW = pd.read_csv(C6/'calibration/sweeps_26.csv')
D = pd.read_csv(W/'s/rf/POSES.csv'); H = np.load(W/'s/rf/H_full.npy', mmap_mode='r'); HL = None
k = D.reset_index().sort_values('eligible_for_comparison', ascending=False, kind='stable').drop_duplicates(['attempt', 'yaw_deg']); j = PO.merge(k[['index', 'attempt', 'yaw_deg']], left_on=['station', 'psi_deg'], right_on=['attempt', 'yaw_deg'], how='left'); i = j['index'].astype(int).values
a, b = fp_obs(np.asarray(H[i][..., 0])); 
st = pd.read_csv(W/'x/station_poses.csv').set_index('pose_id')
PO['rt'] = (b-a)/(a+b); PO['rt'] *= np.sign(np.corrcoef(PO.rt, PO.s_PRIMARY)[0, 1]); pid = D.pose_id.values[i]; PO['los'] = st.s_L4.reindex(pid).values; PO['los'] *= np.sign(np.corrcoef(PO.los.fillna(0), PO.s_PRIMARY)[0, 1])
print('pose rms meas-RT', np.sqrt(((PO.rt-PO.s_PRIMARY)**2).mean()), 'meas-LoS', np.sqrt(((PO.los-PO.s_PRIMARY)**2).mean()), 'corr', PO[['rt', 'los', 's_PRIMARY']].corr().values.round(3))
def coef(c):
    R = []
    for n in SW.station:
        p = PO[PO.station == n]; p = p[np.isfinite(p[c])]; q = 2*np.deg2rad(p.psi_deg); x = np.linalg.lstsq(np.c_[np.ones(len(p)), np.cos(q), np.sin(q)], p[c], rcond=None)[0]; r = p[c]-np.c_[np.ones(len(p)), np.cos(q), np.sin(q)]@x; R.append([p.dx_m.median(), *x, r.std()])
    R = pd.DataFrame(R, columns=['dx', 'c0', 'a', 'b', 'res']); return R.groupby(R.dx.diff().ge(.05).cumsum()).mean()
M, T, L = coef('s_PRIMARY'), coef('rt'), coef('los'); A = lambda q: np.hypot(q.a, q.b); ph = lambda q: np.rad2deg(np.arctan2(q.b, q.a))/2
print(pd.DataFrame(dict(dx=M.dx, th=np.rad2deg(np.arctan(abs(M.dx)/1.568)), A_meas=A(M), A_rt=A(T), A_los=A(L), c0_meas=M.c0, c0_rt=T.c0, c0_los=L.c0, ph_meas=ph(M), ph_rt=ph(T), ph_los=ph(L), res_meas=M.res, res_rt=T.res)).round(3).to_string())
for n, q in (('rt', T), ('los', L)): print(n, 'rms d: A', np.sqrt(np.mean((A(M)-A(q))**2)), 'c0', np.sqrt(np.mean((M.c0-q.c0)**2)), 'phase', np.sqrt(np.mean((ph(M)-ph(q))**2)), 'corr A', np.corrcoef(A(M), A(q))[0, 1])
