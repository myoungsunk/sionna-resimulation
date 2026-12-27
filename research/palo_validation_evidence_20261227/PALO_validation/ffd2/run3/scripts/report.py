"""REPORT_KO.md 조립. 표는 out/*.csv 에서 만든다."""
from pathlib import Path
import pandas as pd
R = Path(__file__).resolve().parents[1]; rd = lambda f: pd.read_csv(R/'out'/f); md = lambda h, rows: '\n'.join(['| '+' | '.join(h)+' |', '|'+'---|'*len(h)]+['| '+' | '.join(map(str, r))+' |' for r in rows]); RT = ['Loop', 'Zigzag', 'B']; BK = 'ABDFX'; NM = lambda c: c.replace('X', 'A′')
ROT = md(['조건', '경로', '자세 수', 'flip[앵커 180°, 태그 180°]과 최대차', 'flip[앵커 0°, 태그 180°]과 최대차', 'flip[앵커 180°, 태그 0°]과 최대차', '직접파 대칭 최대차'], [[n, r, int(x.n), f'{x.vs_flip_a180_t180:.1e}', f'{x.vs_flip_a0_t180:.2f}', f'{x.vs_flip_a180_t0:.2f}', f'{x.direct_mirror:.1e}'] for n, k in (('F', 'newF'), ('A′', 'oldF')) for q in [rd(f'rotation_check_{k}.csv').set_index('run')] for r in RT for x in [q.loc[{'Zigzag': 'C2'}.get(r, r)]]])
SYM = md(['검사', '값', '기준', '결과'], [[a, b, c, 'PASS' if d else 'FAIL'] for a, b, c, d in rd('repro.csv').values])
O = rd('resid_routes.csv'); P = O[O.dup == 'dup_removed'].set_index('route'); hd = ['', *[NM(c) for c in BK]]
RMSE = md(['s RMSE (비교 시점 수)', *hd[1:]], [[f'{r} ({int(P.loc[r, "n"])})', *[f'{P.loc[r, "rmse_"+b]:.3f}' for b in BK]] for r in RT])
CI = md(['RMSE 차 [95%]', *RT], [[t, *[f'{P.loc[r, "d"+k]:+.3f} [{P.loc[r, f"d{k}_lo"]:+.3f}, {P.loc[r, f"d{k}_hi"]:+.3f}]' for r in RT]] for t, k in (('F−D (주)', 'FD'), ('F−A (주)', 'FA'), ('F−A′ (FFD 효과)', 'FX'), ('A′−A (방향 효과)', 'XA'))])
RES = md(['지표 (A / D / F / A′)', *RT], [[t, *[' / '.join(f'{P.loc[r, f"{c}_{b}"]:.{n}f}' for b in 'ADFX') for r in RT]] for t, c, n in (('평균 잔차', 'mean', 3), ('MAE', 'mae', 3), ('포트 전력차 오차 RMSE dB', 'dPrmse', 2), ('1/e 시간 s', 'tau', 1), ('30 s 블록 편향의 표준편차', 'blk_sd', 3))])
ZONE = md(['경로', '쪽', '구역', 'n', *[f'RMSE {NM(c)}' for c in BK]], [[z.route, z.side, z.zone, int(z.n), *[f'{getattr(z, "rmse_"+c):.2f}' for c in BK]] for z in rd('resid_zones.csv').itertuples()])
W = rd('gates.csv').set_index(['cond', 'held']); SIX = '\n'.join(f'| {NM(c)} | '+' | '.join('PASS' if v else 'FAIL' for v in s)+f' | {sum(s)}/6 |' for c in 'ABCDEFGX' for s in [[bool(W.loc[(c, h), f'G5_{a}']) for h in RT for a in ('H1', 'H2')]])
g = pd.concat([rd('g7_ambiguous.csv'), pd.read_csv(R.parent/'run2/out/g7_ambiguous.csv').query("cond in ['B', 'D']")]); U = g.set_index(['operation', 'model', 'cond', 'route']).ambiguous_pct; assert U.index.is_unique
G7 = md(['회전', '모델', '조건', *RT, '전체'], [[on, mn, {'F': 'F = G', 'D': 'D = E'}.get(c, NM(c)), *[f'{U[(o, m, c, r)]:.1f}' for r in (*RT, '전체')]] for o, on in (('fixed_position', '제자리'), ('joint_rotation', '앵커 중심 공동')) for m, mn in (('direct', '직접파'), ('rt', 'RT 첫 경로')) for c in BK])
t = (R/'scripts/report_body.md').read_text(encoding='utf-8')
for k, v in dict(ROT=ROT, SYM=SYM, RMSE=RMSE, CI=CI, RES=RES, ZONE=ZONE, SIX=SIX, G7=G7, G=(R/'out/tables.md').read_text(encoding='utf-8').replace('### ', '#### '), STEPS=(R/'log/steps.txt').read_text(encoding='utf-8').strip()).items(): assert t.count(f'@@{k}@@') == 1, k; t = t.replace(f'@@{k}@@', v)
(R/'REPORT_KO.md').write_text(t, encoding='utf-8', newline='\n')
