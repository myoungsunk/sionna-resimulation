"""생성기 자체 점검: 재현성, 장착각 짝맞춤, 물리 범위, 전력 0 채움 없음, 각도별 요약."""
from evalg import *
c = fit(('Loop', 'B'), 4, 2); rows = []
for r in ROUTES:
    a = generate(r, 0, 3, c); assert a.equals(generate(r, 0, 3, c)); assert not a.equals(generate(r, 0, 4, c))
    for g in TAGS:
        o = generate(r, g, 3, c); fin = o.s.notna(); assert (o.s[fin].abs() <= 1).all() and o.loc[o.missing_code != '', ['pA_dbm', 'pB_dbm', 's']].isna().all().all() and o.loc[o.missing_code.isin(['LINK', 'RX_TIMEOUT_A', 'RX_TIMEOUT_B', 'BELOW_SENSITIVITY']), 'range_m'].isna().all()
        P = o.loc[fin]; assert np.allclose(P.s, np.tanh(np.log(10)/20*(P.pA_dbm-P.pB_dbm)))      # s 는 dB 차의 tanh 와 같아야 한다
        rows.append(dict(route=r, gamma=g, miss_pct=100*o.s.isna().mean(), below_pct=100*(o.missing_code == 'BELOW_SENSITIVITY').mean(), sat_pct=100*(o.sat_A | o.sat_B).mean(), range_err_m=(o.range_m-slots(r).L).mean(), s_sd=o.s.std(), pA_med=o.pA_dbm.median(), pB_med=o.pB_dbm.median()))
T = pd.DataFrame(rows); T.to_csv(G/'out/angle_summary.csv', index=False, float_format='%.5g'); print(T.pivot(index='gamma', columns='route', values=['miss_pct', 'sat_pct', 'range_err_m', 's_sd']).round(3).to_string()); print('PASS')
