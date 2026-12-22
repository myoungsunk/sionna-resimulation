"""P5 1단계: 정지 899 pose 표(L3, L5, L6 mW/dB)와 등가 헤딩 오차. 저장소 루트에서: python -B poses.py <결과폴더>
헤딩 오차 부호: eps = psi_hat - psi. 관측 s_L6을 L3 곡선에 맞춰 읽은 헤딩에서 실제 헤딩을 뺀 값이다."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, '.')
from meas_ffd_forward import load_forward, RT_ANCHOR
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); K = Path('artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git'); key = ['station', 'rf_dir']
fw = load_forward('deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip', 'deliverables/AWPL_3ZONE_GITHUB_20261210/payload', bank41=(), bank257=(K/'LP_plus45_bank.npz', K/'LP_minus45_bank.npz'))
q = lambda x, y, deg: fw.bank.q_map(np.column_stack(np.broadcast_arrays(x, y, np.radians(deg))).astype(float), RT_ANCHOR)
d = pd.read_csv('research/pol_heading_causal_20261221/P0/runs/pose_levels/pose_levels_899.csv').rename(columns={'s_L6': 's_L6_dB'})
R = pd.read_csv('meas_ffd_ekf_results/phase1_inputs/bc2/station_sweep/DATA_FUSION_20261206/rf_probes_r5.csv', usecols=['new_name', 'rf_dir', 'txn', 'txn_ok', 'probe', 'route', 'fp_dbm']).rename(columns={'new_name': 'station'})
R = R[(R.probe != 'POLL') & (R.txn_ok == 1)].assign(mw=lambda v: 10**(v.fp_dbm/10)); g = R.groupby(key+['txn', 'route']); m = g.mw.mean().unstack().dropna(); b = g.fp_dbm.mean().unstack().dropna()
T = pd.DataFrame(dict(s=(m.A-m.B)/(m.A+m.B), s_dB=np.tanh((b.A-b.B)*np.log(10)/20), fp=10*np.log10(np.maximum(m.A, m.B)))).reset_index()
a = T.groupby(key).agg(s_L6=('s', 'mean'), chk=('s_dB', 'mean'), sd=('s', 'std'), sd_dB=('s_dB', 'std'), n_txn=('s', 'size'), fp_max_dbm=('fp', 'median')).reset_index(); d = d.merge(a, on=key, validate='1:1'); assert len(d) == 899 and (d.chk-d.s_L6_dB).abs().max() < 1e-12
h = .5; d['a_deg'] = (q(d.x_m, d.y_m, d.psi_deg+h)-q(d.x_m, d.y_m, d.psi_deg-h))/(2*h)   # L3 수치 미분, 1/deg
G = np.arange(-180, 180, .25)

def roots(c, v):
    """G 위의 주기 곡선 c에서 c=v인 각(선형 보간). 없으면 빈 배열."""
    e = c-v; f = np.r_[e[1:], e[0]]; i = np.flatnonzero((e == 0) | (e*f < 0)); return G[i]+.25*e[i]/(e[i]-f[i])
wrap = lambda x: (x+180) % 360-180
def nearest(c, v, psi):
    # +-90도 안에서만 찾는다. 곡선은 180도마다 되풀이되므로 반대쪽 봉우리의 해로 건너뛰지 않게 한다
    z = wrap(roots(c, v)-psi); z = z[abs(z) <= 90]
    if len(z): return z[np.argmin(abs(z))], len(z)
    w = wrap(G-psi); k = abs(w) <= 90; return w[k][np.argmin(abs(c-v)[k])], 0   # 해가 없으면 곡선이 v에 가장 가까워지는 각
_c = .9*np.cos(2*np.radians(G-3)); assert len(roots(_c, .2)) == 4 and abs(nearest(_c, .9*np.cos(2*np.radians(27.)), 25)[0]-5) < .01 and nearest(_c, .95, 0)[1] == 0

cur = {}
for (st, _), z in d.groupby(['station', 'physical_block']):
    x, y = z.x_m.iloc[0], z.y_m.iloc[0]; assert np.ptp(z.x_m) < 1e-9 and np.ptp(z.y_m) < 1e-9; cur[st] = q(np.full(len(G), x), y, G)
for t in ('s_L6', 's_L6_dB', 's_L5'):
    w = [nearest(cur[r.station], getattr(r, t), r.psi_deg) for r in d.itertuples()]; d['eps_exact_'+t[2:]] = [v[0] for v in w]; d['n_root_'+t[2:]] = [v[1] for v in w]; d['eps_lin_'+t[2:]] = (d[t]-d.s_L3)/d.a_deg
# 잡음만 있을 때의 헤딩 퍼짐: s_L3 +- sd를 같은 곡선에서 되읽은 폭(나눗셈 없음)
for nm, sd in (('own', d.sd), ('const', pd.Series(.09, d.index))): d['spread_'+nm] = [np.mean([abs(nearest(cur[r.station], r.s_L3+z*w, r.psi_deg)[0]) for z in (-1, 1)]) for r, w in zip(d.itertuples(), sd)]
# 최대 기울기 대신 99백분위: 첫 경로 검출 칸이 바뀌는 각에서 곡선에 고립된 계단이 생겨 최댓값이 튄다
am = {s: np.quantile(abs(np.diff(np.r_[c, c[0]]))/.25, .99) for s, c in cur.items()}; assert (d.a_deg.abs() <= 1.1*d.station.map(am)).all(); d['a_rel'] = d.a_deg.abs()/d.station.map(am)
d['r_m'] = np.hypot(d.x_m-5.3586, d.y_m-.0156); d['zone'] = np.where(d.r_m < .8, 'Near', np.where(d.r_m < 2, 'Mid', 'Far')); d['fp_squeeze'] = d.x_m.between(4.1, 6.6)
# 나눗셈 문턱: Train+Val에서 문턱 이상 pose 전체의 |선형-정확| P90이 5도 이하가 되는 가장 작은 a_rel(하한, 0.05 간격). 해가 있는 pose만
tv = d[(d.split != 'test') & (d.n_root_L6 > 0)]; tab = []
for th in np.arange(.05, 1, .05):
    e = (tv.eps_lin_L6-tv.eps_exact_L6).abs()[tv.a_rel >= th]; tab.append(dict(a_rel_min=round(th, 2), n=len(e), median_abs_diff_deg=e.median(), p90=e.quantile(.9)))
tab = pd.DataFrame(tab); tab['band_median'] = [(tv.eps_lin_L6-tv.eps_exact_L6).abs()[tv.a_rel.between(t, t+.05)].median() for t in tab.a_rel_min]; tab['chosen'] = tab.a_rel_min == tab.a_rel_min[tab.p90 <= 5].min(); tab.to_csv(out/'threshold_trainval.csv', index=False); print(tab.round(2).to_string())
d.drop(columns='chk').to_csv(out/'poses.csv', index=False); pd.DataFrame(cur, index=G).rename_axis('psi_deg').to_csv(out/'l3_curves.csv'); T.to_csv(out/'txn_s.csv', index=False)
tr = d[d.split != 'test']; print(tr.groupby('station').agg(dx=('dx_m', 'first'), amax=('a_deg', lambda v: v.abs().max()), fp=('fp_max_dbm', 'median'), sd=('sd', 'median'), noroot=('n_root_L6', lambda v: (v == 0).mean())).sort_values('dx').round(3).to_string())
