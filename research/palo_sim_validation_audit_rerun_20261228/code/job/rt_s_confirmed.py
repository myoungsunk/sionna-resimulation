"""CONFIRMED MOUNTING (tag 180, anchor diag(-1,1,-1), anchor fed at -45, tag A = +45).
RT first-path s at every transaction of the eight drives and at the 895 sweep poses. Plain RT: no amplitude correction (W1/W2), no fit to measurements.
Scene, solver options and first-path rule are those of the stored F6 RT (H_full.npy, 0.3 threshold, Hann, 4x IFFT); duplicate paths removed.
Trace once at band centre, phase over 33 bins (every 8th of 257). usage: rt_s.py <job> <out npz>; job = sweep | drive name"""
import sys, json, time; import numpy as np, pandas as pd
from pathlib import Path
R = Path('/home/user/w/rt'); sys.path.insert(0, str(R/'pc/P3/code/ref')); import pattern_apply as P
import mitsuba as mi; mi.set_variant('llvm_ad_mono_polarized'); import drjit as dr, sionna.rt as rt
class Two(rt.AntennaPattern):
    def __init__(s): s.patterns = [lambda t, p: (mi.Complex2f(dr.ones(mi.Float, dr.width(t)), 0), mi.Complex2f(dr.zeros(mi.Float, dr.width(t)), 0)), lambda t, p: (mi.Complex2f(dr.zeros(mi.Float, dr.width(t)), 0), mi.Complex2f(dr.ones(mi.Float, dr.width(t)), 0))]
S0 = R/'ev/research/palo_validation_evidence_20261227/PALO_validation/ffd2/run8_scene/cache/scene_f6'
CF = dict(max_depth=3, samples_per_src=100000, max_num_paths_per_src=1000000, synthetic_array=True, los=True, specular_reflection=True, refraction=True, diffraction=False, edge_diffraction=False, diffuse_reflection=False, seed=20260924)
def scene():
    spec = json.loads((S0/'SCENE.json').read_text()); sc = rt.load_scene(); ob = []
    for m in spec['material_bindings']:
        n = 'rm_'+m['object']; mat = rt.ITURadioMaterial(name=n, itu_type=m['itu_type'], thickness=m['thickness_m']) if 'itu_type' in m else rt.RadioMaterial(name=n, relative_permittivity=m['relative_permittivity'], conductivity=m['conductivity'], thickness=m['thickness_m'])
        ob.append(rt.SceneObject(fname=str(S0/m['ply']), name=m['object'], radio_material=mat))
    sc.edit(add=ob); sc.add(rt.Transmitter('tx', position=[5.3564, 0., 1.8])); sc.tx_array = rt.AntennaArray(Two(), mi.Point3f(0, 0, 0)); sc.rx_array = rt.AntennaArray(Two(), mi.Point3f(0, 0, 0)); sc.frequency = 6.5e9; return sc
def trace(sc, sol, pos):
    for k in list(sc.receivers): sc.remove(k)
    for i, p in enumerate(pos): sc.add(rt.Receiver(f'r{i}', position=[float(v) for v in p]))
    r = sol(sc, **CF); nr = len(pos); a = (np.asarray(r.a[0])+1j*np.asarray(r.a[1])).reshape(nr, 2, 1, 2, -1)[:, :, 0]; tau = np.asarray(r.tau).reshape(nr, -1)
    ang = [np.asarray(getattr(r, k)).reshape(nr, -1) for k in ('theta_t', 'phi_t', 'theta_r', 'phi_r')]; it = np.asarray(r.interactions).reshape(3, nr, -1); ob = np.asarray(r.objects).reshape(3, nr, -1); v = np.asarray(r.valid).reshape(nr, -1); out = []
    for i in range(nr):
        k = np.flatnonzero(v[i] & (tau[i] >= 0)); ev = it[:, i, k].T; o = np.where(ev == 0, -1, ob[:, i, k].T.astype(np.int64)); key = [(tuple(e), tuple(q)) for e, q in zip(ev, o)]
        keep = [m for m in range(len(k)) if not any(key[m] == key[n] and abs(tau[i, k[m]]-tau[i, k[n]]) < 1e-12 for n in range(m))]; k = k[keep]; an = [x[i, k].astype(float) for x in ang]
        out.append((tau[i, k].astype(float), an, P.jones_from_iso(a[i][:, :, k], *an)))
    return out
