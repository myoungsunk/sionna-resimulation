"""Offline grid, channel, path, leading-edge and CSV checks. Requires NumPy."""
import csv,sys,os,json
from pathlib import Path
import numpy as np
from gate import cir,first
os.chdir(Path(__file__).resolve().parent)
name=sys.argv[1]
os.chdir(name)
def data(fn):
    with np.load(fn,allow_pickle=False) as archive:return dict(archive)
src=list(csv.DictReader(open('poses.csv')))
ids=np.array([int(r['pose_id']) for r in src])
n=len(ids)
theta=np.tile(np.arange(0,360,10),n//36)
ax,ay=(5.,2.2) if name=='Office' else (5.3564,0.)
xx,yy,psi=[np.array([float(r[k]) for r in src]) for k in ('x_m','y_m','psi_deg')]
if name=='P2a':dx=np.arange(-15,16)/50
elif name=='P2b':dx=np.arange(60,91)/50
else:dx=np.tile(np.round(np.arange(-10,11)*.3,3),2 if name=='P3' else 1)
dy=np.repeat([-.30,.30],21) if name=='P3' else np.zeros(len(dx))
assert len(dx)*36==n
np.testing.assert_array_equal(ids,np.arange(n))
np.testing.assert_array_equal(psi,theta)
np.testing.assert_allclose(xx,ax+dx.repeat(36),atol=1e-14,rtol=0)
np.testing.assert_allclose(yy,ay+dy.repeat(36),atol=1e-14,rtol=0)
wide=name=='P1_1GHz'
f=np.linspace(6e9,7e9,513) if wide else 6.5e9+np.arange(-128,129)*1950000.
for c in sys.argv[2:] or ['A','B','C']:
    z=data(c+'_'+name+'.npz')
    t=data(c+'_'+name+'_paths.npz')
    np.testing.assert_array_equal(z['delay_s'],np.arange(4*len(f))/(4*len(f)*(f[1]-f[0])))
    if 'nominal_dx_m' in z:np.testing.assert_array_equal(z['nominal_dx_m'],dx.repeat(36))
    x,y=xx,yy


    h,l=z['H_full'],z['H_los']
    assert h.shape==l.shape==(n,len(f),2)
    assert np.isfinite(h).all() and np.isfinite(l).all()
    np.testing.assert_array_equal(z['frequencies_hz'],f)
    for key,value in [('pose_id',ids),('psi_deg',psi),('dx_m',dx.repeat(36)),('dy_m',dy.repeat(36))]:
        np.testing.assert_allclose(z[key],value,atol=1e-14,rtol=0)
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
        np.testing.assert_allclose(s,target[:,len(f)//2],atol=1e-15,rtol=1e-11)
    direct=t['interaction']=='LoS'
    assert (np.bincount(ix[direct],minlength=n if c=='A' else n*2)==1).all()
    length=np.sqrt((z['element_x_m']-ax)**2+(z['element_y_m']-ay)**2+1.568**2)
    distance_error=abs(length.ravel()[::2 if c=='A' else 1]-t['delay_ns'][direct]*.299792458)
    assert distance_error.max()<1e-5
    r=list(csv.DictReader(open(c+'.csv')))
    assert len(r)==2*n and [int(a['pose_id']) for a in r]==list(ids.repeat(2))
    assert [a['element'] for a in r]==list(z['element'])*n
    b=cir(l)[np.arange(n),ind]
    for k,p in [('P_los',(abs(l)**2).mean(1)),('P_mp_total',(abs(h-l)**2).mean(1)),('P_mp_fp',abs(a-b)**2),('fp_power',abs(a)**2),('fp_phase_rad',np.angle(a)),('element_x_m',z['element_x_m']),('element_y_m',z['element_y_m'])]:
        np.testing.assert_allclose([float(u[k]) for u in r],p.ravel(),rtol=1e-11,atol=1e-16)
    if c in ('C','B_co'):
        ref=data('B_'+name+'_paths.npz')
        for key in ['pose_id','element_id','path_id','delay_ns','interaction','n_bounce']:
            np.testing.assert_array_equal(t[key],ref[key])
    print(name,c,'PASS',n,'poses',len(v),'path rows; maximum LoS length error (m)',distance_error.max(),flush=True)
