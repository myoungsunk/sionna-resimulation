import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from project import *
from gate import harmonic
rows=list(csv.DictReader(open("reference_poses.csv")))
coords=list(dict.fromkeys((float(r['x_m']),float(r['y_m'])) for r in rows))
assert len(coords)==len(set(r['attempt'] for r in rows))==25 and len(rows)==864
old=Path('/original_r5')
cases={s:np.load(old/('H_'+s+'.npy'),mmap_mode='r') for s in ['full','LoS']}
for i in map(int,sys.argv[1:]):
    x,y=coords[i]
    src=Path('A_%03d.npz'%i)
    if not src.exists():src=Path('direct_%03d.npz'%i)
    ref=old/next(t['path'] for t in json.load(open(old/'RUN_MANIFEST.json'))['receipts'] if (t['x_m'],t['y_m'])==(x,y))
    with np.load(src) as z,np.load(ref) as r:
        for key in ('tau','objects','interactions','jones','ang','present','node_freq_hz','bin_path_offsets'):
            if key in r or key in z:assert np.array_equal(z[key],r[key]),(i,key)
    subset=[r for r in rows if (float(r['x_m']),float(r['y_m']))==(x,y)]
    idx=np.array([int(r['pose_id']) for r in subset])
    yaw=np.array([float(r['psi_deg']) for r in subset])
    h,l,(tau,event,ob,v)=project(src,yaw)
    errors=[abs(ch[idx,:,:,0]-t).max() for ch,t in zip(cases.values(),[h,l])]
    assert max(errors)<1e-12,errors
    d=np.array([[x-5.3564,y,-1.568]])
    d/=np.linalg.norm(d)
    def field(b,R,w):
        return P.field_world(b,R,np.arccos(w[:,2]),np.arctan2(w[:,1],w[:,0]),np.arange(0,len(f),8))
    t=field(banks[0],ANCHOR_ROTATION,d)
    projp=np.array([[np.mean(abs((t*field(b,rot_z(psi),-d)).sum(-1))**2) for b in banks] for psi in yaw])
    np.savez_compressed('fit_%03d.npz'%i,h=h,l=l,idx=idx,yaw=yaw,tau=tau,event=event,ob=ob,v=v,err=errors,proj=projp,freq=f)
    print(i,len(idx),fit(h,l,yaw),errors,flush=True)

