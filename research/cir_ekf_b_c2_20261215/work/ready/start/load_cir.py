"""NumPy only. Run python load_cir.py after extracting the ZIP.

from load_cir import load_pair, compare_s
x = load_pair('R2_aB_m45.npz')
port1, port2 = x['cir'][:, 0], x['cir'][:, 1]
# Supply your own real vector of cleaned s in the original order.
# before, after = compare_s(x, s_clean)
#
# y = load_pair('C2.npz')
# keep = y['valid_pair']                # no shifting of rows
# A, B = y['cir'][keep,0], y['cir'][keep,1]
# y['fp_index'][keep,:2]                # per-probe, fractional
"""
from pathlib import Path
import numpy as np

def load_pair(path):
    """Return all rows. cir[N,2,T] is always complex. Absent measured probes become NaN."""
    with np.load(path,allow_pickle=False) as f:
        x={key:f[key] for key in f.files if key!='iq'}
        if 'iq' in f.files:
            a=f['iq']
            assert a.dtype==np.int16 and a.shape[1:]==(3,992,2)
            c=np.empty(a.shape[:-1],dtype=np.complex64)
            c.real=a[...,0]
            c.imag=a[...,1]
            c[~x['has_cir']]=complex(float('nan'),float('nan'))
            x['cir']=c[:,:2,:]
            x['repeat_cir']=c[:,2,:]
        else:
            x['valid_pair']=np.isfinite(x['cir']).all(axis=(1,2))
    return x

def compare_s(x,s_clean):
    """Return matched absolute errors for simulation. No silent dropping or broadcasting."""
    if 's_los' not in x:
        raise ValueError('No same-frame LoS truth in measured captures.')
    a=np.asarray(s_clean)
    if a.shape!=x['s'].shape or not np.isrealobj(a) or not np.isfinite(a).all():
        raise ValueError('Expected a finite real s vector with one entry per input frame.')
    return np.abs(x['s']-x['s_los']),np.abs(a-x['s_los'])

def check(x):
    n,ports,t=x['cir'].shape
    assert ports==2 and len(x['frame_id'])==n and len(np.unique(x['frame_id']))==n
    assert np.allclose(np.diff(x['tap_time_s']),x['Ts_s'],atol=1e-20,rtol=1e-12)
    if 'cir_los' in x:
        assert np.array_equal(x['port_time_s'][:,0],x['port_time_s'][:,1])
        assert x['cir_los'].shape==x['cir'].shape
        for suffix in ('','_los'):
            c=x['cir'+suffix]
            m=np.abs(c)
            strongest=m.max(axis=2).argmax(axis=1)
            branch=m[np.arange(n),strongest]
            fp=np.argmax(branch>=.30*np.max(branch,axis=1)[:,None],axis=1)
            assert np.array_equal(fp,x['fp_index'+suffix])
            p=m[np.arange(n),:,fp]**2
            s=(p[:,0]-p[:,1])/p.sum(axis=1)
            np.testing.assert_allclose(s,x['s'+suffix],rtol=0,atol=1e-12)
        before,after=compare_s(x,x['s'])
        np.testing.assert_array_equal(before,x['abs_error_before'])
        np.testing.assert_array_equal(before,after)
    else:
        keep=x['valid_pair']
        assert np.array_equal(keep,x['has_cir'][:,:2].all(axis=1))
        assert np.array_equal(np.isfinite(x['s']),keep)
        assert np.array_equal(np.isfinite(x['cir']).all(axis=2),x['has_cir'][:,:2])
        delta=x['dt_B_minus_A_ms'][keep]
        assert np.all(np.abs(np.abs(delta)-x['probe_gap_ms'])<0.01)
        assert np.array_equal(delta>0,x['sequence'][keep]=='ABA')
        assert np.all(x['ctrl'][keep,:2]==[1,0])
        p=x['fp_dbm'][keep]
        m=np.power(10.,p/10.)
        a,b=m[:,0],m[:,1]
        repeat=x['repeat_port'][keep]
        a=np.where((repeat==0)&np.isfinite(m[:,2]),.5*(a+m[:,2]),a)
        b=np.where((repeat==1)&np.isfinite(m[:,2]),.5*(b+m[:,2]),b)
        np.testing.assert_allclose((a-b)/(a+b),x['s_fp'][keep],atol=1e-12,rtol=0)
    return int(x['valid_pair'].sum())

if __name__=='__main__':
    for path in sorted(Path(__file__).resolve().parent.glob('*.npz')):
        x=load_pair(path)
        valid=check(x)
        print(f'{path.stem}   {x["cir"].shape}   valid={valid}   Ts={x["Ts_s"]*1e9:.9f} ns   gap={x["probe_gap_ms"]} ms')
        del x
