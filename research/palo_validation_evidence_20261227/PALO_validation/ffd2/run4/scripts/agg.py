"""③ 집계: 조건 x 분할 x G1-G6, 격차, 감소량, 교체 대조. -> out/gates.csv, gaps.csv, mixes.csv, tables.md"""
import os; os.environ.setdefault('PALO_COND', 'H')
from evalg import *
RUN = V/'ffd2/run4'; ALL_ = 'ADFHIY'; NM = lambda c: c.replace('X', 'A′').replace('Y', 'A″'); SRC_ = lambda c: V/'ffd2'/('run1' if c[0] in 'ABC' else 'run2' if c[0] in 'DE' else 'run3' if c[0] in 'FGX' else 'run4')/c; H_ = ['Loop', 'Zigzag', 'B']; CS = [c+s for s in ('', '_mc') for c in 'ABCDEFGXHIY']; W = []; M = []; GP = []; md = []; P5 = {}
rng = np.random.default_rng(SEED); BI = rng.integers(0, 20, (2000, 20)); f = lambda v, n=2: '없음' if not np.isfinite(v) else f'{v:.{n}f}'
for c in CS:
    d = pd.read_csv(SRC_(c)/'out/holdout_G1_G4.csv').query("sens==0 and cap=='train'").set_index('held'); g5 = pd.read_csv(SRC_(c)/'out/holdout_G5.csv').set_index(['held', 'arm', 'mix']); g6 = pd.read_csv(SRC_(c)/'out/holdout_G6.csv').query("sens==0 and cap=='train'").set_index('held'); P5[c] = pd.read_csv(SRC_(c)/'out/holdout_G5_per_set.csv'); assert len(P5[c]) == 246 and P5[c].L.notna().all() and P5[c].groupby(['held', 'arm', 'mix']).size().isin([1, 20]).all()
    for h in H_:
        r = dict(cond=c, held=h, **{k: d.loc[h, k] for k in LIM}); r |= {g: all(ok(k, d.loc[h, k]) for k in LIM if k[:2] == g) for g in ('G1', 'G2', 'G3', 'G4')}; r |= {f'G5_{a}': g5.loc[(h, a, 'syn'), 'result'] == 'PASS' for a in ('H1', 'H2')}; r['G5'] = r['G5_H1'] and r['G5_H2']; r['G6'] = bool((g6.loc[h, ['s_out', 'sum_nonpos', 'zero_fill', 'lost_with_power']] == 0).all()); W.append(r)
    for (h, a, m), t in g5.iterrows(): M.append(dict(cond=c, held=h, arm=a, mix=m, real=t.real, syn=t.syn_med, gap=abs(t['diff']), tol=t.tol, sets_ok=t.sets_ok, n=t.n, result=t.result))
W, M = pd.DataFrame(W), pd.DataFrame(M); W.to_csv(RUN/'out/gates.csv', index=False, float_format='%.6g'); M.to_csv(RUN/'out/mixes.csv', index=False, float_format='%.6g'); m = M.set_index(['cond', 'held', 'arm', 'mix']); p = {c: P5[c].set_index(['held', 'arm', 'mix', 'set']).L for c in CS}
for sfx in ('', '_mc'):
    for a, b, nme in (('F', 'H', 'H-F'), ('A', 'H', 'H-A'), ('Y', 'H', 'H-Y'), ('H', 'I', 'I-H'), ('X', 'Y', 'Y-X')):
        for h in H_:
            for arm in ('H1', 'H2'):
                x, y = (p[c+sfx].loc[h, arm, 'syn'].sort_index().values for c in (a, b)); q = y-x; bs = np.median(q[BI], 1); ga, gb = m.loc[(a+sfx, h, arm, 'syn'), 'gap'], m.loc[(b+sfx, h, arm, 'syn'), 'gap']; GP.append(dict(misscal=bool(sfx), contrast=nme, held=h, arm=arm, gap_from=ga, gap_to=gb, reduction=ga-gb, tol=m.loc[(a+sfx, h, arm, 'syn'), 'tol'], paired_dL_med=np.median(q), dL_lo=np.percentile(bs, 2.5), dL_hi=np.percentile(bs, 97.5)))
