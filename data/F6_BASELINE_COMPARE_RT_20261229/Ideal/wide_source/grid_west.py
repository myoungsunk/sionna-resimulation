import json,sys,time
from pathlib import Path
import numpy as np
from run_f6_rt import load_runtime,capture_trace,load_scene
root=Path('/work')
core,_,versions=load_runtime(Path('/ref'))
from qclean_uwb.drivesim.rf_store import load_banks
from qclean_uwb.scenarios.corridor import ANCHOR_ROTATION,rot_z
P=core.P
sp=json.loads((root/'scene_f6/SCENE.json').read_text())
cfg=json.loads((root/'M7_RT_CONFIG.json').read_text())['solver']
ax,ay,az=[sp["anchor"][k+"_m"] for k in "xyz"]
length,width=sp["map"]["approximate_plan_dimensions_m"]
height=sp["map"]["ceiling_height_m"]
setup=core.CorridorSetup(length_m=length,width_m=width,height_m=height,anchor_x_m=ax,anchor_y_m=ay,anchor_standoff_m=height-az,robot_antenna_z_m=sp["tag"]["z_m"])
scene=load_scene(core,root/'scene_f6',sp,setup)
solver=core.rt.PathSolver()
f=np.linspace(6e9,7e9,513)
bins=np.arange(0,513,16).tolist()
assert len(bins)==33
objects={int(o.object_id):n for n,o in scene.objects.items()}
print(versions,objects, f[[0,256,-1]],setup.anchor_position,flush=True)
def exact_bins(core, scene, solver, config, banks, frequencies, yaws, path):
    """Synthesize each bin's own paths and delays, with no cross-bin matching."""
    from qclean_uwb.drivesim import pattern_apply as patterns

    none = int(core.rt.constants.InteractionType.NONE)
    all_tau, all_angles, all_events, all_objects, all_jones = [], [], [], [], []
    for k, frequency in enumerate(frequencies):
        scene.frequency = float(frequency)
        result = solver(scene, **config)
        tau = np.asarray(result.tau).ravel().astype(float)
        iso = (np.asarray(result.a[0]) + 1j * np.asarray(result.a[1])).reshape(2, 2, -1)
        angles = np.array([np.asarray(getattr(result, a)).ravel()
                           for a in ("theta_t", "phi_t", "theta_r", "phi_r")], dtype=float)
        interactions = np.asarray(result.interactions).reshape(config["max_depth"], -1).T
        objects = np.asarray(result.objects).reshape(config["max_depth"], -1).T
        los = np.flatnonzero(np.all(interactions == none, axis=1))
        if len(los) != 1 or not np.isfinite(tau).all() or np.any(tau < 0):
            raise ValueError(f"Expected one valid direct path in bin {k}")
        jones = patterns.jones_from_iso(iso, *angles)
        all_tau.append(tau)
        all_angles.append(angles.T)
        all_events.append(interactions)
        all_objects.append(np.where(interactions == none, -1, objects.astype(np.int64)))
        all_jones.append(jones)
        if (k + 1) % 64 == 0:
            print(f"{path.stem}: {k+1}/{len(frequencies)} direct bins", flush=True)
    np.savez_compressed(path, node_freq_hz=frequencies, bin_path_offsets=np.r_[0, np.cumsum(
        [len(tau) for tau in all_tau])], tau=np.concatenate(all_tau), ang=np.concatenate(all_angles),
        jones=np.concatenate(all_jones), interactions=np.concatenate(all_events),
        objects=np.concatenate(all_objects))
    return
import csv,os

stations=[(ax+round((i-10)*.3,3),ay) for i in range(21)]
rows=[dict(x_m=x,y_m=y,psi_deg=q) for x,y in stations for q in range(0,360,10)]
jobs=[('A_%03d'%i,x,y) for i,(x,y) in enumerate(stations)]
for i,r in enumerate(rows):
    if i%36>=18:continue
    for e in range(2):
        angle=np.deg2rad(float(r['psi_deg']))
        d=(1-2*e)*.01155
        x=float(r['x_m'])+d*np.cos(angle)
        y=float(r['y_m'])+d*np.sin(angle)
        jobs.append(('el_%04d'%(i*2+e),x,y))
if sys.argv[1]=='pilot':raise ValueError('Use worker count and rank for ideal-only RT')
else:
    n,w=map(int,sys.argv[1:])
    jobs=sorted(jobs,key=lambda v:v[1],reverse=False)
    jobs=jobs[w::n]+[v for j,v in enumerate(jobs) if j%n!=w]
for tag,x,y in jobs:
    path=root/'wide_rays'/(tag+'.npz')
    import fcntl
    if tag.startswith('el_'):
        i=int(tag[3:])
        mate=i+36+(1-2*(i%2))
        matefile=path.with_name('el_%04d.npz'%mate)
        if matefile.exists() and not path.exists():
            try:os.link(matefile,path)
            except FileExistsError:pass
    if path.exists():continue
    lockfile=path.with_suffix('.lck').open('a')
    try: fcntl.flock(lockfile.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError: continue
    if path.exists():continue
    t=time.time()
    temp=path.with_suffix('.tmp.npz')
    direct=False
    try:
        raw,nodes=capture_trace(core,scene,solver,cfg,f,bins,dict(tag=tag,x=x,y=y),setup)
        np.savez_compressed(temp,**raw,nodes=nodes,x=x,y=y)
    except ValueError as exc:
        if not str(exc).startswith((tag+": PATH_SET_CHANGED_WITH_FREQUENCY","Conflicting metadata at ","Unaligned path metadata at ")):raise
        scene.receivers['rx'].position=core.mi.Point3f(*setup.robot_position(x,y).tolist())
        direct=True
        exact_bins(core,scene,solver,cfg,None,f,[],temp)
    os.replace(temp,path)
    print('DONE',tag,x,y,direct,round(time.time()-t,2),flush=True)
