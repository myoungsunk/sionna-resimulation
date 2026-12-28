import numpy as np, pandas as pd
from scipy import stats
exec(open('ana2.py').read().split("P=T.merge")[0].replace('probe_feats2','probe_feats3'))
S=['sh0','sh2','sh3','sh4']
g=D.groupby(['sha','port'])[S].median().unstack('port'); g.columns=[a+'_'+b for a,b in g.columns]
for k in S: g[k+'_d']=g[k+'_A']-g[k+'_B']
P=pd.read_pickle('pose_tab2.pkl').merge(g,left_on='raw_sha256',right_index=True).reset_index(drop=True)
src=open('ana2.py').read(); exec(src[src.index('def loso'):src.index('P=P.reset_index')])
for k in [s+'_d' for s in S]:
    # partial: residual of e on s vs residual of feature on s
    ex=P.e_loso-np.polyval(np.polyfit(P.s_PRIMARY,P.e_loso,1),P.s_PRIMARY); fx=P[k]-np.polyval(np.polyfit(P.s_PRIMARY,P[k],1),P.s_PRIMARY)
    print('%-7s spearman e %.3f | partial on s %.3f'%(k,stats.spearmanr(P[k],P.e_loso)[0],stats.spearmanr(fx,ex)[0]))
base=['s_PRIMARY']
for nm,c in {'s only':base,'s + shape diff':base+[s+'_d' for s in S],'s + shape A,B':base+[s+'_A' for s in S]+[s+'_B' for s in S],
             's + shape + leakfree':base+[s+'_d' for s in S]+['Ltail_d','drms_late_d','rise_d','kurt_d']}.items():
    r=P.e_loso.values-loso(c)
    print('%-22s'%nm,' '.join('%s %.3f'%(z,np.sqrt(np.mean(r[P.zone==z]**2))) for z in ('near','mid','far')))
