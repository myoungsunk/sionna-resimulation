"""변형 V0, V1, V4, V5 의 첫 경로 s 를 실측, V0 와 비교. -> out/scene_variants.csv, out/slots.csv.gz, out/readout.csv, out/check_V0.csv"""
from pathlib import Path
import numpy as np, pandas as pd
R = Path(__file__).resolve().parents[1]; V = ['V0', 'V1', 'V4', 'V5']; MAIN = ['V4', 'V5']; FF = dict(old='Y', new='H')      # V1 은 민감도 참고. 읽는 법에 넣지 않는다
S = pd.read_csv(R.parent/'run4/out/resid_slots.csv.gz'); S = S[S.both].copy(); S['run'] = S.route.replace('Zigzag', 'C2'); M = pd.read_csv(R.parent/'run7_causes/out/measured.csv')[['run', 'txn', 's_current']]
S = S[['route', 'run', 'txn', 't', 'dx', 'y', 's_meas', 's_H', 's_Y']].merge(M, on=['run', 'txn'], how='left', validate='1:1'); C = []; tie = S.reset_index(drop=True)
for v in V:
    for f in FF:
        z = np.load(R/f'cache/obs_{v}_{f}.npz'); p = pd.DataFrame(dict(run=z['run'], txn=z['txn'], tp=z['t'])); fail = z['fail'][:, 0, 3]
        p[f'{v}_{f}'] = np.where(fail == '', z['s'][:, 0, 3], np.nan); p[f'{v}_{f}_mod'] = z['s_mod'][:, 0]; p[f'{v}_{f}_tot'] = z['s'][:, 0, 6]; p[f'{v}_{f}_np'] = z['n_path']; p[f'{v}_{f}_n1'] = z['s'][:, 0, 1]
        tie = tie.merge(p, on=['run', 'txn'], how='left', validate='1:1'); assert (tie.tp-tie.t).abs().max() < 2e-2, (tie.tp-tie.t).abs().max(); tie = tie.drop(columns='tp')
for f, k in FF.items(): e = (tie[f'V0_{f}']-tie[f's_{k}']).abs(); C.append(dict(ffd=f, n=int(e.notna().sum()), max_abs=e.max(), p999=e.quantile(.999)))
C = pd.DataFrame(C); C.to_csv(R/'out/check_V0.csv', index=False); print(C); cols = [f'{v}_{f}' for v in V for f in FF]; print('빈 시점', tie[cols].isna().sum().to_dict()); T = tie[tie[cols].notna().all(axis=1)]; T.to_csv(R/'out/slots.csv.gz', index=False, float_format='%.7g'); O = []
for f in FF:
    for r, g in T.groupby('route', sort=False):
        for zn, k in {'전체': g.dx.notna(), '-2~2': g.dx.abs() <= 2, 'dx<-2': g.dx < -2, 'dx>2': g.dx > 2}.items():
            h = g[k]
            for v in V:
                e, c, d = h.s_meas-h[f'{v}_{f}'], (h.s_current-h[f'{v}_{f}']).dropna(), h[f'{v}_{f}']-h[f'V0_{f}']; O.append(dict(variant=v, ffd=f, route=r, zone=zn, n=len(h), rmse=np.sqrt((e**2).mean()), mean_resid=e.mean(), ds_rms_vs_V0=np.sqrt((d**2).mean()), ds_mean_vs_V0=d.mean(), ds_absmax_vs_V0=d.abs().max(), rmse_current=np.sqrt((c**2).mean()), n_current=len(c), ds_total_rms_vs_V0=np.sqrt(((h[f'{v}_{f}_tot']-h[f'V0_{f}_tot'])**2).mean()), rmse_total=np.sqrt(((h.s_meas-h[f'{v}_{f}_tot'])**2).mean())))
O = pd.DataFrame(O); b = O[O.variant == 'V0'].set_index(['ffd', 'route', 'zone']); O['drmse_vs_V0'] = O.rmse-O.set_index(['ffd', 'route', 'zone']).index.map(b.rmse); O['drmse_current_vs_V0'] = O.rmse_current-O.set_index(['ffd', 'route', 'zone']).index.map(b.rmse_current); O.to_csv(R/'out/scene_variants.csv', index=False, float_format='%.6g'); X = []
for f in FF:
    q = O[O.ffd == f]; n = q[(q.zone == '-2~2') & q.variant.isin(MAIN)]; good = [v for v, h in n.groupby('variant') if (h.drmse_vs_V0 <= -.03).all()]; small = (q[q.variant.isin(MAIN) & q.zone.isin(['전체', '-2~2'])].ds_rms_vs_V0 < .02).all(); some = (n.drmse_vs_V0 <= -.03).any()
    X.append(dict(ffd=f, readout='구조물 영향 유력' if good else '구조물·문으로는 설명되지 않음' if small else '재질·치수 확인 필요' if some else '영향은 있으나 잔차를 설명하지 못함', variants=' '.join(good), min_ds=q[q.variant.isin(MAIN) & q.zone.isin(['전체', '-2~2'])].ds_rms_vs_V0.min(), best_near_drmse=n.drmse_vs_V0.min()))
X = pd.DataFrame(X); X.to_csv(R/'out/readout.csv', index=False, float_format='%.6g'); pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30); print(O.round(3).to_string()); print(X.to_string())
