"""항 추가 사다리. 분할마다 맞춤 두 경로에서만 단계를 고른다. 남긴 경로의 값은 기록만 한다."""
from evalg import *
from concurrent.futures import ProcessPoolExecutor
def job(j):
    held, train, kind, lv = j; c = fit(train, lv if kind == 'P' else 5, lv if kind == 'R' else 5); rows = []
    for r in (*train, held):
        d = judge(r, [generate(r, 0, i, c) for i in range(NSET)])[0]; ks_ = [k for k in d if k[:2] in (('G1', 'G2') if kind == 'P' else ('G4',))]; rows.append(dict(held=held, kind=kind, level=lv, route=r, role='held' if r == held else 'train', worst=max(excess(k, d[k]) for k in ks_), **{k: d[k] for k in ks_}))
    return rows
if __name__ == '__main__':
    J = [(h, t, k, l) for h, t in SPLIT for k in 'PR' for l in range(6)]
    with ProcessPoolExecutor(9) as ex: T = pd.DataFrame([r for R in ex.map(job, J) for r in R])
    T.to_csv(G/'out/term_ladder.csv', index=False, float_format='%.5g'); W = T[T.role == 'train'].groupby(['held', 'kind', 'level']).worst.max().unstack(); print(T.round(3).to_string()); print(W.round(3).to_string()); pick = {}
    for (h, k), w in W.iterrows(): p = w[w <= 0]; pick.setdefault(h, {})[k] = int(p.index[0] if len(p) else w.idxmin())
    import json; (G/'out/picked_levels.json').write_text(json.dumps(pick)); print(pick)
