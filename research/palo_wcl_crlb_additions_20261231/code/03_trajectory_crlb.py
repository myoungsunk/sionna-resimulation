"""Fisher information of the start pose (x0, y0, psi0) on Loop and Zigzag, relative motion taken as exact."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common2 import *
AX, AY, H = kc.AX, kc.AY, kc.H; b1 = kc.CFG['range_model']['b1_m_fitted']; rows = []; rk = []
for route in ('Loop', 'Zigzag'):
    d = kc.load_paper(route, need_s=False); x, y, p = d['x'], d['y'], d['psi']; dx, dy = x-AX, y-AY; dd = np.hypot(dx, dy); L2 = dd**2+H*H; jr = 1/np.sqrt(L2)+2*b1*H*H/L2**2
    G0 = np.stack([np.ones_like(x), 0*x, -(y-y[0])], 1); G1 = np.stack([0*x, np.ones_like(x), x-x[0]], 1); Hr = (dx*jr)[:, None]*G0+(dy*jr)[:, None]*G1; Hs = d['hx'][:, None]*G0; Hs[:, 2] += d['dh']
    kr = np.isfinite(d['rng']) & (d['rng'] > .5) & (d['rng'] < 15); ks = np.isfinite(d['s']); Vr, Vs = np.interp(dd, kc.GR, kc.VR), np.interp(dd, kc.GR, kc.VS)
    J = lambda Hm, k, V, F=None: (Hm[k].T/V[k])@Hm[k] if F is None else Hm[k].T@np.linalg.solve(corr_cov(x[k], y[k], p[k], np.sqrt(V[k]), F), Hm[k])
    Jr, Jrw = J(Hr, kr, Vr, kc.FR), J(Hr, kr, Vr); Js = J(Hs, ks, Vs, kc.FS); v = np.array([-dy[0], dx[0], 1.])       # rotation about the anchor
    for nm, M in (('range only', Jr), ('range + s', Jr+Js)):
        sv = np.linalg.svd(M, compute_uv=False); rk.append(dict(route=route, observations=nm, rank=int((sv > 1e-9*sv[0]).sum()), smallest_to_largest=sv[-1]/sv[0], info_along_rotation=v@M@v))
    for nm, M in (('noise only', J(Hs, ks, PACKET_SD[zone(dd)]**2)+Jr), ('noise + model error, independent', J(Hs, ks, Vs)+Jrw), ('noise + model error, correlated Gaussian', Js+Jr)):
        rows.append(dict(route=route, error_model=nm, n_s=int(ks.sum()), n_range=int(kr.sum()), crlb_heading_deg=np.rad2deg(np.sqrt(np.linalg.inv(M)[2, 2])), crlb_position_known_deg=np.rad2deg(1/np.sqrt(M[2, 2]))))
E1 = pd.read_csv(KP/'results/s05_table1.csv'); E1 = E1[(E1.arm == 'H2') & (E1.case == 'new kappa_s and kappa_r')].set_index('route').heading_deg
T = pd.DataFrame(rows); T['ekf_rmse_deg'] = T.route.map(E1); T['ekf_to_crlb'] = T.ekf_rmse_deg/T.crlb_heading_deg; print(T.round(3).to_string(index=False)); T.to_csv(OUT/'trajectory_crlb.csv', index=False)
K = pd.DataFrame(rk); print(K.to_string(index=False)); K.to_csv(OUT/'rank_check.csv', index=False)
# heading offset that the real residuals produce, position known. b_loop3_rf is the same recording as Loop (longer window) and is left out.
rows = []
for nm in ('Loop', 'Zigzag', 'B_box', 'b_seam055_rf', 'c2a_rf', 'c2orig_rf', 'c2s_rf', 'c2t_rf'):
    d = kc.load_paper(nm) if nm in ('Loop', 'Zigzag') else kc.load_r30(nm); C = corr_cov(d['x'], d['y'], d['psi'], np.sqrt(d['V']), kc.FS); S = np.linalg.solve(C, np.c_[d['dh'], d['e']]); j = d['dh']@S[:, 0]; jw = np.sum(d['dh']**2/d['V'])
    off, offw = d['dh']@S[:, 1]/j, np.sum(d['dh']*d['e']/d['V'])/jw; rows.append(dict(recording=nm, n=len(d['e']), offset_deg=np.rad2deg(off), crlb_deg=np.rad2deg(j**-.5), ratio=off*j**.5, offset_independent_deg=np.rad2deg(offw), crlb_independent_deg=np.rad2deg(jw**-.5), ratio_independent=offw*jw**.5))
O = pd.DataFrame(rows); print(O.round(2).to_string(index=False)); print('rms ratio: correlated %.2f, independent %.2f' % (rms(O.ratio), rms(O.ratio_independent))); O.to_csv(OUT/'drive_offset_check.csv', index=False)
