import numpy as np, csv, sys, json, hashlib, time
from pathlib import Path
from gate import fit,first,cir,audit,eta
from qclean_uwb.drivesim import pattern_apply as P
from qclean_uwb.drivesim.rf_store import load_banks
from qclean_uwb.scenarios.corridor import ANCHOR_ROTATION,rot_z
root=Path('/work')
banks=[P.Bank(dict(np.load('noflip/'+name+'_bank.npz'))) for name in ('LP_plus45','LP_minus45')]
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
        center=np.where(ids==256)[0]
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

assert np.array_equal(f,np.linspace(6.e9,7.e9,513))
assert np.array_equal(f,banks[1].freqs_hz)
