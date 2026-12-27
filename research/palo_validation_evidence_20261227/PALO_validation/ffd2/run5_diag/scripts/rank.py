"""순위와 등록한 읽는 법. -> out/rank_{new,old}.csv, out/tables.md"""
from pathlib import Path
import pandas as pd
R = Path(__file__).resolve().parents[1]; D = pd.read_csv(R/'out/frame_variants.csv'); K = ['tag_rot', 'tag_mirror', 'anchor_rot', 'anchor_mirror']; RT = ['Loop', 'Zigzag', 'B']; md = []; W = {}
nm = lambda a, m: f'{a}°'+(' + 거울상' if m else '')
for b, t in (('new', '새 FFD (H 설정)'), ('old', '기존 FFD (A″ 설정)')):
    q = D[D.bank == b]; r = q.pivot(index=K, columns='route', values='rmse')[RT]; c = q.pivot(index=K, columns='route', values='corr')[RT].add_prefix('corr_'); assert len(r) == 64; r['mean'] = r[RT].mean(axis=1); w = r.join(c); w['rank'] = w['mean'].rank(method='min').astype(int)
    for x in RT: w['rank_'+x] = w[x].rank(method='min').astype(int); w['d_'+x] = w[x]-w.loc[(0, 0, 0, 0), x]
    w = w.sort_values('mean'); W[b] = w; w.reset_index().to_csv(R/f'out/rank_{b}.csv', index=False, float_format='%.5g')
    md += [f'### {t}', '', '| 순위 | 태그 변형 | 앵커 변형 | 평균 RMSE | Loop | Zigzag | B | 경로별 순위 (Loop / Zigzag / B) |', '|'+'---|'*8]
    for i, x in list(w.iterrows())[:5]+([(i, x) for i, x in w.iterrows() if i == (0, 0, 0, 0)] if w.loc[(0, 0, 0, 0), 'rank'] > 5 else []): e = i == (0, 0, 0, 0); md.append(f"| {int(x['rank'])}{' (항등)' if e else ''} | {nm(*i[:2])} | {nm(*i[2:])} | {x['mean']:.3f} | "+' | '.join(f"{x[y]:.3f} ({x['corr_'+y]:+.2f})" for y in RT)+f" | {int(x.rank_Loop)} / {int(x.rank_Zigzag)} / {int(x.rank_B)} |")
    md.append('')
n, o = W['new'], W['old']; dn = n[['d_'+x for x in RT]]; do = o.loc[n.index, ['d_'+x for x in RT]]; g = (dn <= -.03).all(axis=1); a = g & (do < .03).all(axis=1); a2 = g & (do.mean(axis=1) < .03)
print('새 FFD 세 경로 모두 0.03 이상 감소:', int(g.sum()), '| 그 가운데 기존 FFD 경로별 조건 통과:', int(a.sum()), '| 평균 조건 통과:', int(a2.sum()))
md += ['### 새 FFD에서 세 경로 모두 0.03 이상 준 조합', '', '| 태그 변형 | 앵커 변형 | 새 FFD ΔRMSE (Loop / Zigzag / B) | 기존 FFD ΔRMSE (Loop / Zigzag / B) | 조건 통과 |', '|'+'---|'*5]+[f"| {nm(*i[:2])} | {nm(*i[2:])} | "+' / '.join(f'{v:+.3f}' for v in dn.loc[i])+' | '+' / '.join(f'{v:+.3f}' for v in do.loc[i])+f" | {'예' if a[i] else '아니오'} |" for i in n.index[g]]
(R/'out/tables.md').write_text('\n'.join(md), encoding='utf-8'); print('\n'.join(md)); print(n[RT+['mean']].head(16).round(3).to_string()); print(o[RT+['mean']].head(16).round(3).to_string())
