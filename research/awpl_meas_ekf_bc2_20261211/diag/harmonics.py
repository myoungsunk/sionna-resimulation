import os,sys; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from model import *
rows=[]
for st,g in S.groupby('station'):
    p=np.deg2rad(g.psi_deg.values); y=g.s_meas.values
    def fit(cols):
        A=np.c_[[np.ones_like(p)]+cols].T if False else np.column_stack([np.ones_like(p)]+cols)
        c,*_=np.linalg.lstsq(A,y,rcond=None); return np.sqrt(np.mean((y-A@c)**2)),c
    r2,c2=fit([np.cos(2*p),np.sin(2*p)])
    r12,c12=fit([np.cos(p),np.sin(p),np.cos(2*p),np.sin(2*p)])
    r124,_=fit([np.cos(p),np.sin(p),np.cos(2*p),np.sin(2*p),np.cos(4*p),np.sin(4*p)])
    rows.append(dict(station=st,dx=g.dx_m.iloc[0],n=len(g),psi_span=np.ptp(g.psi_deg),rms_2psi=r2,rms_1_2psi=r12,rms_1_2_4psi=r124,amp1=np.hypot(c12[1],c12[2]),amp2=np.hypot(c12[3],c12[4])))
R=pd.DataFrame(rows).sort_values('dx'); print(R.round(3).to_string()); print(R[['rms_2psi','rms_1_2psi','rms_1_2_4psi','amp1','amp2']].median().round(3))
# angular structure of the station residual: lag-k autocorrelation along psi (10 deg steps)
ac={1:[],2:[],3:[],9:[]}
for st,g in S.groupby('station'):
    g=g.sort_values('psi_deg'); p=np.deg2rad(g.psi_deg.values); y=g.s_meas.values
    A=np.column_stack([np.ones_like(p),np.cos(2*p),np.sin(2*p)]); r=y-A@np.linalg.lstsq(A,y,rcond=None)[0]
    for k in ac: ac[k].append(np.corrcoef(r[:-k],r[k:])[0,1])
print('station residual autocorr along psi: '+', '.join('lag %d (%d deg) %.2f'%(k,10*k,np.median(v)) for k,v in ac.items()))
print('psi step median', S.sort_values(['station','psi_deg']).groupby('station').psi_deg.apply(lambda v: np.median(np.diff(v))).median())
