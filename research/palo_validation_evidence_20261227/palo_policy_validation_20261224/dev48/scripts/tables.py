"""out/*.csv -> REPORT_KO.md 의 표. 손으로 옮기지 않는다."""
import pandas as pd
from pipeline import D, FAMS
O = D/'out'; N = dict(fast_and_curve='빠른 회전·곡선', mixed='대각선 혼합', all_equal='8종 동일 가중'); G = [*FAMS, *N]; POL = ['fixed', 'diag', 'turn', 'both', 'turn_other', 'H1', 'H0']; nm = lambda g: N.get(g, g)
def md(h, rows): return '\n'.join(['| '+' | '.join(h)+' |', '|---'+'|---:'*(len(h)-1)+'|']+['| '+' | '.join(map(str, r))+' |' for r in rows])+'\n'
def levels(c):
    t = pd.read_csv(O/f'{c}_policy_levels.csv'); t = t[t.metric == 'grid_heading_rmse_deg'].pivot(index='group', columns='policy', values='mean'); return md(['']+POL, [[nm(g)]+[f'{t.loc[g, p]:.2f}' for p in POL] for g in G])
def gains(c):
    t = pd.read_csv(O/f'{c}_paired_summary.csv'); t = t[t.metric == 'heading_gain_deg'].set_index(['baseline', 'policy', 'group']); R = []
    for g in ['P0F', 'P45F', 'S', 'Z', *N]: R.append([nm(g)]+[f'{q["mean"]:+.3f} [{q.block_min:+.2f}, {q.block_max:+.2f}], {int(q.blocks_positive)}/6, {q.block_sd:.3f}, {q.rep_sd:.3f}' for q in (t.loc[k+(g,)] for k in (('fixed', 'both'), ('fixed', 'turn'), ('turn', 'both')))])
    return md(['', 'fixed−both', 'fixed−turn', 'turn−both'], R)
def guard(c):
    t = pd.read_csv(O/f'{c}_paired_summary.csv').set_index(['policy', 'baseline', 'metric', 'group'])['mean']; return md(['', 'both P95 비', 'turn P95 비', 'both 실패율 %p', 'turn 실패율 %p', 'both 최장 초', 'turn 최장 초'], [[nm(g)]+[f'{t[p, "fixed", m, g]:{f}}' for m, f in (('p95_ratio', '.3f'), ('failure_change_pp', '+.2f'), ('longest_change_s', '+.2f')) for p in ('both', 'turn')] for g in ['P0F', 'P45F', 'S', 'Z', *N]])
def counts(c):
    m = pd.read_csv(O/f'{c}_missing_by_family.csv', index_col=0); d = pd.read_csv(O/f'{c}_DT_cells.csv', index_col=0); n = pd.read_csv(O/f'{c}_counts_policy.csv', index_col=[0, 1]).removed_after_nis; K = [k for k in m if k.startswith('s_')]
    return md(['', '슬롯', '유효 s', *[k[2:] for k in K], 'D0T0', 'D0T1', 'D1T0', 'D1T1', '제외 diag', '제외 turn', '제외 both', '제외 turn_other'], [[f, f'{m.slots[f]:.0f}', f'{m.valid_s[f]:.1f}']+[f'{m[k][f]:.2f}' for k in K]+[f'{d[k][f]:.1f}' for k in d]+[f'{n[f, p]:.1f}' for p in ('diag', 'turn', 'both', 'turn_other')] for f in FAMS])
def ctrl():
    R = []
    for c in ('R1', 'R0'):
        t = pd.read_csv(O/f'{c}_controls_summary.csv').set_index(['kind', 'family'])
        for k in ('inside_both', 'shift_both', 'shift_turn'):
            for f in ('P0F', 'P45F', 'S'): q = t.loc[k, f]; R.append([f'{c} {k} {f}', f'{q["mean"]:+.3f}', f'{q.lo:+.2f}, {q.hi:+.2f}', f'{int(q.blocks_positive)}/6', f'{int(q.favour)}/{int(q.n)}', int(q.max_accept_difference)])
    return md(['', '대조 − 규칙 (°)', '블록 최소, 최대', '양수 블록', '규칙이 나은 이동', '수용 수 최대 차'], R)
def toy():
    t = pd.read_csv(D/'kit/example/toy_dev_aggregate.csv'); t = t[t.metric == 'heading_gain_deg'].set_index(['baseline', 'policy', 'group'])['mean']; a, b = ({k: v for k, v in pd.read_csv(O/f'{c}_paired_summary.csv').query("metric=='heading_gain_deg'").set_index(['baseline', 'policy', 'group'])['mean'].items()} for c in ('R1', 'R0'))
    return md(['', 'R1 fixed−both', 'R1 fixed−turn', 'R0 fixed−both', 'R0 fixed−turn', '간이 fixed−both', '간이 fixed−turn'], [[nm(g)]+[f'{z["fixed", p, g]:+.3f}' for z in (a, b, t) for p in ('both', 'turn')] for g in ['P0F', 'P45F', 'S', 'Z', *N]])
T = dict(LEVEL_R1=levels('R1'), LEVEL_R0=levels('R0'), GAIN_R1=gains('R1'), GAIN_R0=gains('R0'), GUARD=guard('R1'), COUNT=counts('R1'), CTRL=ctrl(), TOY=toy())
s = (D/'scripts/report_template.md').read_text(encoding='utf-8')
for k, v in T.items(): assert s.count('{{'+k+'}}') == 1, k; s = s.replace('{{'+k+'}}', v)
(D/'REPORT_KO.md').write_text(s, encoding='utf-8')
