"""One-factor replay, comparing C6 matched fixed-b0 kappa_r=6.98 and 7.16."""
import sys, os, platform, time, json, hashlib, traceback
from pathlib import Path
import numpy as np
import pandas as pd
OUT=Path(__file__).resolve().parent
PRE=OUT.parent/'C6_fixed_b0_08813_box_20261216'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
PIN='54c42f97990a6d8246320b6e8ec3108e3dae64635d2ec934b8680caf94faaa00'
assert sha(PRE/'verification.json')==PIN
for name,ch in read(PRE/'verification.json')['hashes'].items():
    assert sha(PRE/name)==ch,name
sys.path.insert(0,str(PRE))
import replay as ref
from calibrate import A,ROOT,git,now,store,same
RUN=OUT/'runs'
CON=read(PRE/'contract.json')
CAL=read(PRE/'calibration.json')['fixed']
inputs=ref.check_inputs()
assert abs(CAL['b2'][1]-.3258013397600511)<1e-14 and CAL['b2'][0]==.8813
assert git('rev-parse','HEAD')==CON['source']['commit'] and git('branch','--show-current')==CON['source']['branch']
assert not git('status','--porcelain','--','research/cir_ekf_b_c2_20261215/stage/code')
for fn,hh in CON['governance'].items():
    assert sha(Path.home()/'.codex/research-governance'/fn)==hh
def prefix(kr,route,arm):return f"kr{int(round(100*kr))}_{route}_{arm}"
def run_one(kr,route,arm):
    lab=prefix(kr,route,arm)
    prev=PRE/'runs'/f"{'baseline' if arm=='H0' else 'matched'}_{route}_{arm}"
    base=read(prev.with_suffix('.json'))
    assert base['kr']==6.98
    replay=ref.build_replay()
    if arm!='H0':assert hashlib.sha256(replay.encode()).hexdigest()==base['runtime']
    target="if case=='matched':rrr=6.98*np.array(pars['vr2_26'])"
    assert replay.count(target)==1
    replay=replay.replace(target,target.replace('6.98',str(kr)))
    assert replay.count('kappa_s=8.76,kappa_r=1.0,zupt=False')==1
    env=dict(__file__=str(A/'replay.py'),__name__='__main__',choice={k:CAL[k] for k in ('b2','vr2_26')})
    old=sys.argv
    start=now();tic=time.perf_counter()
    try:
        sys.argv=[str(OUT/'replay_kr.py'),'horizontal',arm,route,'matched']
        exec(compile(replay,'<matched C6 replay>','exec'),env)
    finally:sys.argv=old
    v=env
    res,ts,hd,xy,vals=[v[k] for k in ('res','ts','hd','xy','vals')]
    assert v['SEEDS']==base['seeds']==list(range(10,30)) and v['stride']==1 and v['GATE']==10.83
    assert (v['t0'],v['t1'])==(base['start'],base['end'])
    assert hd.shape==xy.shape==(base['samples'],20)
    assert v['nupd']==base['updates']
    np.testing.assert_array_equal(v['M'].c,CAL['b2'])
    np.testing.assert_array_equal(v['grid'],base['grid'])
    np.testing.assert_array_equal(v['rss']*8.76,base['rss_inflated'])
    np.testing.assert_array_equal(v['rrr'],kr*np.array(CAL['vr2_26']))
    if arm!='H0':
        same(v['rrr']/np.array(base['rrr_inflated']),kr/6.98,rtol=0,atol=5e-16)
    chk=v['check'](np.vstack(v['mon'])) if v['mon'] else None
    assert (chk is None)==(arm=='H0')
    info=dict(tag=lab,started=start,t0=v['t0'],t1=v['t1'],samples=len(ts),seeds=v['SEEDS'],kr=kr,ks=8.76,bias=v['M'].c.tolist(),
       rrr=v['rrr'].tolist(),rss=(8.76*v['rss']).tolist(),grid=v['grid'].tolist(),updates=v['nupd'],rejected=v['rej'],
       median=np.median(vals,axis=0).tolist(),NEES3=res.nees3.median(),fd_actual=chk,fd_grid=v['static'],interp={},gates=v['mk'].hexdigest(),
       R=v['rseq'].hexdigest(),states_P=v['pstate'].hexdigest(),runtime=hashlib.sha256(replay.encode()).hexdigest(),sha256_source=sha(Path(__file__)))
    for k,seq in v['record'].items():
        assert len(seq)*20==v['nupd'][k]
        if not seq:continue
        _,d,used,other,_=np.vstack(seq).T
        assert np.max(abs(used-other))<1.e-14 and np.all(used>0)
        info['interp'][k]=float(np.max(abs(used-other)))
    same(vals,np.c_[np.sqrt(np.mean(hd**2,axis=0)),np.sqrt(np.mean((xy*100)**2,axis=0))],atol=1e-10,rtol=0)
    with np.load(prev.with_suffix('.npz')) as f:
        np.testing.assert_array_equal(ts,f['t'])
        if kr==6.98 or arm=='H0':
            for key in ('gates','states_P','R','rejected'):assert info[key]==base[key],key
            np.testing.assert_array_equal(hd,f['h'])
            np.testing.assert_array_equal(xy*100,f['p'])
            info['exact_old_state_covariance_R_gates_error_samples']=True
        else:
            assert info['R']!=base['R']
            assert info['states_P']!=base['states_P']
    res.to_csv(RUN/(lab+'.csv'),index=False)
    np.savez_compressed(RUN/(lab+'.npz'),t=ts,h=hd,p=xy*100)
    info.update(seconds=time.perf_counter()-tic,finished=now(),hashes={ext:sha(RUN/(lab+ext)) for ext in ['.npz','.csv']})
    store(RUN/(lab+'.json'),info)
    print(lab,len(ts),np.round(info['median'],6),round(info['NEES3'],3),info['rejected'],flush=True)
    return sha(RUN/(lab+'.json'))
