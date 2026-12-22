"""C6 Zigzag 입력과 P8 C2 입력 대조(읽기만). 저장소 루트에서 PYTHONPATH=P8/code 로 실행."""
import numpy as np, pandas as pd
from pathlib import Path
import common as cm
C6 = Path(r'C:/Users/Myoungsun Kim/Documents/Codex/2026-12-15/cir-1-2-data-b-c2/work/awpl_c6_release_20261217/research/awpl_c6_range_error_20261217')
z = np.load(C6/'inputs/Zigzag.npz'); U6, X6, T6, w6 = z['U'], z['X'], z['Tr'], z['win']
print('C6 win', w6, 'U', U6.shape, 'X', X6.shape, 'Tr', T6.shape, 'Tr t', T6[0,0], T6[-1,0])
U, rf, T, (lo, hi), d0 = cm.load('C2', m=None)
print('P8 win', lo, hi, 'U', len(U), 'rf', len(rf), 'T', len(T), 'delta0 deg', np.degrees(d0))
# U
Ut = U.t.values; k = np.searchsorted(Ut, U6[:,0]); ok = (k < len(Ut)) & (np.abs(Ut[np.minimum(k,len(Ut)-1)]-U6[:,0]) < 1e-9)
print('U time match', ok.mean(), 'ds maxdiff', np.abs(U.ds.values[k[ok]]-U6[ok,1]).max(), 'wz maxdiff', np.abs(U.wz.values[k[ok]]-U6[ok,2]).max())
# truth yaw vs P8 T (m=None) and map yaw
for m in (None, 0., 1.8, 2.3):
    _,_,Tm,_,_ = cm.load('C2', m=m)
    tt = T6[:,0]; sel = (tt>=Tm.t.min())&(tt<=Tm.t.max())
    dy = np.degrees(cm.wrap(T6[sel,3]-np.interp(tt[sel], Tm.t, Tm.yaw))); dx = T6[sel,1]-np.interp(tt[sel],Tm.t,Tm.x); dyy = T6[sel,2]-np.interp(tt[sel],Tm.t,Tm.y)
    print('m', m, 'yaw diff deg med %.4f ptp %.4f'%(np.median(dy), np.ptp(dy)), 'x diff med %.4f y diff med %.4f'%(np.median(dx), np.median(dyy)))
# s
r = rf.set_index('t'); X6d = pd.DataFrame(X6, columns=['t','s','r']); X6d['txn'] = z['txn']
rr = pd.read_csv(cm.I/'bc2/ekf_export/rf_txn_C2.csv'); rr = rr.set_index('txn')
j = X6d.join(rr[['s']], on='txn', rsuffix='_cur')
print('s C6(PRIMARY) vs export s: mean diff %.4f, rms diff %.4f, corr %.4f'%((j.s-j.s_cur).mean(), np.sqrt(((j.s-j.s_cur)**2).mean()), j[['s','s_cur']].corr().iloc[0,1]))
rec = pd.read_csv('research/awpl_rxlevel_recal_mw_20261213/out/rf_txn_C2_recal.csv').set_index('txn')
j2 = X6d.join(rec[['s_PRIMARY','s_CURRENT']], on='txn'); print('C6 s == recal s_PRIMARY max', np.nanmax(np.abs(j2.s-j2.s_PRIMARY)), 'n nan', j2.s_PRIMARY.isna().sum())
print('range: C6 nonnan', np.isfinite(X6[:,2]).sum(), 'P8 legA', np.isfinite(rf.range_direct_m).sum() if 'range_direct_m' in rf else None)
