from pathlib import Path
import sys,os,json,datetime,hashlib,traceback,platform
import numpy as np,pandas as pd
D=Path(__file__).resolve().parent
P=D.parent/'C6_fixed_b0_08813_kr716_box_20261216'
sys.path.insert(0,str(P))
import replay_kr as k
now=lambda:datetime.datetime.now().astimezone().isoformat()
meta=dict(id='AWPL-kr716-rate-offset-20261216',role='IMPLEMENTER self-check',time=now(),argv=sys.argv,version=[platform.python_version(),np.__version__,pd.__version__],source=k.CON['source'],policy=k.CON['governance'],sha=k.sha(Path(__file__)),input=k.sha(P/'verification.json'),scope='Re-evaluate H2 on fixed box logs, same 20 seeds, every qth txn pair for all offsets, same evaluation times. q=7 requested. 2,4,10 additional duty cycles for sensitivity, no change to physical motion. Unthinned H0 reference per route. Mean speed is accumulated absolute wheel odometry divided by box duration, including stops. Effective speed is only a spatial-sampling analogy at original radio rate.')
def save(name,obj): (D/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
start,end=map(int,sys.argv[1:]); assert 0<=start<end<=48 and end-start<=10
def main():
 save(f'rates_contract_{start:02}.json',meta)
 assert k.sha(P/'replay_kr.py')==k.read(P/'runs/kr716_Loop_H2.json')['sha256_source']
 base=k.ref.build_replay()
 assert base.count("if case=='matched':rrr=6.98*np.array(pars['vr2_26'])")==1
 base=base.replace("if case=='matched':rrr=6.98*np.array(pars['vr2_26'])","if case=='matched':rrr=7.16*np.array(pars['vr2_26'])")
 assert base.count("stride=7 if len(sys.argv)>5 else 1")==1
 src=base.replace("stride=7 if len(sys.argv)>5 else 1","stride=sample_step")
 n=0;out=[];seeds=[]
 for step in (1,7,2,4,10):
  for route in ['Loop','Zigzag']:
   def get(h):
    f=P/'runs'/('kr716_'+route+'_'+h)
    assert k.sha(f.with_suffix('.npz'))==k.read(f.with_suffix('.json'))['hashes']['.npz']
    with np.load(f.with_suffix('.npz')) as x:return {nm:x[nm] for nm in x.files}
   h0=get('H0');h2=get('H2')
   h0v=np.array([np.sqrt(np.mean(h0[j]**2,axis=0)) for j in ('h','p')]).T
   h0m=np.median(h0v,axis=0)
   for off in range(step):
    n+=1
    if not start<n<=end:continue
    if start>0: assert (D/"verified_base.json").exists()
    v=dict(__file__=str(k.A/'replay.py'),__name__='__main__',choice={key:k.CAL[key] for key in ('b2','vr2_26')},sample_step=step)
    sys.argv=[str(D/'thin.py'),'horizontal','H2',route,'matched']+([str(off)] if step>1 else [])
    exec(compile(src,'<C6 fixed box masked observations>','exec'),v)
    assert v['SEEDS']==list(range(10,30)) and v['stride']==step and v['GATE']==10.83
    np.testing.assert_array_equal(v['ts'],h0['t']);np.testing.assert_array_equal(v['ts'],h2['t'])
    if step==1:
     for ar,k1 in [(v['hd'],'h'),(v['xy']*100,'p')]:
      np.testing.assert_allclose(ar,h2[k1],atol=1e-8,rtol=0)
    t0,t1=v['t0'],v['t1'];u=v['U'];u=u[u.t.between(t0,t1)]
    va=v['vals'];med=np.median(va,axis=0)
    assert np.isfinite(va).all()
    speed=u.ds.abs().sum()/(t1-t0)
    N=v['nupd'];S=N['s']//20;R=N['r']//20
    xx=v['X'];mask=xx.t.between(t0,u.t.max())
    assert (xx.loc[mask,'s'].notna()).sum()==S and (xx.loc[mask,'range_direct_m'].between(.5,15,inclusive='neither')).sum()==R
    out.append(dict(route=route,q=step,offset=off,heading_deg=med[0],position_cm=med[1],DR_deg=h0m[0],DR_cm=h0m[1],both_lower=bool((med<h0m).all()),seconds=t1-t0,displacement_sum_m=u.ds.abs().sum(),odom_mean_m_s=speed,spatial_equiv_m_s=speed*step,range_n=R,polar_n=S,polar_Hz=S/(t1-t0),valid_range_Hz=R/(t1-t0),seeds_both_lower=int((va<h0v).all(axis=1).sum())))
    for i,s in enumerate(v['SEEDS']): seeds.append((route,step,off,s,*va[i],*h0v[i]))
    print(route,step,off,med,flush=True)
 assert len(out)==end-start
 pd.DataFrame(out).to_csv(D/f'rates_offsets_{start:02}.csv',index=False)
 pd.DataFrame(seeds,columns=['route','q','offset','seed','heading_deg','position_cm','DR_deg','DR_cm']).to_csv(D/f'rates_seeds_{start:02}.csv',index=False)
 if start==0 and end>=2: save('verified_base.json',dict(baselines=True))
 save(f'rate_results_{start:02}.json',dict(exit=0,finished=now(),script=meta['sha'],cases=len(out),seeds=len(seeds),baseline='All q1 heading and position errors agree within 1e-8',sha={fn:k.sha(D/fn) for fn in [f'rates_offsets_{start:02}.csv',f'rates_seeds_{start:02}.csv']}))
try:main()
except Exception:
 save('rates_error_'+datetime.datetime.now().strftime('%H%M%S')+'.json',dict(trace=traceback.format_exc(),time=now()))
 raise
