"""Per-calibration sweep model: M4 LS coefficients, M5 (d74370a eq5 refit), zone LOSO R_ss, sigma_p, kappa_s (stationary lag-1).
No drive data. Range (b0,b1,R_rr) unchanged: range does not use FP."""
import os,sys,math,pickle
CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
RC='/home/user/sionna-resimulation/research/awpl_rxlevel_recal_mw_20261213'; sys.path.insert(0,RC)
sys.path.insert(0,'/home/user/sionna-resimulation/research/awpl_rxlevel_recal_vs_rt_20261213/band_m88_m95')
from recal import fp_current,fp_recal
import station_repro as SRP
PTS=pd.read_csv(RC+'/out/station_sweep_points_recal.csv'); MOD=pd.read_csv(RC+'/out/station_model_recal.csv')
assert (PTS[['station','rf_dir','psi_deg']].values==S[['station','rf_dir','psi_deg']].values).all()
SIGP={'CURRENT':SIG_SP,'PRIMARY':PTS.packet_std_PRIMARY.median(),'SENS':PTS.packet_std_SENS.median()}
P0=SRP.load('/home/user/work/stage/inputs/station_sweep/DATA_FUSION_20261206/rf_probes_r5.csv')
def txn_s(name):
    p=P0 if name=='CURRENT' else SRP.drop_bad_txn(P0)
    c=fp_current(p.fp_unc.values) if name=='CURRENT' else fp_recal(p.fp_unc.values,p.rx_unc.values,name)
    q=p.assign(w=10**(c/10)).groupby(['new_name','rf_dir','txn','ctrl']).w.mean().unstack('ctrl').dropna()
    q['s']=(q[1]-q[0])/(q[1]+q[0]); return q.s.reset_index()
def build(name):
    Sc=S.copy(); Sc['s_meas']=PTS['s_'+name].values; Sc=Sc[np.isfinite(Sc.s_meas)].reset_index(drop=True)
    M=MOD[MOD.calibration==name].set_index('station'); STc=ST.copy()
    for i,r in STc.iterrows():
        g=Sc[Sc.station==r.station]; p=np.deg2rad(g.psi_deg.values)
        c,*_=np.linalg.lstsq(np.c_[np.ones(len(p)),np.cos(2*p),np.sin(2*p)],g.s_meas.values,rcond=None)
        STc.loc[i,['c0','a','b']]=c; STc.loc[i,['e0','ea','eb']]=M.loc[r.station,['e0','ea','eb']].values.astype(float)
    m4chk=np.abs(STc[['c0','a','b']].values-M.loc[STc.station,['c0','a','b']].values.astype(float)).max()
    ZSc={}
    for k in ('M4','M5'):
        rows=[]
        for i,r in STc.iterrows():
            Mi=Model(STc.drop(i).reset_index(drop=True),k); g=Sc[Sc.station==r.station]
            rows+=[(r.dx,v) for v in g.s_meas.values-Mi.hs(g.dx_m.values+AXd,np.deg2rad(g.psi_deg.values))[0]]
        L=pd.DataFrame(rows,columns=['dx','e']); L['z']=zidx(L.dx)
        ZSc[k]=L.groupby('z').e.apply(lambda v: np.mean(v**2)).reindex([0,1,2]).values+SIGP[name]**2
    tq=txn_s(name).merge(Sc[['station','rf_dir','dx_m','psi_deg']].rename(columns={'station':'new_name'}),on=['new_name','rf_dir'])
    sd=tq.groupby(['new_name','rf_dir']).s.std().median()
    pr=[]
    for i,r in STc.iterrows():
        Mi=Model(STc.drop(i).reset_index(drop=True),'M5'); tt=tq[tq.new_name==r.station].sort_values(['rf_dir','txn'])
        tt=tt.assign(e=tt.s.values-Mi.hs(tt.dx_m.values+AXd,np.deg2rad(tt.psi_deg.values))[0])
        for _,g in tt.groupby('rf_dir'): e=g.e.values; pr+=list(zip(e[:-1],e[1:]))
    A=np.array(pr); rho=np.corrcoef(A[:,0],A[:,1])[0,1]; ka=(1+rho)/(1-rho)
    return dict(ST=STc,ZS=ZSc,sigp=SIGP[name],sigp_txn_s=sd,kappa=ka,rho=rho,n_pose=len(Sc),n_txn=len(tq),m4chk=m4chk,tq=tq)
OUTD={}
for n in ('CURRENT','PRIMARY','SENS'):
    o=build(n); OUTD[n]=o
    print(n,'poses',o['n_pose'],'txn',o['n_txn'],'M4 coef vs d74370a max',round(o['m4chk'],8),'sigp %.4f (mW txn std med %.4f)'%(o['sigp'],o['sigp_txn_s']),
          'ZS M4',np.sqrt(o['ZS']['M4']).round(4),'M5',np.sqrt(o['ZS']['M5']).round(4),'kappa %.3f rho %.4f'%(o['kappa'],o['rho']),flush=True)
# gates for CURRENT against today's baseline
o=OUTD['CURRENT']
print('gate ZS M4',np.abs(o['ZS']['M4']-ZS['M4']).max(),'M5',np.abs(o['ZS']['M5']-ZS['M5']).max(),'ST',np.abs(o['ST'][['c0','a','b','e0','ea','eb']].values-ST[['c0','a','b','e0','ea','eb']].values).max())
m=o['tq'].merge(T[['new_name','rf_dir','txn','s']],on=['new_name','rf_dir','txn'],suffixes=('','_T')).dropna()
print('gate txn s vs sweep_txn.pkl: n',len(m),'max|d|',np.abs(m.s-m.s_T).max())
print('RR elev',np.sqrt(RR['elev']).round(4),'b0 b1',Model4(ST,'M4','elev').c.round(5))
pickle.dump({k:{kk:v for kk,v in o.items() if kk!='tq'} for k,o in OUTD.items()},open('/home/user/work/r30w/rc/sweep_cal.pkl','wb'))
