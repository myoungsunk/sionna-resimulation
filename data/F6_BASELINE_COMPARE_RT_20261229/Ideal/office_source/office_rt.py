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
from office import OfficeSetup
setup=OfficeSetup(anchor_standoff_m=2.7-1.8,robot_antenna_z_m=.232)
assert np.allclose(setup.anchor_position,[5.,2.2,1.8])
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
import csv
rows=list(csv.DictReader(open("reference_poses.csv")))
assert len(rows)==756
rh=P.Bank(dict(np.load('RHCP_bank.npz')))
assert np.array_equal(f,rh.freqs_hz)
assert {int(k):v for k,v in objects.items()}=={i+1:m['object'] for i,m in enumerate(sp['material_bindings'])}
from project import project
n,w=map(int,sys.argv[1:])
assert 0<=w<n<=20
for task in range(w,21+len(rows),n):
    if task<21:
        indices=[task]
    else:
        station_id,j=divmod(task-21,36)
        i=station_id*72+j*2
        indices=[21+i,21+station_id*72+2*((j+18)%36)+1]
    for i in indices:
        t=time.time()
        station=i<21
        if station:
            r=rows[36*i]
            x=float(r['x_m'])
            y=float(r['y_m'])
            tag='A_%03d'%i
            out=root/('fit_%03d.npz'%i)
        else:
            i-=21
            r=rows[i//2]
            psi=float(r['psi_deg'])
            dx=(1-2*(i%2))*.01155
            x=float(r['x_m'])+dx*np.cos(np.deg2rad(psi))
            y=float(r['y_m'])+dx*np.sin(np.deg2rad(psi))
            tag='el_%04d'%i
            out=root/'bc'/(tag+'.npz')
        if out.exists():continue
        assert setup.position_allowed(x,y) and setup.los_status(x,y)['clear']
        path=root/'rays'/('site_%04d.npz'%task)
        if not path.exists() and task in (0,21) and (root/'rays'/(tag+'.npz')).exists():
            path=root/'rays'/(tag+'.npz')
        if not path.exists():
            try:
                raw,nodes=capture_trace(core,scene,solver,cfg,f,bins,dict(tag=tag,x=x,y=y),setup)
                np.savez_compressed(path,**raw,nodes=nodes,x=x,y=y)
            except ValueError as exc:
                if not str(exc).startswith((tag+": PATH_SET_CHANGED_WITH_FREQUENCY","Conflicting metadata at ","Unaligned path metadata at ")):raise
                scene.receivers['rx'].position=core.mi.Point3f(*setup.robot_position(x,y).tolist())
                exact_bins(core,scene,solver,cfg,banks,f,[],path)
        if station:
            yaw=np.arange(0,360,10)
            h,l,(tau,event,ob,v)=project(path,yaw)
            idx=np.arange(36*i,36*i+36)
            np.savez_compressed(out,h=h,l=l,idx=idx,yaw=yaw,tau=tau,event=event,ob=ob,v=v,freq=f)
            print('A_DONE',i,x,y,len(tau),round(time.time()-t,2),flush=True)
            continue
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
