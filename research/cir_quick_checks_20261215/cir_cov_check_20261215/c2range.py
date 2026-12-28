import sys, numpy as np, pandas as pd
sys.path.insert(0,'/home/user/work/cirq'); from rfb import probes
from scipy import stats
rows=[]
for q in probes('/home/user/dl/c2/tag_raw.rfb5'):
    a=np.abs(q['c']); c=q['c']; fp=q['fp']; i0=int(np.floor(fp))
    n2=np.median(a[:max(i0-40,10)]**2)
    rows.append(dict(txn=q['txn'],typ=q['typ'],port='A' if q['ctrl']==1 else 'B',fpfr=fp-i0,
        sh0=a[i0]/a[i0+1],sh2=a[i0+2]/a[i0+1],sh3=a[i0+3]/a[i0+1],sh4=a[i0+4]/a[i0+1],
        ph21=np.angle(c[i0+2]*np.conj(c[i0+1])),ph31=np.angle(c[i0+3]*np.conj(c[i0+1])),
        snr=10*np.log10(a[i0:i0+4].max()**2/max(n2,1)),rxpacc=q['rxpacc']))
D=pd.DataFrame(rows); print('probes',len(D),D.typ.value_counts().to_dict())
F=['sh0','sh2','sh3','sh4','fpfr','ph21','ph31','snr']
f=D.groupby(['txn','port'])[F].mean().unstack('port'); f.columns=[a+'_'+b for a,b in f.columns]
for k in F: f[k+'_m']=(f[k+'_A']+f[k+'_B'])/2; f[k+'_d']=f[k+'_A']-f[k+'_B']
T=pd.read_csv('in/rf_txn_C2.csv'); T=T[T.ok&np.isfinite(T.x_m)&(T.fit_gap_s<0.2)]
AX,AY,H,B0,B1=3.3109,0.0099,1.568,0.8431,0.3051
dx=T.x_m-AX; dy=T.y_m-AY; rho=np.hypot(dx,dy); d=np.sqrt(rho**2+H**2)
T['rho']=rho; T['dx']=dx
for leg,col in (('A','range_a_direct_m'),('B','range_b_direct_m')):
    T['e_'+leg]=T[col]-(d+B0+B1*rho/d)
X=T.merge(f,left_on='txn',right_index=True)
pd.set_option('display.width',200)
for leg in ('A','B'):
    Y=X[(X.pair_leg==leg)&np.isfinite(X['e_'+leg])&(X['e_'+leg].abs()<1.0)].copy(); e=Y['e_'+leg]
    Y['e']=e; Y['er']=e-np.polyval(np.polyfit(Y.rho,e,2),Y.rho)  # remove smooth geometry trend
    print('\nleg %s n %d range resid RMS %.3f m (after rho trend %.3f)'%(leg,len(Y),np.sqrt((e**2).mean()),np.sqrt((Y.er**2).mean())))
    own=leg  # port that measured range = leg port
    cols=[k+'_'+own for k in F]+[k+'_m' for k in ('sh0','sh2','sh3')]+[k+'_d' for k in ('sh0','sh2')]
    out=[(k,stats.spearmanr(Y[k],Y.er,nan_policy='omit')[0]) for k in cols]
    print(' spearman with range resid (trend removed):',' '.join('%s %.2f'%(k,v) for k,v in sorted(out,key=lambda x:-abs(x[1]))))
    # blocked CV (5 contiguous time blocks)
    Y=Y.sort_values('txn').reset_index(drop=True); blk=np.array_split(np.arange(len(Y)),5)
    for nm,cs in (('own-port shape',[k+'_'+own for k in ('sh0','sh2','sh3','sh4','fpfr')]),('own shape+phase',[k+'_'+own for k in ('sh0','sh2','sh3','sh4','fpfr','ph21','ph31')]),('port-mean shape',[k+'_m' for k in ('sh0','sh2','sh3','sh4')])):
        pr=np.zeros(len(Y))
        for b in blk:
            tr=np.setdiff1d(np.arange(len(Y)),b); Xt=np.c_[np.ones(len(tr)),Y.loc[tr,cs].values,Y.rho.values[tr],Y.rho.values[tr]**2]
            c=np.linalg.lstsq(Xt,Y.e.values[tr],rcond=None)[0]; pr[b]=np.c_[np.ones(len(b)),Y.loc[b,cs].values,Y.rho.values[b],Y.rho.values[b]**2]@c
        p0=np.zeros(len(Y))
        for b in blk:
            tr=np.setdiff1d(np.arange(len(Y)),b); Xt=np.c_[np.ones(len(tr)),Y.rho.values[tr],Y.rho.values[tr]**2]
            c=np.linalg.lstsq(Xt,Y.e.values[tr],rcond=None)[0]; p0[b]=np.c_[np.ones(len(b)),Y.rho.values[b],Y.rho.values[b]**2]@c
        print('  blocked-CV RMS: geometry-only %.3f -> +%s %.3f'%(np.sqrt(np.mean((Y.e-p0)**2)),nm,np.sqrt(np.mean((Y.e-pr)**2))))
