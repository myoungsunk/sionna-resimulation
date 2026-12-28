"""Cloud feasibility check: same scene, same solver options as M7/RT1, one trace at band centre, many receivers per call."""
import sys, time, json, numpy as np, mitsuba as mi, drjit as dr
mi.set_variant('llvm_ad_mono_polarized') if 'llvm_ad_mono_polarized' in mi.variants() else None
import sionna.rt as rt
from pathlib import Path
sys.path.insert(0, str(Path.home()/'w/x'))
import pattern_apply as P
class Two(rt.AntennaPattern):
    def __init__(s): s.patterns = [lambda t, p: (mi.Complex2f(dr.ones(mi.Float, dr.width(t)), 0), mi.Complex2f(dr.zeros(mi.Float, dr.width(t)), 0)), lambda t, p: (mi.Complex2f(dr.zeros(mi.Float, dr.width(t)), 0), mi.Complex2f(dr.ones(mi.Float, dr.width(t)), 0))]
S0 = Path.home()/'w/ev/research/palo_validation_evidence_20261227/PALO_validation/ffd2/run8_scene/cache/scene_f6'
CFG = dict(max_depth=3, samples_per_src=100000, max_num_paths_per_src=1000000, synthetic_array=True, los=True, specular_reflection=True, refraction=True, diffraction=False, edge_diffraction=False, diffuse_reflection=False, seed=20260924)
def scene(folder=S0, anchor=(5.3564, 0., 1.8), f=6.5e9):
    spec = json.loads((folder/'SCENE.json').read_text()); sc = rt.load_scene(); ob = []
    for m in spec['material_bindings']:
        n = 'rm_'+m['object']; mat = rt.ITURadioMaterial(name=n, itu_type=m['itu_type'], thickness=m['thickness_m']) if 'itu_type' in m else rt.RadioMaterial(name=n, relative_permittivity=m['relative_permittivity'], conductivity=m['conductivity'], thickness=m['thickness_m'])
        ob.append(rt.SceneObject(fname=str(folder/m['ply']), name=m['object'], radio_material=mat))
    sc.edit(add=ob); sc.add(rt.Transmitter('tx', position=list(anchor)))
    sc.tx_array = rt.AntennaArray(Two(), mi.Point3f(0, 0, 0)); sc.rx_array = rt.AntennaArray(Two(), mi.Point3f(0, 0, 0)); sc.frequency = f; return sc
def trace(sc, pos, solver=[None], **kw):
    solver[0] = solver[0] or rt.PathSolver()
    for k in list(sc.receivers): sc.remove(k)
    for i, p in enumerate(pos): sc.add(rt.Receiver(f'r{i}', position=[float(v) for v in p]))
    r = solver[0](sc, **{**CFG, **kw}); a = np.asarray(r.a[0])+1j*np.asarray(r.a[1]); ntx = 1; nr = len(pos)
    a = a.reshape(nr, 2, ntx, 2, -1)[:, :, 0]; tau = np.asarray(r.tau).reshape(nr, -1); ang = [np.asarray(getattr(r, k)).reshape(nr, -1) for k in ('theta_t', 'phi_t', 'theta_r', 'phi_r')]
    it = np.asarray(r.interactions).reshape(CFG['max_depth'], nr, -1); ob = np.asarray(r.objects).reshape(CFG['max_depth'], nr, -1); v = np.asarray(r.valid).reshape(nr, -1); out = []
    for i in range(nr):
        k = np.flatnonzero(v[i] & (tau[i] >= 0)); out.append(dict(tau=tau[i, k].astype(float), ang=[x[i, k].astype(float) for x in ang], J=P.jones_from_iso(a[i][:, :, k], *[x[i, k].astype(float) for x in ang]), ev=it[:, i, k].T, ob=np.where(it[:, i, k].T == 0, -1, ob[:, i, k].T.astype(np.int64))))
    return out
if __name__ == '__main__':
    import pandas as pd
    q = pd.read_csv(Path.home()/'w/s/rf/POSES.csv'); u = q.drop_duplicates(['x_m', 'y_m']); pos = u[['x_m', 'y_m', 'z_m']].values
    t = time.time(); sc = scene(); print('scene', time.time()-t)
    for n in (1, len(pos)):
        t = time.time(); r = trace(sc, pos[:n]); print(n, 'rx', round(time.time()-t, 2), 's; paths', [len(x['tau']) for x in r][:40])
    import pickle; pickle.dump(dict(u=u.reset_index(drop=True), r=r), open(Path.home()/'w/sweep_trace.pkl', 'wb'))
    print(r[0]['J'][np.argmin(r[0]['tau'])]*1)
