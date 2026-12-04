"""Test dual-port first-pulse distortion indicators on six frozen RT trajectories.

Run python pulse_test.py --data PATH --output PATH. PATH should contain original
R{2,4,5}_B0_Full_10__online.npz, extracted O0{1,2,3}_M0/CASES directories
and the archived PRIMARY_3136.csv (or a pre-extracted copy anywhere under PATH).
Only the observed Full transfer function goes into feature extraction.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

N_F, N_T, DF = 257, 1028, 1_950_000.0
DT_NS = 1e9 / (N_T * DF)
EVENT_THRESHOLD = 0.05
METRICS = ['xpr_var_db2','s_sd','centroid_gap_ns','peak_gap_ns','pooled_rms_ns',
           'xpr_var_flat_db2','s_tap4_abs','xpr_var_floor40_db2','xpr_var_floor80_db2',
           'xpr_var_core50_db2','abs_s_fp']

def cir(channel):
    return np.fft.ifft(channel * np.hanning(N_F)[None,:,None], n=N_T, axis=1) * N_F

def find_pulse(amp, onset, core_fraction=.3):
    """First local maximum beyond the official 30% observed rising edge.

    Window includes samples from onset through first falling-edge crossing
    (last sample >= fraction of the local peak) or first intervening local
    minimum. Maximum length 16 oversampled taps, no search into later echoes.
    For a secondary 50%-of-peak analysis trim leading core too.
    """
    stop = min(len(amp), onset + 16)
    crest = onset
    while crest+1 < stop and amp[crest+1] > amp[crest]:
        crest += 1
    threshold = core_fraction * amp[crest]
    end = crest
    while (end+1 < stop and amp[end+1] <= amp[end] and amp[end+1] >= threshold):
        end += 1
    start = onset
    if core_fraction > .3:
        while start < crest and amp[start] < threshold:
            start += 1
    return slice(start, end+1)

def xpr_vars(power, floor_rel):
    total = power.sum(axis=1)
    weights = total/total.sum()
    floor = max(total.max()*floor_rel, np.finfo(float).tiny)
    ratio_db = 10*np.log10((power[:,0]+floor)/(power[:,1]+floor))
    return np.dot(weights,(ratio_db - weights@ratio_db)**2), np.var(ratio_db)

def features(power, amp, onset, port):
    edge = find_pulse(amp[:,port], onset)
    p = power[edge]
    n = len(p)
    total = p.sum(axis=1)
    w = total/total.sum()
    times = np.arange(n)*DT_NS
    s = (p[:,0]-p[:,1])/total
    means = times @ p / p.sum(axis=0)
    xpr,flat = xpr_vars(p,1e-6)
    core = power[find_pulse(amp[:,port],onset,.5)]
    return dict(pulse_n=n,
                xpr_var_db2=xpr, xpr_var_flat_db2=flat,
                xpr_var_floor40_db2=xpr_vars(p,1e-4)[0],
                xpr_var_floor80_db2=xpr_vars(p,1e-8)[0],
                xpr_var_core50_db2=xpr_vars(core,1e-6)[0] if len(core)>=3 else np.nan,
                s_sd=np.sqrt(w@(s-w@s)**2), centroid_gap_ns=abs(means[1]-means[0]),
                peak_gap_ns=abs(np.diff(np.argmax(p,axis=0))[0])*DT_NS,
                pooled_rms_ns=np.sqrt(w@(times-w@times)**2),
                s_tap4_abs=abs(s[4]-s[0]) if n>=5 else np.nan, abs_s_fp=abs(s[0]))

def add_route(out, route, channel, labels, detector):
    received = cir(channel)
    amp = abs(received)
    peak = amp.max(axis=1)
    edge = (amp >= .3*peak[:,None,:]).argmax(axis=1)
    port = peak.argmax(axis=1) if detector=='native' else edge.argmin(axis=1)
    i = np.arange(len(received))
    tap = edge[i,port]
    assert np.array_equal(tap, labels['full_tap'])
    power = amp**2
    pp = power[i,tap]
    s = (pp[:,0]-pp[:,1])/pp.sum(axis=1)
    assert np.allclose(s,labels['s_full'],rtol=0,atol=1e-12)
    for j,row in enumerate(labels.itertuples(index=False)):
        feat = features(power[j],amp[j],int(tap[j]),int(port[j]))
        out.append(dict(route=route,pose_id=int(row.pose_id),row_index=j,detector=detector,
                        env='Office' if route.startswith('O') else 'Corridor',
                        s_fp=s[j], full_tap=tap[j], los_tap=row.los_tap, los=row.los,
                        e_s_mp=s[j]-row.s_los, same_tap=(tap[j]==row.los_tap) if row.los else np.nan,
                        **feat))

def extract(data):
    archived = next(data.glob('**/PRIMARY_3136.csv'), None)
    labels = pd.read_csv(archived or Path(__file__).with_name('corridor_labels.csv.gz'))
    rows=[]
    for route, part in labels.groupby('route'):
        part = part.sort_values('pose_id')
        H = np.load(data/f'{route}_B0_Full_10__online.npz')['Hrf']
        assert np.array_equal(part.pose_id,np.arange(len(H)))
        for det,pre in [('native','N'),('B','B')]:
            q=part[['pose_id']].copy()
            q['full_tap']=part[pre+'_F']; q['los_tap']=part[pre+'_L']; q['los']=True
            q['s_full']=part['s_N_F' if det=='native' else 's_F']
            q['s_los']=part['s_N_L' if det=='native' else 's_L']
            add_route(rows,route,H,q,det)
    for route in ['O01','O02','O03']:
        d = next(data.glob(f'**/{route}_O0_M0_FULL'))
        H=np.load(d/'H_FULL.npy')[:,:,:,0]
        groups=pd.read_csv(d/'FIRST_PATH.csv').set_index('pose_id')
        full=groups.query("channel=='FULL'").sort_index()
        los=groups.query("channel=='DIRECT_LOS'").sort_index()
        radio_ids=pd.read_csv(d/'RADIO_POSE.csv').pose_id
        assert np.array_equal(full.index,radio_ids) and np.array_equal(los.index,full.index)
        ok=los.valid.to_numpy()
        assert np.array_equal(ok,np.load(d/'LOS_EXISTS.npy').ravel()) and full.valid.all()
        q=pd.DataFrame(dict(pose_id=full.index,full_tap=full.fp_tap,s_full=full.s,
                            los_tap=los.fp_tap.where(ok),s_los=los.s.where(ok),los=ok))
        add_route(rows,route,H,q,'native')
    return pd.DataFrame(rows)

def evaluation(df):
    res=[]
    for (det,env), sub in df[df.los & (df.pulse_n>=3)].groupby(['detector','env']):
        for group,part in [('pooled',sub),*list(sub.groupby('route'))]:
            for mask,q in [('all',part),('same_tap',part[part.same_tap==True])]:
                for metric in METRICS:
                    keep=q.dropna(subset=[metric])
                    score=keep[metric]; err=keep.e_s_mp.abs(); event=err>EVENT_THRESHOLD
                    if event.nunique()!=2 or score.nunique()<2: continue
                    res.append(dict(detector=det,env=env,group=group,subset=mask,feature=metric,
                                    n=len(keep),events=event.sum(),prev=event.mean(),
                                    rho=spearmanr(score,err).statistic,auc=roc_auc_score(event,score),
                                    ap=average_precision_score(event,score)))
    return pd.DataFrame(res)

def external_gates(df):
    # All cutoffs learned only from the indicated source environment.
    rows=[]
    use=df[(df.detector=='native') & df.los & (df.pulse_n>=3)]
    for train_env,train in use.groupby('env'):
        target=use[use.env!=train_env]
        for metric in ['xpr_var_db2','s_sd','centroid_gap_ns','peak_gap_ns','pooled_rms_ns']:
            cutoff=train[metric].quantile(.75)
            for subset,test in [('all',target),('same_tap',target[target.same_tap==True])]:
                flag=test[metric]>cutoff; event=test.e_s_mp.abs()>EVENT_THRESHOLD
                rows.append(dict(source=train_env,target=test.env.iloc[0],feature=metric,subset=subset,
                                 cutoff=cutoff,n=len(test),prevalence=event.mean(),coverage=flag.mean(),
                                 flagged=int(flag.sum()),recall=flag[event].mean(),ppv=event[flag].mean(),
                                 mae_flagged=test.e_s_mp[flag].abs().mean(),
                                 median_flagged=test.e_s_mp[flag].abs().median(),
                                 median_unflagged=test.e_s_mp[~flag].abs().median()))
    return pd.DataFrame(rows)

def fit_scores(df):
    """Fixed feature lists and regularization. Test environments and routes unseen."""
    rows=[]
    use=df[(df.detector=='native') & df.los & (df.pulse_n>=3)].copy()
    models={'abs_s':['abs_s_fp'],'abs_s_width':['abs_s_fp','pooled_rms_ns'],'pulse':['xpr_var_db2','centroid_gap_ns','pooled_rms_ns'],
            'combined':['abs_s_fp','xpr_var_db2','centroid_gap_ns','pooled_rms_ns']}
    for train_env,train in use.groupby('env'):
        test=use[use.env!=train_env].copy()
        for tag,cols in models.items():
            model=make_pipeline(StandardScaler(), LogisticRegression(C=1,max_iter=3000))
            xx=lambda q: np.column_stack([q[c] if c=='abs_s_fp' else np.log1p(q[c]) for c in cols])
            model.fit(xx(train),(train.e_s_mp.abs()>EVENT_THRESHOLD))
            test['risk']=model.predict_proba(xx(test))[:,1]
            for route,part in [('pooled',test),*list(test.groupby('route'))]:
                for subset,t in [('all',part),('same_tap',part[part.same_tap==True])]:
                    if len(t)==0:continue
                    ev=t.e_s_mp.abs()>EVENT_THRESHOLD
                    if ev.nunique()<2:continue
                    rows.append(dict(source=train_env,target=t.env.iloc[0],group=route,
                                     subset=subset,model=tag,n=len(t),prev=ev.mean(),
                                     auc=roc_auc_score(ev,t.risk),ap=average_precision_score(ev,t.risk)))
    return pd.DataFrame(rows)


def transfer_scale(df):
    """Zero-mean effective multipath second moment, evaluated on the other scene.

    Fixed source quartiles in both coordinates. Shrink conditional squared-error
    means with 20 equivalent prior rows (marginal for 1-D, |s| for 2-D).
    NLL is a Gaussian working score. No Gaussian coverage is presumed.
    """
    rows=[]
    use=df[(df.detector=='native') & df.los & (df.pulse_n>=3)]
    for train_env,train in use.groupby('env'):
        test=use[use.env!=train_env].copy()
        global_mse=(train.e_s_mp**2).mean()
        base_sigma=np.sqrt(global_mse)
        tr=train.copy()
        te=test.copy()
        for tag,col in [('s','abs_s_fp'),('w','pooled_rms_ns')]:
            bounds=train[col].quantile([.25,.50,.75]).to_numpy()
            tr[tag]=np.searchsorted(bounds,train[col]); te[tag]=np.searchsorted(bounds,test[col])
        sm={}
        for dimensions,tag in [([], 'homogeneous'),(['s'],'abs_s'),(['w'],'width'),(['s','w'],'abs_s_width')]:
            if not dimensions:
                scale=np.full(len(te),base_sigma)
            else:
                sums=tr.assign(es2=tr.e_s_mp**2).groupby(dimensions).es2.agg(['sum','count'])
                if len(dimensions)==1:
                    prior=pd.Series(global_mse,index=sums.index)
                else:
                    prior=pd.Series([sm[int(k[0])] for k in sums.index],index=sums.index)
                mse=(sums['sum']+20*prior)/(sums['count']+20)
                if tag=='abs_s': sm=mse.to_dict()
                if len(dimensions)==1:
                    predicted_mse=te[dimensions[0]].map(mse)
                else:
                    predicted_mse=pd.Series([mse.get((x,y),sm[x]) for x,y in zip(te.s,te.w)],index=te.index)
                scale=np.sqrt(predicted_mse.to_numpy())
            z=te.e_s_mp.to_numpy()/scale
            te['nll']=.5*(np.log(2*np.pi)+2*np.log(scale)+z*z)
            te['z2']=z*z
            te['inside68']=abs(z)<=1
            te['inside95']=abs(z)<=1.96
            for subset,q in [('all',te),('same_tap',te[te.same_tap==True])]:
                rows.append(dict(source=train_env,target=q.env.iloc[0],subset=subset,
                                 model=tag,n=len(q),gaussian_nll=q.nll.mean(),
                                 mean_z2=q.z2.mean(),within_1sigma=q.inside68.mean(),
                                 within_1p96sigma=q.inside95.mean()))
    return pd.DataFrame(rows)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,default=Path('.'))
    parser.add_argument('--output',type=Path,default=Path('metrics'))
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    df=extract(args.data); df.to_csv(args.output/'packets.csv.gz',index=False)
    evaluation(df).to_csv(args.output/'univariate.csv',index=False)
    external_gates(df).to_csv(args.output/'external_gates.csv',index=False)
    fit_scores(df).to_csv(args.output/'external_models.csv',index=False)
    transfer_scale(df).to_csv(args.output/'external_scale.csv',index=False)
    print(df.groupby(['env','detector','route']).agg(n=('pose_id','size'),los=('los','sum'),pulse_min=('pulse_n','min'),pulse_max=('pulse_n','max')))
if __name__=='__main__':
    main()