f = 6250.4e6+1.95e6*np.arange(257); g = f[::8]
def bank(n):
    z = np.load(R/f'pv/{n}_bank.npz', allow_pickle=False); j = [int(np.argmin(abs(z['freqs_hz']-v))) for v in g]; assert np.abs(z['freqs_hz'][j]-g).max() < 5e6
    return P.Bank(dict(theta_deg=z['theta_deg'], phi_deg=z['phi_deg'], e_theta=z['e_theta'][j], e_phi=z['e_phi'][j], freqs_hz=g))
rz = lambda d: np.array([[np.cos(np.deg2rad(d)), -np.sin(np.deg2rad(d)), 0], [np.sin(np.deg2rad(d)), np.cos(np.deg2rad(d)), 0], [0, 0, 1.]]); AR = np.diag([1., -1., -1.])
def chan(r, yaw, B):
    tau, an, J = r; E = np.einsum('nij,fnj->fni', J, P.field_world(B[1], rz(180)@AR, an[0], an[1]))*(6.5e9/g[:, None, None])*np.exp(-2j*np.pi*g[:, None]*tau)[..., None]
    return np.stack([np.einsum('fni,fni->f', P.field_world(b, rz(yaw+180), an[2], an[3]), E) for b in B], -1)
def fp(H):
    n = H.shape[-2]; W = np.abs(np.fft.ifft(H*np.hanning(n)[:, None], n=4*n, axis=-2))**2; A = np.sqrt(W.sum(-1)); i = np.argmax(A >= .3*A.max(-1, keepdims=True), -1); p = np.take_along_axis(W, i[..., None, None], -2)[..., 0, :]; return p[..., 0], p[..., 1]   # measured A = RX1 (LP_minus45), B = RX0 (LP_plus45)
def poses(job):
    if job == 'sweep':
        S = pd.read_csv(R/'rf/POSES.csv'); PO = pd.read_csv('/home/user/w/research/awpl_c6_range_error_20261217/inputs/poses.csv', float_precision='round_trip')
        k = S.reset_index().sort_values('eligible_for_comparison', ascending=False, kind='stable').drop_duplicates(['attempt', 'yaw_deg']); j = PO.merge(k[['index', 'attempt', 'yaw_deg', 'x_m']], left_on=['station', 'psi_deg'], right_on=['attempt', 'yaw_deg'], how='left', validate='one_to_one')
        return j.x_m.values, j.y_m.values, j.psi_deg.values, j['index'].values.astype(int)
    z = np.load(R/'drives.npz')[job]; return z[:, 0], z[:, 1], z[:, 2], np.arange(len(z))
if __name__ == '__main__':
    job, out = sys.argv[1:3]; t = time.time(); x, y, yaw, idx = poses(job); xy = np.c_[x, y, np.full(len(x), .232)]; u, inv = np.unique(np.round(xy, 6), axis=0, return_inverse=True); inv = inv.ravel(); sc = scene(); sol = rt.PathSolver(); B = [bank(n) for n in ('LP_plus45', 'LP_minus45')]; a = np.zeros(len(x)); b = np.zeros(len(x)); npath = np.zeros(len(x), int)
    for c in range(0, len(u), 500):
        tr = trace(sc, sol, u[c:c+500])
        for i in np.flatnonzero((inv >= c) & (inv < c+500)): r = tr[inv[i]-c]; a[i], b[i] = fp(chan(r, yaw[i], B)); npath[i] = len(r[0])
    np.savez(out, s=(a-b)/(a+b), pa=a, pb=b, x=x, y=y, yaw=yaw, idx=idx, npath=npath); print(job, len(x), 'poses', len(u), 'positions', round(time.time()-t, 1), 's; paths', np.percentile(npath, [0, 50, 100]))
