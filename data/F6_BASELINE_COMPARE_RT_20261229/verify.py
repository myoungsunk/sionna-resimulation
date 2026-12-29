"""Offline check of P1 channels, path records, summaries and manuscript controls."""
import csv
import json
from pathlib import Path
import numpy as np
from gate import fit, cir, first, harmonic

def read(name):
    return np.loadtxt(name+'.csv',delimiter=',',skiprows=1)
with np.load('A_P1.npz') as f:
    z=dict(f)
with np.load('A_P1_paths.npz') as f:
    t=dict(f)
h,l=z['H_full'],z['H_los']
assert h.shape==l.shape==(756,257,2)
assert np.isfinite(h).all() and np.isfinite(l).all()
np.testing.assert_array_equal(z['psi_deg'],np.tile(np.arange(0,360,10),21))
np.testing.assert_allclose(z['dx_m'],np.repeat(np.arange(-10,11)*.3,36))
assert not z['dy_m'].any()
np.testing.assert_array_equal(z['frequencies_hz'],6.5e9+np.arange(-128,129)*1950000)
np.testing.assert_allclose(cir(h),z['CIR'],atol=1e-16)
idx,fp=first(h)
np.testing.assert_array_equal(idx,z['fp_index'])
np.testing.assert_allclose(fp,z['fp_amp'],atol=1e-16)
v=t['amp_re']+1j*t['amp_im']
assert v.shape==(len(t['pose_id']),2)
assert np.isfinite(t['delay_ns']).all()
for mask,target in [(t['interaction']=='LoS',l),(np.ones(len(v),bool),h)]:
    s=np.zeros((756,2),complex)
    np.add.at(s,t['pose_id'][mask],v[mask])
    np.testing.assert_allclose(s,target[:,128],atol=1e-15,rtol=1e-11)
assert np.all(np.bincount(t['pose_id'][t['interaction']=='LoS'])==1)
assert all(a.count('reflection:')==n for a,n in zip(t['interaction'],t['n_bounce']))
with open('A.csv') as f:
    rows=list(csv.DictReader(f))
assert len(rows)==1512
fl=cir(l)[np.arange(len(h)),idx]
for k,p in [('P_los',(abs(l)**2).mean(1)),('P_mp_total',(abs(h-l)**2).mean(1)),('P_mp_fp',abs(fp-fl)**2),('fp_power',abs(fp)**2),('fp_phase_rad',np.angle(fp))]:
    np.testing.assert_allclose([float(r[k]) for r in rows],p.ravel(),rtol=1e-10,atol=1e-16)
grid=read('grid_replay')
ref=read('reference_original')
ctrl=read('grid_original_yaw')
np.testing.assert_allclose(grid[:,:5],read('fig'),atol=1e-14,rtol=0)
np.testing.assert_allclose(ref[:,5:8],grid[:,2:5],atol=2e-14,rtol=0)
for i in range(21):
    j=slice(i*36,(i+1)*36)
    np.testing.assert_allclose(fit(h[j],l[j],z['psi_deg'][j]),grid[i,5:8],atol=2e-14,rtol=0)
for a in (grid,ctrl,ref):
    np.testing.assert_allclose(abs(a[:,6:8]-a[:,5:6]),a[:,8:])
    print(a[:,8:].mean(0),abs(a[:,5]-a[:,1]).max())
print('max total difference',grid[np.argmax(abs(grid[:,7]-grid[:,4]))])
print('nadir dB',10*np.log10((abs(l[360])**2).mean(0)))
print('all checks passed',len(v))

