"""T0: tag_deg=0 재현 (격자 102,600 점 + 실측 자세 8,474 점)."""
from s1 import *
import zipfile, time
M=model(33); R=V/'stage0/src/repo/research/awpl_rotation_info_20261221/results'
g=pd.read_csv(R/'sim_grid_los.csv.gz'); d=pd.read_csv(R/'meas_drive_epochs.csv.gz'); rows=[]; t=time.time()
def cmp(n,a,b):
    r=dict(item=n,n=len(b),rms=rms(a-b),max=float(np.abs(a-b).max())); r['ok']=r['rms']<=1e-4 and r['max']<=1e-3; rows.append(r)
    r['csv_half_ulp_max']=float((0.5*10.**(np.floor(np.log10(np.maximum(np.abs(b),1e-12)))-sig+1)).max())
sig=5; x,y,p=F.AX+g.dx_m.values,F.AY+g.dy_m.values,np.deg2rad(g.psi_deg.values)
cmp('grid s',S(M,x,y,p),g.s.values); cmp('grid ds_dpsi',h_psi(M,x,y,p),g.ds_dpsi.values); cmp('grid Hs_g',q_joint(M,x,y,p),g.Hs_g.values)
sig=6; x,y,p=d.x.values,d.y.values,d.psi.values
cmp('drive s_LoS',S(M,x,y,p),d.s_LoS.values); cmp('drive dpsi_LoS',h_psi(M,x,y,p),d.dpsi_LoS.values); cmp('drive Hg_LoS',q_joint(M,x,y,p),d.Hg_LoS.values)
T=pd.DataFrame(rows); T.to_csv(O1/'t0.csv',index=False); print(T.to_string()); print('sec',round(time.time()-t,1)); assert T.ok.all(),'T0 FAIL'
print('T0 PASS')