GP = pd.DataFrame(GP); GP.to_csv(RUN/'out/gaps.csv', index=False, float_format='%.6g'); pf = lambda b: 'PASS' if b else '**FAIL**'
for sfx, tt in (('', '판정'), ('_mc', '누락 보정 대조 (판정 아님)')):
    md += [f'### {tt}', '', '| 조건 | 남긴 경로 | G1 표준편차 비 / KS | G2 1/e 비 | G3 누락률 차 %p / 길이 비 | G4 평균 차 cm / 표준편차 비 / 1/e 비 | G5 H1 | G5 H2 | G6 |', '|'+'---|'*9]
    for r in W[W.cond.isin([c+sfx for c in 'HIY'])].itertuples():
        h1, h2 = (m.loc[(r.cond, r.held, a, 'syn')] for a in ('H1', 'H2')); md.append(f'| {NM(r.cond)} | {r.held} | {r.G1_sd_ratio:.2f} / {r.G1_ks:.3f} {pf(r.G1)} | {r.G2_tau_ratio:.2f} {pf(r.G2)} | {100*r.G3_miss_diff:+.1f} / {r.G3_run_ratio:.2f} {pf(r.G3)} | {100*r.G4_mean_diff:+.1f} / {r.G4_sd_ratio:.2f} / {r.G4_tau_ratio:.2f} {pf(r.G4)} | {h1.syn:.2f} {pf(r.G5_H1)} | {h2.syn:.2f} {pf(r.G5_H2)} | {pf(r.G6)} |')
    md += ['', '| 경로 · 필터 | 실측 ° | 허용차 ° | 격차 A | 격차 D | 격차 F | 격차 H (주) | 격차 I | 격차 A″ | 감소 F→H | 감소 A→H | 감소 A″→H | 감소 H→I | 감소 A′→A″ |', '|'+'---|'*14]
    for h in H_:
        for a in ('H1', 'H2'):
            g = {c: m.loc[(c+sfx, h, a, 'syn')] for c in ALL_+'X'}; md.append(f"| {h} {a} | {g['A'].real:.2f} | {g['A'].tol:.2f} | "+' | '.join(f'{g[c].gap:.2f}' for c in ALL_)+' | '+' | '.join(f'{g[p].gap-g[q].gap:+.2f}' for p, q in ('FH', 'AH', 'YH', 'HI', 'XY'))+' |')
    md += ['', '벌을 짝지은 헤딩 변화(뒤 조건 − 앞 조건)의 중앙값 [95%], °', '', '| 경로 · 필터 | H−F | H−A | H−A″ | I−H | A″−A′ |', '|'+'---|'*6]
    for h in H_:
        for a in ('H1', 'H2'): md.append(f'| {h} {a} | '+' | '.join(f'{x.paired_dL_med:+.2f} [{x.dL_lo:+.2f}, {x.dL_hi:+.2f}]' for k in ('H-F', 'H-A', 'H-Y', 'I-H', 'Y-X') for x in [GP[(GP.misscal == bool(sfx)) & (GP.contrast == k) & (GP.held == h) & (GP.arm == a)].iloc[0]])+' |')
    md.append('')
md += ['### 교체 대조', '', '| 경로 | 조건 | H2 합성 | H2 거리만 실측 | H2 편파만 실측 | H2 둘 다 실측 | H1 합성 | H1 둘 다 실측 |', '|'+'---|'*8]
for h in H_:
    for c in ALL_: md.append(f'| {h} | {NM(c)} | '+' | '.join(f"{m.loc[(c, h, a, x), 'syn']:.2f} ({'통과' if m.loc[(c, h, a, x), 'result'] == 'PASS' else '실패'})" for a, x in (('H2', 'syn'), ('H2', 'real_range'), ('H2', 'real_s'), ('H2', 'real_all'), ('H1', 'syn'), ('H1', 'real_all')))+' |')
md += ['', '### 조건별 요약', '']
for c in CS:
    w = W[W.cond == c]; md.append(f"- {NM(c)}: G5 통과 칸 {int(w.G5_H1.sum()+w.G5_H2.sum())}/6, 세 분할 모두 통과 "+', '.join(g for g in ('G1', 'G2', 'G3', 'G4', 'G5', 'G6') if w[g].all()))
(RUN/'out/tables.md').write_text('\n'.join(md), encoding='utf-8'); print('\n'.join(md))
