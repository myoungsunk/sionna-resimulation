from pathlib import Path
import json,hashlib
import numpy as np,pandas as pd
a=Path(__file__).resolve().parent;w=a.parent
p=w.parent/'outputs/CIR_v4_interface/R5_range_direct_PRIMARY.csv'
g=w/'diag/R5_pose_PRIMARY.csv'
sha=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
assert sha(p)==json.loads((w/'v4/manifest.json').read_bytes())['checksums'][p.name]
assert sha(g)==json.loads((w/'v4b/manifest.json').read_bytes())['checksums'][g.name]
r=pd.read_csv(p).query("pair_leg=='A' and 0.5<range_direct_m<15").copy()
t=pd.read_csv(g)[['station','pose_row','dx_m','y_m']]
r=r.merge(t,on=['station','pose_row'],validate='many_to_one').sort_values(['pose_row','txn'])
assert len(r)==12983
st=pd.read_csv(w/'v4/ekf_input/station_model_v4.csv').query("calibration=='PRIMARY'").copy()
h=1.568
def elev(d,y):
    rho=np.hypot(d,y);rm=np.hypot(rho,h)
    return rm,np.c_[np.ones(len(rho)),rho/rm]
dr,xr=elev(r.dx_m,r.y_m-.0156)
ds,xs=elev(st.dx,st.dy)
c=np.linalg.lstsq(xs,st.r_med-ds,rcond=None)[0]
out=dict(range_sha256=sha(p),pose_sha256=sha(g),filter="pair_leg A, 0.5 < range_direct_m < 15 m, consecutive valid A rows within each pose_row, pooled Pearson",n_ranges=len(r),n_poses=r.pose_row.nunique(),given_c1=.7493,kappa_r_used=6.98)
def lag(name,e):
    now=pd.Series(e,index=r.index)
    prev=now.groupby(r.pose_row).shift()
    c1=now.corr(prev)
    out[name]=dict(n_lag_pairs=int(prev.notna().sum()),c1=float(c1),kappa=float((1+c1)/(1-c1)))
lag('elev_v4_station_table',r.range_direct_m-dr-xr@c)
pred=np.zeros(len(r))
for s in st.station:
    pick=(st.station!=s).values;sub=(r.station==s).values
    pred[sub]=xr[sub]@np.linalg.lstsq(xs[pick],(st.r_med-ds)[pick],rcond=None)[0]
lag('elev_v4_LOSO',r.range_direct_m-dr-pred)
lag('constant_bias_geometry',r.range_direct_m-dr)
lag('station_median',r.range_direct_m-r.station.map(st.set_index('station').r_med))
print(out)
(a/'range_check.json').write_text(json.dumps(out,indent=2))

