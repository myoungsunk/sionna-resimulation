"""사후: 누락 절편을 맞춤 경로에서 다시 맞춘 변형의 G3. 판정에 쓰지 않는다. 인자 없음."""
from evalg import *
import json
from concurrent.futures import ProcessPoolExecutor
P_ = json.loads((G/'out/picked_levels.json').read_text())
def f(h):
    c = calibrate_miss(fit(dict(SPLIT)[h], P_[h]['P'], P_[h]['R'])); o = []
    for sens in (-3., 0., 3.): d = judge(h, [generate(h, 0, i, c, dict(sens=sens, cap='train')) for i in range(NSET)])[0]; o.append(dict(held=h, sens=sens, shift=c['miss_shift'], **{k: d[k] for k in ('G1_sd_ratio', 'G1_ks', 'G3_miss_diff', 'G3_run_ratio')}))
    return o
if __name__ == '__main__':
    with ProcessPoolExecutor(3) as ex: T = pd.DataFrame([r for o in ex.map(f, [h for h, _ in SPLIT]) for r in o])
    T.to_csv(G/'out/posthoc_miss.csv', index=False, float_format='%.5g'); print(T.round(3).to_string())
