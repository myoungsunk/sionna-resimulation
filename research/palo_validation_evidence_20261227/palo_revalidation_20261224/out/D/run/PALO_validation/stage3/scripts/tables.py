"""CSV -> 보고서에 넣을 마크다운 표 (out/tables.md)."""
from common import *
S = pd.read_csv(OUT/'summary_f2.csv'); C = pd.read_csv(OUT/'verdict_by_route.csv').set_index(['route', 'model', 'noise', 'tag']); O = pd.read_csv(OUT/'verdict_overall.csv', header=[0, 1], index_col=0); H = S[S.arm.eq('H2') & S.model.ne('M0')].set_index(['route', 'model', 'noise', 'tag'])
o = []; tg = lambda t: '0°' if t == 0 else f'{t:+g}°'.replace('-', '−'); n2 = lambda v, f='+.2f': format(v, f).replace('-', '−')
def tab(h, rows): o.append('| '+' | '.join(h)+' |\n|'+'---|'*len(h)); o.extend('| '+' | '.join(map(str, r))+' |' for r in rows); o.append('')
o.append('### 종합 표시\n'); tab(['γ', 'Ma·N1', 'Ma·N2', 'Mb·N1', 'Mb·N2'], [(tg(t), *(O.loc[t, k] for k in (('Ma', 'N1'), ('Ma', 'N2'), ('Mb', 'N1'), ('Mb', 'N2')))) for t in TAGS[1:]])
SH = {'개선': '**개선**', '손실': '**손실**', '구별 안 됨': '–', '구별 안 됨(보조 악화)': '– (보조 악화)'}
for m in ('Ma', 'Mb'):
    for n in ('N1', 'N2'):
        o.append(f'### {m} · {n}: L(°), D(°) [95% 구간], 판정\n'); tab(['γ']+ROUTES, [(tg(t), *(f'{H.loc[(r, m, n, t)].L:.2f}'+('' if t == 0 else (lambda x: f' / {n2(x.D)} [{n2(x.lo)}, {n2(x.hi)}] {SH[x.verdict]}')(C.loc[(r, m, n, t)])) for r in ROUTES)) for t in TAGS])
        o.append(f'{m} · {n} 보조: 위치 P95 m / 작업점 P95 m / 2σ 이탈 % / NEES / 최장 연속 실패 s / 초기 60초 손실 °\n'); tab(['γ']+ROUTES, [(tg(t), *((lambda x: f'{x.pos_p95:.2f} / {x.work_p95:.2f} / {100*x.out2sig:.0f} / {x.nees:.1f} / {x.fail_longest_s:.0f} / {x.L60:.1f}')(H.loc[(r, m, n, t)]) for r in ROUTES)) for t in TAGS])
Bs = [f'bias_{z}_{s}' for z in ('near', 'mid', 'far') for s in 'LR']; o.append('### 구역·좌우별 부호 있는 헤딩 오차 평균(°), 대표 각도: near 왼/오 · mid 왼/오 · far 왼/오\n')
for m in ('Ma', 'Mb'):
    for n in ('N1', 'N2'): o.append(f'{m} · {n}\n'); tab(['γ']+ROUTES, [(tg(t), *(' · '.join('/'.join('없음' if np.isnan(v) else n2(v, '+.1f') for v in H.loc[(r, m, n, t), Bs].values[i:i+2]) for i in (0, 2, 4)) for r in ROUTES)) for t in (0, 22.5, 45, -22.5, -45)])
F = OUT/'summary_f4.csv'
if F.exists():
    f = pd.read_csv(F); f['mag'] = f.rot.abs(); f['id'] = np.where(f.arm == 'H2', 'H', f.arm)
    for m in ('Ma', 'Mb'):
        for n in ('N1', 'N2'):
            o.append(f'### F4 {m} · {n}: 회복률 % / 회복 시간 중앙값 s / 실패 지속시간 s (±δ 평균)\n'); rows = []
            for a, t in [('H0', 0), ('H1', 0)]+[('H2', t) for t in TAGS]:
                q = f[(f.arm == a) & (f.tag == t) & (f.mag < 180) & ((a != 'H2') | (f.model.eq(m) & f.noise.eq(n)))]; g = q.groupby(['route', 'mag'])[['recovered_pct', 't_rec_med', 'fail_total_s']].mean()
                rows.append((a if a != 'H2' else tg(t), *(' · '.join((lambda x: f'{x.recovered_pct:.0f}/'+('–' if np.isnan(x.t_rec_med) else f'{x.t_rec_med:.0f}')+f'/{x.fail_total_s:.0f}')(g.loc[(r, d)]) for d in (5, 15, 30)) for r in ROUTES)))
            tab(['']+[f'{r} 5° · 15° · 30°' for r in ROUTES], rows)
F = OUT/'summary_f5.csv'
if F.exists():
    f = pd.read_csv(F); f['mag'] = f.zeta.abs(); w = f.groupby(['model', 'noise', 'tag', 'route', 'mag']).dL.max()
    for m in ('Ma', 'Mb'):
        for n in ('N1', 'N2'): o.append(f'### F5 {m} · {n}: 손실 증가량(°), ±ζ 중 나쁜 쪽, ζ = 0.5° · 1° · 2°\n'); tab(['γ']+ROUTES, [(tg(t), *(' · '.join(n2(w[m, n, t, r, z]) for z in (.5, 1, 2)) for r in ROUTES)) for t in TAGS])
(OUT/'tables.md').write_text('\n'.join(o), encoding='utf-8'); print('ok', len(o))
