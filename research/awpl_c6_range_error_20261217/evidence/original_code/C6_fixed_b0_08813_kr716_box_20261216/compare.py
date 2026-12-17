"""Verify timing and per-seed metrics, report paired medians. No changes to prior results."""
from replay_kr import OUT,PRE,RUN,read,sha,store,now,prefix,inputs,same
from pathlib import Path
import numpy as np,pandas as pd,sys
meta=read(OUT/'contract.json')
assert meta['prior_inputs']==inputs
cols=['heading_deg','position_cm','NEES3']
table=pd.read_csv(PRE/'paired_seeds.csv',float_precision='round_trip').set_index(['route','arm','seed'])
rows=[];pairs=[];diffs=[];td=[];stats={};verified=0;maxerr=0;rej=0
for r in ['Loop','Zigzag']:
    for a in ['H0','H1','H2']:
        x=table.loc[(r,a)].sort_index()
        assert x.index.tolist()==list(range(10,30))
        archive=x[['baseline_'+c for c in cols]].copy()
        archive.columns=cols
        series={'Table_I':archive}
        for mult in (6.98,7.16):
            lab=prefix(mult,r,a);fname=lab+'.json'
            obj=read(RUN/fname)
            state=read(OUT/(str(round(mult*100))+'_done.json'))
            assert obj['sha256_source']==state['script']==meta['script']==sha(OUT/'replay_kr.py')
            assert sha(RUN/fname)==state['files'][fname]
            for ext,hh in obj['hashes'].items():assert sha(RUN/(lab+ext))==hh
            data=pd.read_csv(RUN/(lab+'.csv'),float_precision='round_trip')
            assert data.seed.tolist()==list(range(10,30))
            sm=pd.DataFrame(dict(seed=data.seed,heading_deg=data.head_rmse,position_cm=100*data.xy_rmse,NEES3=data.nees3)).set_index('seed')
            assert np.isfinite(sm.values).all()
            series[lab[:5]]=sm
            stats[r,a,mult]=obj
            if obj['fd_actual']:maxerr=max(maxerr,obj['fd_actual']['maxerr'])
            rej+=sum(obj['rejected'].values())
            assert obj['kr']==mult and obj['ks']==8.76
            with np.load(RUN/(lab+'.npz')) as z:
                same(np.sqrt((z['h']**2).mean(0)),sm.heading_deg,rtol=0,atol=1e-10)
                same(np.sqrt((z['p']**2).mean(0)),sm.position_cm,rtol=0,atol=1e-10)
                if mult==6.98:
                    oldtimes=z['t'];assert obj['exact_old_state_covariance_R_gates_error_samples']
                    same(sm.values,x[['matched_'+c for c in cols]].values,rtol=0,atol=1e-10)
                else:
                    np.testing.assert_array_equal(oldtimes,z['t'])
                    for key in ['t0','t1','samples','seeds','rss','updates','bias','ks','grid']:
                        assert obj[key]==stats[r,a,6.98][key]
                    if a=='H0':
                        np.testing.assert_array_equal(series['kr698'],sm)
                        assert obj['states_P']==stats[r,a,6.98]['states_P']
                    verified+=20
        z={'route':r,'arm':a}
        for cond,u in series.items():
            for c in cols:z[cond+'_'+c]=u[c].median()
        d=series['kr716']-series['kr698']
        for c in cols:
            v=z['kr716_'+c];u=z['kr698_'+c]
            z['delta_'+c]=v-u
            z['delta_pct_'+c]=100*(v/u-1)
            z['lower_n_'+c]=int((d[c]<0).sum())
            z['median_paired_delta_'+c]=d[c].median()
        z['both_improve_n']=int((d[cols[:2]]<0).all(axis=1).sum())
        pack=pd.concat([df.add_prefix(name+'_') for name,df in series.items()]+[d.add_prefix('delta_')],axis=1).reset_index()
        pack.insert(0,'arm',a);pack.insert(0,'route',r);pairs.append(pack)
        rows.append(z)
        td.append([r,{'H0':'DR','H1':'DR + range','H2':'DR + range + s'}[a],f"{z['kr716_heading_deg']:.2f}",f"{z['kr716_position_cm']:.1f}"])
allpairs=pd.concat(pairs,ignore_index=True)
assert verified==len(allpairs)==120 and not allpairs.duplicated(['route','arm','seed']).any()
for r,t in allpairs.groupby('route',sort=False):
    for kr in ('kr698','kr716'):
        from1=t[t.arm=='H1'].set_index('seed');to2=t[t.arm=='H2'].set_index('seed')
        s={'route':r,'kr':int(kr[2:])/100}
        for c in cols[:2]:
            a=from1[kr+'_'+c];b=to2[kr+'_'+c]
            s['reduction_pct_'+c]=100*(1-b.median()/a.median())
            s['better_n_'+c]=int((b<a).sum())
        diffs.append(s)
df=pd.DataFrame(rows);pol=pd.DataFrame(diffs)
df.to_csv(OUT/'comparison.csv',index=False,encoding='utf-8-sig')
allpairs.to_csv(OUT/'paired_seeds.csv',index=False,encoding='utf-8-sig')
pol.to_csv(OUT/'H1_to_H2.csv',index=False,encoding='utf-8-sig')
pd.DataFrame(td,columns=['Trajectory','Method','Heading RMSE (deg)','Position RMSE (cm)']).to_csv(OUT/'Table_I_kr716.csv',index=False,encoding='utf-8-sig')
print(df[['route','arm','delta_heading_deg','delta_position_cm','delta_pct_heading_deg','delta_pct_position_cm','kr716_NEES3','lower_n_heading_deg','lower_n_position_cm','both_improve_n']].round(6).to_string(index=False))
print(pol.to_string(index=False))
print('Paired',verified,'max_J_error',maxerr,'rejections',rej)
hashes={str(p.relative_to(OUT)):sha(p) for p in OUT.rglob('*') if p.is_file() and p.name!='verification.json'}
store(OUT/'verification.json',dict(question=meta['question'],role='Implementation self-check',argv=sys.argv,time=now(),commands=['python -B replay_kr.py 6.98','python -B replay_kr.py 7.16','python -B compare.py'],paired=verified,baseline_exact=6,negative_control_both_routes=True,max_abs_Jacobian_error=maxerr,rejected_all_runs=rej,hashes=hashes,
limits='Same logged routes; 20 paired initializations, not independent drives. Delta = 7.16 minus 6.98 for fixed b0, distinct from the joint-fit Table I columns. No manuscript change.'))

