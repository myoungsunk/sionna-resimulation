"""REPORT_KO.md 조립. 표는 out/*.csv 에서 만든다."""
from pathlib import Path
import pandas as pd
R = Path(__file__).resolve().parents[1]; rd = lambda f: pd.read_csv(R/'out'/f); md = lambda h, rows: '\n'.join(['| '+' | '.join(h)+' |', '|'+'---|'*len(h)]+['| '+' | '.join(map(str, r))+' |' for r in rows]); RT = ['Loop', 'Zigzag', 'B']; BK = ('old', 'new', 'd180')
q = rd('rotation_check.csv').set_index('run'); ROT = md(['경로', '자세 수', 'D − flip[앵커 0°, 태그 180°] 최대차', 'D − B의 RMS', 'D − flip[앵커 180°, 태그 0°] 최대차'], [[r, int(x.n), f'{x.iloc[1]:.1e}', f'{x.iloc[2]:.3f}', f'{x.iloc[3]:.2f}'] for r in RT for x in [q.loc[{'Zigzag': 'C2'}.get(r, r)]]])
SYM = md(['검사', '값', '기준', '결과'], [[a, b, c, 'PASS' if d else 'FAIL'] for a, b, c, d in rd('repro.csv').values])
O = rd('resid_routes.csv'); P = O[O.dup == 'dup_removed'].set_index('route'); t3 = lambda c, n=3: [' / '.join(f'{P.loc[r, f"{c}_{b}"]:.{n}f}' for b in BK) for r in RT]; ci = lambda k: [f'{P.loc[r, "dD"+k]:+.3f} [{P.loc[r, f"dD{k}_lo"]:+.3f}, {P.loc[r, f"dD{k}_hi"]:+.3f}]' for r in RT]
RES = md(['지표 (A / B / D)', *RT], [['비교 시점 수', *[int(P.loc[r, 'n']) for r in RT]], ['**RMSE**', *t3('rmse')], ['RMSE 차 D−B [95%]', *ci('B')], ['RMSE 차 D−A [95%]', *ci('A')], ['평균 잔차', *t3('mean')], ['MAE', *t3('mae')], ['포트 전력차 오차 RMSE dB', *t3('dPrmse', 2)], ['1/e 시간 s', *t3('tau', 1)], ['30 s 블록 편향의 표준편차', *t3('blk_sd')]])
ZONE = md(['경로', '쪽', '구역', 'n', 'RMSE A / B / D', '평균 잔차 A / B / D'], [[z.route, z.side, z.zone, int(z.n), f'{z.rmse_old:.2f} / {z.rmse_new:.2f} / {z.rmse_d180:.2f}', f'{z.mean_old:+.2f} / {z.mean_new:+.2f} / {z.mean_d180:+.2f}'] for z in rd('resid_zones.csv').itertuples()])
W = rd('gates.csv').set_index(['cond', 'held']); SIX = '\n'.join(f'| {c} | '+' | '.join('PASS' if v else 'FAIL' for v in s)+f' | {sum(s)}/6 |' for c in 'ABCDE' for s in [[bool(W.loc[(c, h), f'G5_{a}']) for h in RT for a in ('H1', 'H2')]])
U = rd('g7_ambiguous.csv').set_index(['operation', 'model', 'cond', 'route']).ambiguous_pct; G7 = md(['회전', '모델', '조건', *RT, '전체'], [[on, mn, cn, *[f'{U[(o, m, c, r)]:.1f}' for r in (*RT, '전체')]] for o, on in (('fixed_position', '제자리'), ('joint_rotation', '앵커 중심 공동')) for m, mn in (('direct', '직접파'), ('rt', 'RT 첫 경로')) for c, cn in (('A', 'A'), ('B', 'B'), ('D', 'D = E'))])
t = (R/'scripts/report_body.md').read_text(encoding='utf-8')
for k, v in dict(ROT=ROT, SYM=SYM, RES=RES, ZONE=ZONE, SIX=SIX, G7=G7, G=(R/'out/tables.md').read_text(encoding='utf-8').replace('### ', '#### '), STEPS=(R/'log/steps.txt').read_text(encoding='utf-8').strip()).items(): assert t.count(f'@@{k}@@') == 1, k; t = t.replace(f'@@{k}@@', v)
(R/'REPORT_KO.md').write_text(t, encoding='utf-8', newline='\n')