def run(kr):
    assert kr in [6.98,7.16]
    RUN.mkdir(exist_ok=True)
    src=sha(Path(__file__))
    if kr==6.98:
        store(OUT/'contract.json',dict(question='C6-box-fixed-b0-08813-kr716',time=now(),role='IMPLEMENTER, self-check',governance=CON['governance'],source=CON['source'],
         frozen_manifest=PIN,prior_inputs=inputs,script=src,prior_run=str(PRE),seeds=list(range(10,30)),model=CON['model'],calibration=CAL,
         intervention='Matched case only, replace multiplier on V_r from 6.98 to 7.16, rounded per request. Hold V_r curve, kappa_s=8.76, V_s and all other settings fixed. Same R30 Loop and C2 box windows. H0 negative control. No GT for tuning. Medians over 20 paired initializations, single recording per route.',
         python=sys.version,platform=platform.platform(),numpy=np.__version__,pandas=pd.__version__,threads={k:os.environ.get(k) for k in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']}))
    else:
        assert read(OUT/'contract.json')['script']==src
        prev=read(OUT/'698_done.json')
        assert len(prev['files'])==6 and prev['script']==src
        for file,hh in prev['files'].items():assert sha(RUN/file)==hh
    results={}
    for route in ['Loop','Zigzag']:
        for arm in ['H0','H1','H2']:
            results[prefix(kr,route,arm)+'.json']=run_one(kr,route,arm)
    store(OUT/(str(int(round(100*kr)))+'_done.json'),dict(script=src,argv=sys.argv,finished=now(),files=results))
if __name__=='__main__':
    try:run(float(sys.argv[1]))
    except Exception:
        store(OUT/('failed_'+str(time.time_ns())+'.json'),dict(time=now(),argv=sys.argv,trace=traceback.format_exc()))
        raise
