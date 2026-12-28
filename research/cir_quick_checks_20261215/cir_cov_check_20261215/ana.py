import numpy as np, pandas as pd
from scipy import stats
D=pd.read_pickle('probe_feats.pkl'); P=pd.read_csv('in/station_sweep_points_recal.csv'); M=pd.read_csv('in/station_model_recal.csv')
M=M[M.calibration=='PRIMARY'].set_index('station')
D=D[np.isfinite(D.fp_rc)]
D['w']=10**(D.fp_rc/10)
q=D.groupby(['sha','txn','port']).w.mean().unstack('port').dropna()
q['s']=(q.A-q.B)/(q.A+q.B)
ps=q.groupby('sha').s.mean().rename('s_mine_txnmean')
P=P.merge(ps,left_on='raw_sha256',right_index=True)
print('gate s_mine vs s_PRIMARY: corr %.4f max|d| %.4f med|d| %.4f'%(np.corrcoef(P.s_mine_txnmean,P.s_PRIMARY)[0,1],np.abs(P.s_mine_txnmean-P.s_PRIMARY).max(),np.abs(P.s_mine_txnmean-P.s_PRIMARY).median()))
P=P[np.isfinite(P.s_PRIMARY)].copy()
# LOSO M4-like: interp coefficients of other stations over dx
st=M[['dx','c0','a','b']].sort_values('dx')
pred=[]
for _,r in P.iterrows():
    o=st.drop(r.station); ps_=np.deg2rad(r.psi_deg)
    c=[np.interp(r.dx_m,o.dx.values,o[k].values) for k in ('c0','a','b')]
    pred.append(c[0]+c[1]*np.cos(2*ps_)+c[2]*np.sin(2*ps_))
P['e_loso']=P.s_PRIMARY-np.array(pred)
# in-station fit
P['e_in']=np.nan
for s_,g in P.groupby('station'):
    p=np.deg2rad(g.psi_deg.values); X=np.c_[np.ones(len(p)),np.cos(2*p),np.sin(2*p)]
    c,*_=np.linalg.lstsq(X,g.s_PRIMARY.values,rcond=None); P.loc[g.index,'e_in']=g.s_PRIMARY.values-X@c
P['zone']=np.where(P.dx_m.abs()<0.8,'near',np.where(P.dx_m.abs()<2.0,'mid','far'))
print(P.groupby('zone')[['e_loso','e_in']].apply(lambda g: np.sqrt((g**2).mean())).round(3))
F=['rise','pk2fp','mex','drms','kurt','fpfrac','late2fp','near2fp','snr']
D['fp2rx']=D.fp_dbm-D.rx_dbm; F=F+['fp2rx']
f=D.groupby(['sha','port'])[F].median().unstack('port')
f.columns=[a+'_'+b for a,b in f.columns]
for k in F: f[k+'_d']=f[k+'_A']-f[k+'_B']; f[k+'_m']=(f[k+'_A']+f[k+'_B'])/2
# within-pose probe spread of fp-based s? (packet) skip
P=P.merge(f,left_on='raw_sha256',right_index=True)
P.to_pickle('pose_tab.pkl')
def tab(target,cols,tr=np.abs):
    out=[]
    for k in cols:
        x=P[k].values; y=tr(P[target].values); ok=np.isfinite(x)&np.isfinite(y)
        rho=stats.spearmanr(x[ok],y[ok])[0]
        # within-zone partial: rank corr after removing zone (rank within zone)
        rz=[]
        for z,g in P[ok].groupby('zone'): rz.append(stats.spearmanr(g[k],tr(g[target]))[0])
        out.append((k,round(rho,3),*np.round(rz,3)))
    return pd.DataFrame(out,columns=['feat','rho_all','far','mid','near']).sort_values('rho_all',key=abs,ascending=False)
pd.set_option('display.width',200)
print('\n|e_loso| vs features (port mean _m, port diff _d)'); print(tab('e_loso',[k+'_m' for k in F]+[k+'_d' for k in F]).head(12).to_string(index=False))
print('\nsigned e_loso vs port-diff features'); print(tab('e_loso',[k+'_d' for k in F],tr=lambda v:v).head(8).to_string(index=False))
print('\n|e_in| vs features'); print(tab('e_in',[k+'_m' for k in F]+[k+'_d' for k in F]).head(10).to_string(index=False))
print('n poses',len(P),'stations',P.station.nunique())
