import numpy as np,pandas as pd
d=pd.read_pickle('d.pkl'); d['raw_A']=np.where(d.meas_A_dbm>-88,(d.meas_A_dbm-2.3334*88)/3.3334,d.meas_A_dbm); d['raw_B']=np.where(d.meas_B_dbm>-88,(d.meas_B_dbm-2.3334*88)/3.3334,d.meas_B_dbm)
z=np.load('/home/user/w/rt/s/sweep.npz'); d['srt']=z['s']; be=np.where(d.dx_m<0,0.,180.); d['rel']=(be-d.psi_deg+180)%360-180; d['b']=((d.rel+195)%360//30).astype(int)*30-180
T=lambda a,b:10*np.log10(10**(a/10)+10**(b/10)); d['tm']=T(d.meas_A_dbm,d.meas_B_dbm); d['tr']=T(d.ra,d.rb)
for n,m in(('L dx<=-1.8',d.dx_m<-1.65),('R dx>=1.8',d.dx_m>1.65),('|dx| .9-1.6',d.dx_m.abs().between(.8,1.65))):
    g=d[m].groupby('b'); print(n); print(pd.DataFrame(dict(n=g.size(),A=g.meas_A_dbm.mean(),rtA=g.ra.mean(),B=g.meas_B_dbm.mean(),rtB=g.rb.mean(),tot=g.tm.mean(),rttot=g.tr.mean(),dtot=(g.tm.mean()-g.tr.mean()),s=g.s_PRIMARY.mean(),srt=g.srt.mean(),ds=g.s_PRIMARY.mean()-g.srt.mean())).round(2).to_string())
