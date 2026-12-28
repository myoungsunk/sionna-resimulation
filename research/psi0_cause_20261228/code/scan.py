"""What turns the fitted polarisation axis psi0 beyond -1.8 m? RT scan at the 895 sweep poses, one physical change at a time.
Exploratory (measured sweep already seen). Written before any RT number below was computed:
 a change counts as reproducing the phenomenon only if left-out psi0 (6 stations, dx <= -1.8) moves from RT -7.5 toward measured -17.3 by at least half (<= -12.4), right-out psi0 (dx >= 1.8, measured +6.4, RT 9.5)
 stays within 5 deg of measured, and the pose rms to measured s in |dx| >= 1.65 drops by >= 10 %. Winner is then checked on the eight drives, which take no part in the scan."""
import sys; sys.path.insert(0, '/mnt/project-files/rt_triplets_20261228/code'); from rt_s import *; import os, pickle
from multiprocessing import get_context
PO = pd.read_csv('/home/user/w/research/awpl_c6_range_error_20261217/inputs/poses.csv'); MS = PO.s_PRIMARY.values; DX = PO.dx_m.values
Rx = lambda d: np.array([[1, 0, 0], [0, np.cos(np.deg2rad(d)), -np.sin(np.deg2rad(d))], [0, np.sin(np.deg2rad(d)), np.cos(np.deg2rad(d))]]); Ry = lambda d: np.array([[np.cos(np.deg2rad(d)), 0, np.sin(np.deg2rad(d))], [0, 1, 0], [-np.sin(np.deg2rad(d)), 0, np.cos(np.deg2rad(d))]])
def scene_mod(metal=(), drop=()):
    spec = json.loads((S0/'SCENE.json').read_text()); sc = rt.load_scene(); ob = []
    for m in spec['material_bindings']:
        if m['object'] in drop: continue
        n = 'rm_'+m['object']; mat = rt.ITURadioMaterial(name=n, itu_type='metal', thickness=.01) if m['object'] in metal else rt.ITURadioMaterial(name=n, itu_type=m['itu_type'], thickness=m['thickness_m']) if 'itu_type' in m else rt.RadioMaterial(name=n, relative_permittivity=m['relative_permittivity'], conductivity=m['conductivity'], thickness=m['thickness_m'])
        ob.append(rt.SceneObject(fname=str(S0/m['ply']), name=m['object'], radio_material=mat))
    sc.edit(add=ob); sc.add(rt.Transmitter('tx', position=[5.3564, 0., 1.8])); sc.tx_array = rt.AntennaArray(Two(), mi.Point3f(0, 0, 0)); sc.rx_array = rt.AntennaArray(Two(), mi.Point3f(0, 0, 0)); sc.frequency = 6.5e9; return sc
def H(r, B, Rt, Ra=AR, mod=None, los=False):
    tau, an, J = r
    if los: k = [int(np.argmin(tau))]; tau, an, J = tau[k], [x[k] for x in an], J[k]
    E = np.einsum('nij,fnj->fni', J, P.field_world(B[0], Ra, an[0], an[1]))*(6.5e9/g[:, None, None])*np.exp(-2j*np.pi*g[:, None]*tau)[..., None]
    F = [P.field_world(b, Rt, an[2], an[3]) for b in B]
    if mod is not None: F = mod(F, Rt, an)
    return np.stack([np.einsum('fni,fni->f', f, E) for f in F], -1)
def sval(T, inv, yaw, B, tilt=np.eye(3), Ra=AR, mod=None, los=False):
    a, b = np.array([fp(H(T[inv[i]], B, rz(yaw[i])@tilt, Ra, mod, los)) for i in range(len(yaw))]).T; return (a-b)/(a+b)
def score(s):
    q = 2*np.deg2rad(PO.psi_deg.values); X = np.c_[np.ones(len(q)), np.cos(q), np.sin(q)]; R = []
    for n in PO.station.unique(): k = (PO.station == n).values; c = np.linalg.lstsq(X[k], s[k], rcond=None)[0]; R.append((np.median(DX[k]), np.rad2deg(np.arctan2(c[2], c[1]))/2, np.hypot(c[1], c[2])))
    R = np.array(R); o = np.abs(DX) >= 1.65; w = lambda z: R[z, 1].mean(); return dict(L=w(R[:, 0] < -1.65), R=w(R[:, 0] > 1.65), In=w(np.abs(R[:, 0]) < 1.65), ampL=R[R[:, 0] < -1.65, 2].mean(), ampR=R[R[:, 0] > 1.65, 2].mean(), rmsL=np.sqrt(np.mean((s-MS)[o & (DX < 0)]**2)), rmsR=np.sqrt(np.mean((s-MS)[o & (DX > 0)]**2)), rms_in=np.sqrt(np.mean((s-MS)[~o]**2)), curve=np.round(R[np.argsort(R[:, 0]), 1], 1).tolist())
def job(a):
    n, tr, kw = a; return dict(cond=n, **score(sval(TR[tr], INV, YAW, BK, **kw)))
def init():
    global BK, INV, YAW, U
    x, y, YAW, _ = poses('sweep'); U, INV = np.unique(np.round(np.c_[x, y, np.full(len(x), .232)], 6), axis=0, return_inverse=True); INV = INV.ravel(); BK = [bank(n) for n in ('LP_plus45', 'LP_minus45')]
if __name__ == '__main__':
    init(); sol = rt.PathSolver(); TR = {'base': trace(scene(), sol, U)}; pn = [m['object'] for m in json.loads((S0/'SCENE.json').read_text())['material_bindings']]
    for p in pn: TR['metal:'+p] = trace(scene_mod(metal=[p]), sol, U)
    W = [p for p in pn if p[:4] in ('left', 'righ', 'rear')]; TR['metal:all walls'] = trace(scene_mod(metal=W), sol, U); TR['no floor'] = trace(scene_mod(drop=['floor']), sol, U); TR['metal:everything'] = trace(scene_mod(metal=pn), sol, U)
    J = [(k, k, {}) for k in TR]+[('direct path only', 'base', dict(los=True))]
    for d in (-15, -10, -5, 5, 10, 15): J += [(f'anchor tilt about y {d}', 'base', dict(Ra=Ry(d)@AR)), (f'anchor tilt about x {d}', 'base', dict(Ra=Rx(d)@AR)), (f'anchor turn {d}', 'base', dict(Ra=rz(d)@AR)), (f'tag pitch {d}', 'base', dict(tilt=Ry(d))), (f'tag roll {d}', 'base', dict(tilt=Rx(d)))]
    with get_context('fork').Pool(4) as p: r = p.map(job, J, chunksize=1)
    r = [dict(cond='MEASURED', **score(MS))]+r; pickle.dump(TR['base'], open('/home/user/w/cause/base_trace.pkl', 'wb')); d = pd.DataFrame(r); d.to_csv('/mnt/project-files/psi0_cause_20261228/results/scan.csv', index=False); pd.set_option('display.width', 220); print(d.drop(columns='curve').round(3).to_string()); print(d.curve[0]); print(d.curve[1])
