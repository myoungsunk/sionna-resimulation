"""사후 진단: 실측 거리 + 잡음 없는 RT s(실측 s 가 있는 시점만)를 원본 H2(M0)에 넣는다. 180도 방향 조합 포함. -> out/posthoc_clean.csv"""
import bank, sys, os
sys.path.insert(0, str(bank.V/'stage3/scripts'))
from common import *
from concurrent.futures import ProcessPoolExecutor
def one(j):
    k, r, a, b = j; _, _, c = observations(r); z = np.load(bank.CACHE[k]/f"flip_{'loop' if r == 'Loop' else 'bz'}.npz"); i = {f: q for q, f in enumerate(z['trace_file'])}; s = np.array([z['S'][i[f], a, b] if f else np.nan for f in c.trace_file]); m = inputs(r)['X'][:, 1]; s = np.where(np.isfinite(m), s, np.nan)
    x, y, p = truth(r, c.t.values); w = (c.in_window & c.s_meas_finite & c.rt).values; h = station(M4, 0)(x[w], y[w], p[w])[0]; L = run(r, 'H2', s, station(M4, 0))['rmse']
    return dict(bank=k, route=r, anchor_turn=180*a, tag_turn=180*b, H2_med=np.median(L), rms_pred_minus_M0=np.sqrt(np.mean((s[w]-h)**2)), rms_meas_minus_M0=np.sqrt(np.mean((m[w]-h)**2)))
if __name__ == '__main__':
    with ProcessPoolExecutor(12) as ex: T = pd.DataFrame(ex.map(one, [(k, r, a, b) for k in ('old', 'new') for r in ROUTES for a in (0, 1) for b in (0, 1)]))
    T.to_csv(bank.RUN/'out/posthoc_clean.csv', index=False, float_format='%.5g'); print(T.pivot(index=['bank', 'anchor_turn', 'tag_turn'], columns='route', values=['H2_med', 'rms_pred_minus_M0', 'rms_meas_minus_M0']).round(2).to_string())
