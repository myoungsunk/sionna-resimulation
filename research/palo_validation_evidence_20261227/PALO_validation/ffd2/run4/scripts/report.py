"""REPORT_KO.md 조립. 표는 out/*.csv 에서 만든다."""
from pathlib import Path
import pandas as pd
R = Path(__file__).resolve().parents[1]; rd = lambda f: pd.read_csv(R/'out'/f); md = lambda h, rows: '\n'.join(['| '+' | '.join(h)+' |', '|'+'---|'*len(h)]+['| '+' | '.join(map(str, r))+' |' for r in rows]); RT = ['Loop', 'Zigzag', 'B']; BK = 'ADFHXY'; NM = lambda c: c.replace('X', 'A′').replace('Y', 'A″')
RN = lambda r: {'C2': 'Zigzag'}.get(r, r); BN = dict(new='새것', old='기존'); so = lambda d: d.assign(o=d.run.map({'Loop': 0, 'C2': 1, 'B': 2}), b=d.bank.map({'new': 0, 'old': 1})).sort_values(['b', 'o']).itertuples()
CHK = md(['FFD', '경로', '자세 수', '바꾼 뒤(H, A″)와 최대차', '바꾸기 전(F, A′)과 최대차', '태그만 바꾸면 −s인지, 최대차', 'H−F (A″−A′) 최대차'], [[BN[x.bank], RN(x.run), x.n, f'{x.H_vs_named:.1e}', f'{x.F_vs_named:.1e}', f'{x.tag_swap_antisym:.1e}', f'{x.H_vs_F_max:.2f}'] for x in so(rd('port_check.csv'))])
SIGN = md(['FFD', '경로', '상관 (전, 후)', '평균 s 전', '평균 s 후', '부호가 같은 비율', 's 차이 RMS'], [[f'{BN[x.bank]} ({"F, H" if x.bank == "new" else "A′, A″"})', RN(x.run), f'{x.corr:+.3f}', f'{x.mean_F:+.3f}', f'{x.mean_H:+.3f}', f'{100*x.same_sign:.0f}%', f'{x.rms_diff:.3f}'] for x in so(rd('port_sign.csv'))])
_c = rd('port_combos.csv').set_index(['bank', 'anchor_tx', 'logA', 'route']); COMBO = md(['앵커 송신', '태그 A / B', '뜻', *[f'{BN[b]} {r}' for b in ('new', 'old') for r in RT]], [[f'{tx:+d}', f'{a:+d} / {-a:+d}', w, *[f'{_c.loc[(b, tx, a, r), "rmse"]:.3f} ({_c.loc[(b, tx, a, r), "corr_meas"]:+.2f})' for b in ('new', 'old') for r in RT]] for tx, a, w in ((45, -45, '바꾸기 전 (F, A′)'), (45, 45, '태그만 바꿈'), (-45, -45, '앵커만 바꿈'), (-45, 45, '둘 다 바꿈 (H, A″)'))])+'\n\n괄호는 실측 s와의 상관이다.'
SYM = md(['검사', '값', '기준', '결과'], [[a, b, c, 'PASS' if d else 'FAIL'] for a, b, c, d in rd('repro.csv').values])
O = rd('resid_routes.csv'); P = O[O.dup == 'dup_removed'].set_index('route'); hd = ['', *[NM(c) for c in BK]]
RMSE = md(['s RMSE (비교 시점 수)', *hd[1:]], [[f'{r} ({int(P.loc[r, "n"])})', *[f'{P.loc[r, "rmse_"+b]:.3f}' for b in BK]] for r in RT])
CI = md(['RMSE 차 [95%]', *RT], [[t, *[f'{P.loc[r, "d"+k]:+.3f} [{P.loc[r, f"d{k}_lo"]:+.3f}, {P.loc[r, f"d{k}_hi"]:+.3f}]' for r in RT]] for t, k in (('H−F (주, 새 FFD의 포트 효과)', 'HF'), ('H−A (주)', 'HA'), ('H−A″ (주, FFD 효과)', 'HY'), ('A″−A′ (기존 FFD의 포트 효과)', 'YX'))])
RES = md(['지표 (A / F / H / A″)', *RT], [[t, *[' / '.join(f'{P.loc[r, f"{c}_{b}"]:.{n}f}' for b in 'AFHY') for r in RT]] for t, c, n in (('평균 잔차', 'mean', 3), ('MAE', 'mae', 3), ('포트 전력차 오차 RMSE dB', 'dPrmse', 2), ('1/e 시간 s', 'tau', 1), ('30 s 블록 편향의 표준편차', 'blk_sd', 3))])
ZONE = md(['경로', '쪽', '구역', 'n', *[f'RMSE {NM(c)}' for c in BK]], [[z.route, z.side, z.zone, int(z.n), *[f'{getattr(z, "rmse_"+c):.2f}' for c in BK]] for z in rd('resid_zones.csv').itertuples()])
W = rd('gates.csv').set_index(['cond', 'held']); SIX = '\n'.join(f'| {NM(c)} | '+' | '.join('PASS' if v else 'FAIL' for v in s)+f' | {sum(s)}/6 |' for c in 'ABCDEFGXHIY' for s in [[bool(W.loc[(c, h), f'G5_{a}']) for h in RT for a in ('H1', 'H2')]])
g = pd.concat([rd('g7_ambiguous.csv'), pd.read_csv(R.parent/'run3/out/g7_ambiguous.csv').query("cond in ['F', 'X']")]); U = g.set_index(['operation', 'model', 'cond', 'route']).ambiguous_pct; assert U.index.is_unique
G7 = md(['회전', '모델', '조건', *RT, '전체'], [[on, mn, {'F': 'F = G', 'H': 'H = I'}.get(c, NM(c)), *[f'{U[(o, m, c, r)]:.1f}' for r in (*RT, '전체')]] for o, on in (('fixed_position', '제자리'), ('joint_rotation', '앵커 중심 공동')) for m, mn in (('direct', '직접파'), ('rt', 'RT 첫 경로')) for c in 'AFHXY'])
t = (R/'scripts/report_body.md').read_text(encoding='utf-8')
for k, v in dict(CHK=CHK, SIGN=SIGN, COMBO=COMBO, SYM=SYM, RMSE=RMSE, CI=CI, RES=RES, ZONE=ZONE, SIX=SIX, G7=G7, G=(R/'out/tables.md').read_text(encoding='utf-8').replace('### ', '#### '), STEPS=(R/'log/steps.txt').read_text(encoding='utf-8').strip()).items(): assert t.count(f'@@{k}@@') == 1, k; t = t.replace(f'@@{k}@@', v)
(R/'REPORT_KO.md').write_text(t, encoding='utf-8', newline='\n')
