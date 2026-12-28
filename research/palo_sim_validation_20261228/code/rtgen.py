"""RT with a choice of scene, antenna mounting, extra objects and diffraction. Built on rt_s_confirmed.py (same solver options, bank, first-path rule)."""
import sys; _a = sys.argv; sys.argv = ['x']; sys.path.insert(0, '/mnt/project-files/psi0_cause_20261228/code'); from rt_s_confirmed import *; import rt_s_confirmed as RC; sys.argv = _a
from concurrent.futures import ThreadPoolExecutor
OFF = Path('/home/user/w/office/research/OFFICE_DATA_ALL_20261118'); MET = json.loads((OFF/'maps/inputs/SCENE_METADATA.json').read_text())
def build(kind, extra=()):
    if kind == 'corridor': sc = RC.scene()
    else:
        sc = rt.load_scene(); ob = [rt.SceneObject(fname=str(OFF/'full360/pilot/S01/scene'/(m['object']+'.ply')), name=m['object'], radio_material=rt.ITURadioMaterial(name='rm_'+m['object'], itu_type=m['itu_type'], thickness=m['thickness_m'])) for m in MET['materials']]
        sc.edit(add=ob); sc.add(rt.Transmitter('tx', position=MET['anchor'])); sc.tx_array = rt.AntennaArray(Two(), mi.Point3f(0, 0, 0)); sc.rx_array = rt.AntennaArray(Two(), mi.Point3f(0, 0, 0)); sc.frequency = 6.5e9
    if extra: sc.edit(add=[rt.SceneObject(mi_mesh=m, name=n, radio_material=r) for m, n, r in extra])
    return sc
def box(cx, cy, z0, z1, lx, ly):
    v = np.array([[cx+a*lx/2, cy+b*ly/2, z] for z in (z0, z1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]); f = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
    m = mi.Mesh('body', 8, 12); p = mi.traverse(m); p['vertex_positions'] = v.astype(np.float32).ravel(); p['faces'] = f.astype(np.uint32).ravel(); p.update(); return m
def person(cx, cy): return [(box(cx, cy, 0., 1.7, .3, .45), 'body', rt.RadioMaterial(name='rm_body', relative_permittivity=35., conductivity=5., thickness=.3))]
def power(sc, xyz, yaw, stored=False, chunk=500, tr=None, **kw):
    """first-path powers of ports A, B at every pose (one position per pose allowed to repeat)"""
    B = [bank(n) for n in ('LP_plus45', 'LP_minus45')] if not hasattr(power, 'B') else power.B; power.B = B; old = dict(RC.CF); RC.CF.update(kw); sol = rt.PathSolver(); u, inv = np.unique(np.round(xyz, 6), axis=0, return_inverse=True); inv = inv.ravel(); a = np.zeros(len(yaw)); b = a.copy(); n = np.zeros(len(yaw), int); d = np.zeros(len(yaw))
    try:
        for c in range(0, len(u), chunk):
            t = trace(sc, sol, u[c:c+chunk])
            for i in np.flatnonzero((inv >= c) & (inv < c+chunk)):
                r = t[inv[i]-c]; n[i] = len(r[0])
                if not n[i]: a[i] = b[i] = np.nan; continue
                if stored: tau, an, J = r; E = np.einsum('nij,fnj->fni', J, P.field_world(B[0], AR, an[0], an[1]))*(6.5e9/g[:, None, None])*np.exp(-2j*np.pi*g[:, None]*tau)[..., None]; H = np.stack([np.einsum('fni,fni->f', P.field_world(q, rz(yaw[i]), an[2], an[3]), E) for q in B], -1); b[i], a[i] = fp(H)
                else: a[i], b[i] = fp(chan(r, yaw[i], B))
                d[i] = r[0].min()
    finally: RC.CF.clear(); RC.CF.update(old)
    return a, b, n, d
