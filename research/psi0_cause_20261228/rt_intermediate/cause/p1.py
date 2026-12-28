import pandas as pd,numpy as np,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
d=pd.read_pickle('d.pkl') if 0 else None
import pickle
d=pd.read_pickle('d.pkl'); st=d.groupby('station').dx_m.median().sort_values(); pick=[s for s in st.index if st[s]<-1.4 or st[s]>1.7]
fig,ax=plt.subplots(3,len(pick)//1 if 0 else 8,figsize=(26,10)); S=[(s) for s in pick][:16]
fig,ax=plt.subplots(4,8,figsize=(28,14)); 
for k,s in enumerate(S):
    g=d[d.station==s].sort_values('psi_deg'); i,j=divmod(k,8); a=ax[2*i,j]; b=ax[2*i+1,j]; x=g.psi_deg
    a.plot(x,g.s_PRIMARY,'ko-',ms=3); rs=(10**(g.ra/10)-10**(g.rb/10))/(10**(g.ra/10)+10**(g.rb/10)); a.plot(x,rs,'r-'); a.set_title(f'{st[s]:.2f}'); a.grid()
    b.plot(x,g.meas_A_dbm,'b.-',x,g.meas_B_dbm,'g.-'); b.plot(x,g.ra,'b--',x,g.rb,'g--',lw=.8); b.set_ylim(-108,-70); b.grid()
plt.tight_layout(); plt.savefig('p1.png',dpi=55)
