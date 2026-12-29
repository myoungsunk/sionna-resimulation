"""Offline dataset, manuscript and placement consistency checks. Requires NumPy."""
import csv
import sys
from pathlib import Path
import os
os.chdir(Path(__file__).parent)
import numpy as np
from gate import cir, first, harmonic

def data(name):
    with np.load(name,allow_pickle=False) as z:return dict(z)
src=list(csv.DictReader(open('reference_poses.csv')))
ids=np.array([int(r['pose_id']) for r in src])
x,y,psi=[np.array([float(r[k]) for r in src]) for k in ('x_m','y_m','psi_deg')]
n=len(ids)
assert n==864 and len(set(ids))==n and len(set(r['attempt'] for r in src))==25
labels=[r['attempt'] for r in src]
for c in sys.argv[1:] or ['A','B','C','B_co']:
    z=data(c+'_P1.npz')
    t=data(c+'_P1_paths.npz')
    h,l=z['H_full'],z['H_los']
    assert h.shape==l.shape==(n,257,2)
    assert np.isfinite(h).all() and np.isfinite(l).all()
    np.testing.assert_array_equal(z['frequencies_hz'],6.5e9+np.arange(-128,129)*1950000)
    for key,value in [('pose_id',ids),('psi_deg',psi),('dx_m',x-5.3564),('dy_m',y)]:
        np.testing.assert_array_equal(z[key],value)
    for key,v,unit in [('element_x_m',x,np.cos(np.deg2rad(psi))),('element_y_m',y,np.sin(np.deg2rad(psi)))]:
        offset=np.zeros((n,2)) if c=='A' else unit[:,None]*np.array([.01155,-.01155])
        np.testing.assert_allclose(z[key],v[:,None]+offset,atol=2e-15,rtol=0)
    np.testing.assert_allclose(cir(h),z['CIR'],atol=1e-16,rtol=1e-12)
    ind,a=first(h)
    np.testing.assert_array_equal(z['fp_index'],ind)
    np.testing.assert_allclose(z['fp_amp'],a,atol=1e-16,rtol=1e-12)
    v=t['amp_re']+1j*t['amp_im']
    np.testing.assert_array_equal(t['pose_id'],ids[t['pose_index']])
    assert all(s.count('reflection:')==b for s,b in zip(t['interaction'],t['n_bounce']))
    assert np.isfinite(t['delay_ns']).all() and np.isfinite(v).all()
    ix=t['pose_index'] if c=='A' else t['pose_index']*2+t['element_id']
    for mask,target in [(t['interaction']=='LoS',l),(np.ones(len(v),bool),h)]:
        s=np.zeros((n,2),complex)
        np.add.at(s if c=='A' else s.ravel(),ix[mask],v[mask])
        np.testing.assert_allclose(s,target[:,128],atol=1e-15,rtol=1e-11)
    direct=t['interaction']=='LoS'
    assert (np.bincount(ix[direct],minlength=n if c=='A' else n*2)==1).all()
    length=np.sqrt((z['element_x_m']-5.3564)**2+z['element_y_m']**2+1.568**2)
    distance_error=abs(length.ravel()[::2 if c=='A' else 1]-t['delay_ns'][direct]*.299792458)
    assert distance_error.max()<1e-5
    r=list(csv.DictReader(open(c+'.csv')))
    assert len(r)==2*n and [int(a['pose_id']) for a in r]==list(ids.repeat(2))
    assert [a['element'] for a in r]==list(z['element'])*n
    b=cir(l)[np.arange(n),ind]
    for k,p in [('P_los',(abs(l)**2).mean(1)),('P_mp_total',(abs(h-l)**2).mean(1)),('P_mp_fp',abs(a-b)**2),('fp_power',abs(a)**2),('fp_phase_rad',np.angle(a)),('element_x_m',z['element_x_m']),('element_y_m',z['element_y_m'])]:
        np.testing.assert_allclose([float(u[k]) for u in r],p.ravel(),rtol=1e-11,atol=1e-16)
    if c in ('C','B_co'):
        ref=data('B_P1_paths.npz')
        for key in ['pose_id','element_id','path_id','delay_ns','interaction','n_bounce']:
            np.testing.assert_array_equal(t[key],ref[key])
    if c=='A':
        station=[[] for _ in range(21)]
        for name in dict.fromkeys(labels):
            take=np.array(labels)==name
            j,=set(np.rint(z['nominal_dx_m'][take]/.3).astype(int)+10)
            station[j].append([harmonic(psi[take],p[take]) for p in [(abs(l)**2).mean(1),abs(a)**2,(abs(h)**2).mean(1)]])
        values=np.array([abs(np.mean(u,axis=0)) for u in station])
        ref=np.loadtxt('fig.csv',delimiter=',',skiprows=1)
        np.testing.assert_allclose(values,ref[:,2:],atol=1e-12,rtol=0)
        print('Fig.3 max error',abs(values-ref[:,2:]).max(), 'MAEs',abs(values[:,1:]-values[:,:1]).mean(0))
    print(c,'PASS',n,'poses',len(v),'path rows; max direct distance error (m)',distance_error.max())
