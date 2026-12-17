"""Invoke the frozen Table I replay up to evaluation, keeping new outputs isolated."""
from calibrate import A,B,ROOT,D,h,data,now,store,same
import sys,time,pathlib,hashlib
import pandas as pd
import numpy as np
RUN=D/'runs'
MODES=('baseline','matched','control')
def check_inputs():
    contract=data(D/'contract.json')
    for name,digest in contract['files'].items():
        assert h(ROOT/name)==digest,name
    assert h(D/'calibrate.py')==contract['script']
    return {n:h(D/n) for n in ('replay.py','contract.json','calibration.json')}
def build_replay():
    source=(A/'replay.py').read_text(encoding='utf8')
    source=source[:source.index('diff=abs(vals')]
    ref=next(line for line in source.splitlines() if line.startswith('ref=pd.read_csv('))
    for a,b in [(ref,'ref=pd.DataFrame(dict(seed=SEEDS))'),("arm in ('H1','H2')","arm in ('H0','H1','H2')"),('mon=[]','pars.update(choice)\nmon=[]')]:
        assert source.count(a)==1
        source=source.replace(a,b)
    assert 'to_csv' not in source and '.write_' not in source
    return source
def replay(which,route,arm,src,ids):
    tic=time.perf_counter()
    label=f'{which}_{route}_{arm}'
    base=(B/'runs'/f'x_H0_{route}_s1') if arm=='H0' else (A/'runs'/f'matched_horizontal_{arm}_{route}_s1')
    prior=data(base.with_suffix('.json'))
    cal=data(D/'calibration.json')
    choice={}
    if which!='baseline':choice['b2']=cal['fixed']['b2']
    if which=='matched':choice['vr2_26']=cal['fixed']['vr2_26']
    g=dict(__file__=str(A/'replay.py'),__name__='__main__',choice=choice)
    argv=sys.argv
    try:
        sys.argv=[str(D/'replay.py'),'horizontal',arm,route,'matched']
        exec(compile(src,'<frozen C6 EKF>','exec'),g)
    finally:
        sys.argv=argv
    res,ts,hd,xy,vals=[g[k] for k in ('res','ts','hd','xy','vals')]
    assert hd.shape==xy.shape==({'Loop':4727,'Zigzag':1215}[route],20)
    assert g['SEEDS']==list(range(10,30)) and g['stride']==1
    same(vals[:,0],np.sqrt(np.mean(hd**2,axis=0)),rtol=0,atol=1e-11)
    same(vals[:,1],np.sqrt(np.mean((xy*100)**2,axis=0)),rtol=0,atol=1e-11)
    same(g['M'].c,cal['TableI' if which=='baseline' else 'fixed']['b2'],rtol=0,atol=1.e-14)
    same(g['rrr'],np.array(cal['fixed' if which=='matched' else 'TableI']['vr2_26'])*6.98,rtol=0,atol=1.e-14)
    out=dict(label=label,started=g['tStart'],inputs=ids,source=h(A/'replay.py'),runtime=hashlib.sha256(src.encode()).hexdigest(),
        samples=len(ts),start=g['t0'],end=g['t1'],seeds=g['SEEDS'],grid=g['grid'].tolist(),kr=6.98,ks=8.76,
        bias=g['M'].c.tolist(),rrr_inflated=g['rrr'].tolist(),rss_inflated=(8.76*g['rss']).tolist(),
        gates=g['mk'].hexdigest(),states_P=g['pstate'].hexdigest(),R=g['rseq'].hexdigest(),
        updates=g['nupd'],rejected=g['rej'],median=np.median(vals,axis=0).tolist(),median_nees3=float(res.nees3.median()),
        fd_grid=g['static'],fd_actual=g['check'](np.vstack(g['mon'])) if g['mon'] else None,interp={})
    assert (out['fd_actual'] is None)==(arm=='H0')
    for k,seq in g['record'].items():
        assert len(seq)*20==g['nupd'][k]
        if not seq:continue
        xo,dh,used,control,refx=np.vstack(seq).T
        assert np.all(dh>=xo-1.e-14) and np.max(abs(used-control))<1e-14
        out['interp'][k]=dict(n=len(xo),max_err=float(np.max(abs(used-control))))
    for key in ['samples','start','end','updates','grid','rss_inflated']:
        assert out[key]==prior[key],(key,out[key],prior[key])
    with np.load(base.with_suffix('.npz')) as f:
        np.testing.assert_array_equal(ts,f['t'])
        if which=='baseline':
            np.testing.assert_array_equal(hd,f['h'])
            np.testing.assert_array_equal(xy*100,f['p'])
            for key in ['states_P','gates','R','rejected']:assert out[key]==prior[key],key
            tab=pd.read_csv(A/'paired_seeds.csv',float_precision='round_trip')
            ref=tab[(tab.route==route)&(tab.arm==arm)&tab['index'].isin(['horizontal','shared'])].sort_values('seed')
            np.testing.assert_array_equal(res.seed,ref.seed)
            actual=np.c_[vals,res.nees3.to_numpy()]
            against=ref[['heading_deg','position_cm','NEES3']].to_numpy()
            same(actual,against,rtol=0,atol=1e-10)
            out.update(baseline_exact=True,prior_seed_maxerr=abs(actual-against).max(0).tolist())
    res.to_csv(RUN/(label+'.csv'),index=False)
    np.savez_compressed(RUN/(label+'.npz'),t=ts,h=hd,p=xy*100)
    out.update(duration=time.perf_counter()-tic,finished=now(),result_hashes={ext:h(RUN/(label+ext)) for ext in ('.npz','.csv')})
    store(RUN/(label+'.json'),out)
    print(label,len(ts),np.round(out['median'],6),'NEES',round(out['median_nees3'],3),'time',round(out['duration'],2),flush=True)
    return h(RUN/(label+'.json'))
def run(which):
    assert which in MODES
    ids=check_inputs()
    if which!='baseline':assert data(D/'baseline_ok.json')['inputs']==ids
    RUN.mkdir(exist_ok=True)
    src=build_replay()
    files={}
    for route in ['Loop','Zigzag']:
        for arm in (['H0','H1','H2'] if which=='baseline' else ['H1','H2']):
            files[f'{which}_{route}_{arm}.json']=replay(which,route,arm,src,ids)
    store(D/(which+'_ok.json'),dict(inputs=ids,files=files,done=now(),argv=sys.argv))
if __name__=='__main__':run(sys.argv[1])
