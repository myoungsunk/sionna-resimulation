import numpy as np, csv, sys, json, hashlib, time
from pathlib import Path
from gate import fit,first,cir,audit,eta
from qclean_uwb.drivesim import pattern_apply as P
from qclean_uwb.drivesim.rf_store import load_banks
from qclean_uwb.scenarios.corridor import ANCHOR_ROTATION,rot_z
root=Path('/work')
banks=load_banks(Path('/ref'))
f=banks[0].freqs_hz
spec=json.loads((root/'scene_f6/SCENE.json').read_text())
names={i+1:m['object'] for i,m in enumerate(spec['material_bindings'])}
def groups(z):
    if 'bin_path_offsets' not in z:
        yield np.arange(len(f)),z['tau'],z['ang'],P.interp_jones(z['jones'],z['node_freq_hz'],f,present=z['present']),z['interactions'],z['objects']
        return
    groups_by_geom={}
    for k,(a,b) in enumerate(zip(z['bin_path_offsets'][:-1],z['bin_path_offsets'][1:])):
        key=tuple(z[s][a:b].tobytes() for s in ('tau','ang','interactions','objects'))
        groups_by_geom.setdefault(key,[]).append((k,slice(a,b)))
    for entries in groups_by_geom.values():
        ix=entries[0][1]
        yield np.array([k for k,_ in entries]),z['tau'][ix],z['ang'][ix].T,np.stack([z['jones'][u] for _,u in entries]),z['interactions'][ix],z['objects'][ix]
def project(path,yaws):
    with np.load(path) as fh:z=dict(fh)
    H=np.empty((len(yaws),len(f),2),complex)
    L=np.empty_like(H)
    used=np.zeros(len(f),int)
    for ids,tau,ang,J,events,ob in groups(z):
        used[ids]+=1
        direct=np.flatnonzero((events==0).all(axis=1))
        assert len(direct)==1
        k=direct[0]
        tx=P.field_world(banks[0],ANCHOR_ROTATION,*ang[:2],ids)
        wave=np.exp(-2j*np.pi*f[ids,None]*tau[None,:])
        field=np.einsum('bnij,bnj->bni',J,tx)
        center=np.where(ids==128)[0]
        if len(center):
            meta=tau,events,ob,np.empty((len(yaws),2,len(tau)),complex)
        for a,psi in enumerate(yaws):
            rx=np.stack([P.field_world(bank,rot_z(psi),*ang[2:],ids) for bank in banks])
            v=np.einsum('rbni,bni->brn',rx,field)*wave[:,None,:]
            H[a,ids]=v.sum(-1)
            L[a,ids]=v[:,:,k]
            if len(center):meta[3][a]=v[center[0]]
            if a==0:
                orig=P.channel_from_jones(J,tau,f[ids],rx,tx[None])[:,:,0]
                np.testing.assert_allclose(H[a,ids],orig,atol=1e-16,rtol=1e-11)
    assert (used==1).all() and np.isfinite(H).all() and np.isfinite(L).all()
    return H,L,meta
def proj(dx):
    d=np.array([[dx,0.,-1.568]])
    d/=np.linalg.norm(d)
    def field(b,R,v):
        return P.field_world(b,R,np.arccos(v[:,2]),np.arctan2(v[:,1],v[:,0]),np.arange(0,len(f),8))
    t=field(banks[0],ANCHOR_ROTATION,d)
    y=np.arange(0,360,5)
    return eta(y,np.array([[np.mean(abs((t*field(b,rot_z(q),-d)).sum(-1))**2) for b in banks] for q in y]))
def emit():
    yaw=np.arange(0,360,10)
    full=[];los=[];data=[];projvals=[];rows=[]
    for i in range(21):
        dx=round((i-10)*.3,3)
        path=root/('A_%03d.npz'%i)
        if not path.exists():path=root/('exact_%03d.npz'%i)
        h,l,(tau,ev,ob,v)=project(path,yaw)
        full.append(h);los.append(l)
        data.append(fit(h,l,yaw));projvals.append(proj(dx))
        for j,psi in enumerate(yaw):
            for p in range(2):
                for u,delay in enumerate(tau):
                    seq=['%s:%s'%({1:'reflection',2:'diffuse',4:'refraction',8:'diffraction'}[e],names[int(o)]) for e,o in zip(ev[u],ob[u]) if e]
                    amp=v[j,p,u]
                    rows.append((i*36+j,p,u,delay*1e9,amp.real,amp.imag,int((ev[u]==1).sum()),'>'.join(seq) or 'LoS'))
        print(i,dx,data[-1],projvals[-1],flush=True)
    audit('grid_replay',np.array(data))
    print('projection MAE',np.mean(abs(np.array(projvals)-np.array(data)[:,0])))
    h,l=np.concatenate(full),np.concatenate(los)
    idx,fp=first(h)
    fl=cir(l)[np.arange(len(h)),idx]
    np.savez_compressed('A_P1.npz',H_full=h,H_los=l,CIR=cir(h),fp_index=idx,fp_amp=fp,frequencies_hz=f,delay_s=np.arange(4*len(f))/(4*len(f)*np.diff(f)[0]),dx_m=np.repeat(np.arange(-10,11)*.3,36),dy_m=np.zeros(len(h)),psi_deg=np.tile(yaw,21),element=['+','-'],eta_projected=projvals)
    with open('A.csv','w',newline='') as file:
        w=csv.writer(file)
        w.writerow('config set dx_m dy_m psi_deg element P_los P_mp_total P_mp_fp fp_power fp_phase_rad'.split())
        for i in range(len(h)):
            for p in range(2):
                w.writerow(['A','P1',round((i//36-10)*.3,3),0,yaw[i%36],['+','-'][p],np.mean(abs(l[i,:,p])**2),np.mean(abs(h[i,:,p]-l[i,:,p])**2),abs(fp[i,p]-fl[i,p])**2,abs(fp[i,p])**2,np.angle(fp[i,p])])
    table=dict(zip('pose_id port_id path_id delay_ns amp_re amp_im n_bounce interaction'.split(),map(np.asarray,zip(*rows))))
    order=np.lexsort((table["port_id"],table["path_id"],table["pose_id"]))
    table={k:a[order] for k,a in table.items()}
    for k in ['pose_id','path_id','delay_ns','n_bounce','interaction']:
        assert np.array_equal(table[k][::2],table[k][1::2])
        table[k]=table[k][::2]
    del table['port_id']
    for k in ('amp_re','amp_im'):
        table[k]=table[k].reshape(-1,2)
    np.savez_compressed('A_P1_paths.npz',**table)
if __name__=='__main__':emit()
