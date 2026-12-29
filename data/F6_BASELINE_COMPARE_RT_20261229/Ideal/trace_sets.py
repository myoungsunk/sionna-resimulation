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
banks=load_banks(Path('/ref'))
f=banks[0].freqs_hz
bins=core.node_bins(len(f),"17")
objects={int(o.object_id):n for n,o in scene.objects.items()}
print(versions,objects, f[[0,128,-1]],setup.anchor_position,flush=True)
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
from project import groups
import csv,os
positions=[('P2a',k/50,0.) for k in range(-15,16)]+[('P2b',k/50,0.) for k in range(60,91)]+[('P3',k*.3,y) for y in [-.3,.3] for k in range(-10,11)]
rows=[(a,ax+dx,ay+dy,psi) for a,dx,dy in positions for psi in range(0,360,10)]
assert len(rows)==3744
assert {int(k):v for k,v in objects.items()}=={i+1:m['object'] for i,m in enumerate(sp['material_bindings'])}
def trace(i,x,y):
    tag='pos_%05d'%i
    path=root/'rays'/(tag+'.npz')
    if not path.exists():
        try:
            raw,nodes=capture_trace(core,scene,solver,cfg,f,bins,dict(tag=tag,x=x,y=y),setup)
            np.savez_compressed(path,**raw,nodes=nodes,x=x,y=y)
        except ValueError as exc:
            if not str(exc).startswith((tag+": PATH_SET_CHANGED_WITH_FREQUENCY","Conflicting metadata at ","Unaligned path metadata at ")):raise
            scene.receivers['rx'].position=core.mi.Point3f(*setup.robot_position(x,y).tolist())
            exact_bins(core,scene,solver,cfg,banks,f,[],path)
    return path
if sys.argv[1]=='A':
    from project import project
    n,w=map(int,sys.argv[2:])
    for i in range(w,len(positions),n):
        a,dx,dy=positions[i]
        out=root/('fit_%03d.npz'%i)
        if out.exists():continue
        start=time.time()
        path=trace(i,ax+dx,ay+dy)
        yaw=np.arange(0,360,10)
        h,l,(tau,ev,ob,v)=project(path,yaw)
        np.savez_compressed(out,h=h,l=l,tau=tau,event=ev,ob=ob,v=v,yaw=yaw,freq=f,x=ax+dx,y=ay+dy,direct='bin_path_offsets' in np.load(path))
        print('DONE',i,a,dx,dy,time.time()-start,flush=True)
    sys.exit(0)
from project import groups
rh=P.Bank(dict(np.load('RHCP_bank.npz')))
assert np.array_equal(f,rh.freqs_hz)
n,w=map(int,sys.argv[2:])
def endpoint(i):
    a,x,y,psi=rows[i//2]
    delta=(1-2*(i%2))*.01155
    return x+delta*np.cos(np.deg2rad(psi)),y+delta*np.sin(np.deg2rad(psi)),psi
# Both members use the same phase center after 180 deg yaw plus port exchange.
# Reproject each distinct antenna yaw on the common channel separately.
jobs=[j*72+p for j in list(range(62,104))+list(range(0,62)) for p in range(36)]
for job in jobs[w::n]:
    x,y,psi=endpoint(job)
    t=time.time()
    mate=job+36+(1-2*(job%2))
    if all((root/'bc'/('el_%04d.npz'%i)).exists() for i in (job,mate)):continue
    path=trace(104+job,x,y)
    for i in (job,mate):
        xx,yy,psi=endpoint(i)
        assert np.hypot(xx-x,yy-y)<1e-12
        out=root/'bc'/('el_%04d.npz'%i)
        if out.exists():continue
        with np.load(path) as z:raw=dict(z)
        H=np.empty((len(f),2),complex)
        L=np.empty_like(H)
        used=np.zeros(len(f),int)
        for ids,tau,ang,J,ev,ob in groups(raw):
            used[ids]+=1
            k,=np.flatnonzero((ev==0).all(axis=1))
            assert abs(tau[k]*299792458.-np.linalg.norm([x-ax,y-ay,1.568]))<1e-5
            tx=P.field_world(banks[0],ANCHOR_ROTATION,*ang[:2],ids)
            rx=np.stack([P.field_world(b,rot_z(psi),*ang[2:],ids) for b in (banks[0],rh)])
            v=np.einsum('rbni,bni->brn',rx,np.einsum('bnij,bnj->bni',J,tx))*np.exp(-2j*np.pi*f[ids,None]*tau[None,:])[:,None,:]
            H[ids]=v.sum(-1)
            L[ids]=v[:,:,k]
            np.testing.assert_allclose(H[ids],P.channel_from_jones(J,tau,f[ids],rx,tx[None])[:,:,0],atol=1e-16,rtol=1e-11)
            if 128 in ids:meta=dict(tau=tau,event=ev,ob=ob,v=v[list(ids).index(128)])
        assert (used==1).all() and np.isfinite(H).all() and np.isfinite(L).all()
        np.savez_compressed(out,h=H,l=L,x=x,y=y,psi=psi,i=i,direct='bin_path_offsets' in raw,**meta)
        print('DONE',i,x,y,'bin_path_offsets' in raw,round(time.time()-t,2),flush=True)
