"""Post hoc Ma-only paired sensitivity. Use Linux as in ma_replay.py, same arguments.
Transfer the 0-degree residual in log(power ratio) rather than in normalized power.
Never estimates SNR or physical packet availability. No re-fit."""
import ma_replay as a
import numpy as np, pandas as pd, sys, multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor
def fill():
    for r in a.R:
        z=np.load(a.V/'stage2'/'post'/'out'/('loop' if r=='Loop' else 'bz')/'obs.npz')
        I={f:i for i,f in enumerate(z['trace_file'])}
        d,cols=a.D[r];arm0=cols[0,'N2'];mask=np.isfinite(arm0)
        v=z['s'][[I[f] for f in a.E[a.E.route==r].trace_file[mask]],:,3]
        m=d['X'][mask,1]; assert np.max(abs(v))<1 and np.max(abs(m))<1
        eps=np.arctanh(m)-np.arctanh(v[:,0])
        sim=np.tanh(np.arctanh(v)+eps[:,None])
        assert np.max(abs(sim[:,0]-m))<1e-12 and np.max(abs(sim))<1
        for j,g in enumerate(z['tags']):cols[g,'N2'][mask]=sim[:,j]
def job(t):
    r,g=t
    ret=a.run((r,g,'N2','ratio'))
    return r,g,ret['median_L'],ret['median_p95']
if __name__=='__main__':
    a.prep();fill()
    with ProcessPoolExecutor(int(sys.argv[3]),mp_context=mp.get_context('fork')) as ex:
        raw=list(ex.map(job,[(r,g) for r in a.R for g,n in a.D[r][1] if n=='N2']))
    t=pd.DataFrame(raw,columns=['route','tag','ratio_L','ratio_p95']).set_index(['route','tag'])
    s=a.S.query('model=="Ma" and noise=="N2"').groupby(['route','tag'])[['L','pos_p95']].median()
    t=t.join(s)
    for l in ['ratio_L','L']: t['D_'+l]=t[l].groupby(level=0).transform(lambda x: x.loc[x.index[0][0],0.0]-x)
    assert (t.xs(0,level=1).ratio_L-t.xs(0,level=1).L).abs().max()<1e-7
    t['sign_flip']=(t.D_L*t.D_ratio_L)<0
    print(t.round(4).to_string()); t.to_csv('ratio_stress.csv')
