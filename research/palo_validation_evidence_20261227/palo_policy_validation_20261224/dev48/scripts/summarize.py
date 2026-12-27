"""점수 -> 보고 표. 집계 순서: 초기값 짝 차이 중앙값(paired.csv) -> 20벌 평균 -> 경로종 동일 가중 -> 블록 평균. report.py 출력과 대조한다.
python -B summarize.py R1 [R0]"""
import json, sys
import numpy as np, pandas as pd
from pipeline import D, FAMS, JOBS, GEN, tag, seed, W
O = D/'out'; POL = ['fixed', 'diag', 'turn', 'both', 'turn_other', 'H1', 'H0']; G = {f: [f] for f in FAMS} | dict(fast_and_curve=['P0F', 'P45F', 'S'], mixed=['Z', 'D'], all_equal=list(FAMS))
MET = dict(heading_gain_deg='gain', p95_ratio='p95_ratio', failure_change_pp='fail', longest_change_s='longest'); CN = ['s_attempt', 'nis_reject', 'policy_condition', 'removed_after_nis', 's_accept']; RM = ['grid_heading_rmse_deg', 'grid_position_p95_m', 'grid_bad_pct', 'grid_longest_s']
def spread(q, keys, vals):
    """q: block, family, rep + vals. 군별 블록 값과 벌 값."""
    out, blk = [], []
    for g, fs in G.items():
        k = q[q.family.isin(fs)]; b = k.groupby(keys+['block', 'family'])[vals].mean().groupby(keys+['block']).mean(); r = k.groupby(keys+['rep', 'family'])[vals].mean().groupby(keys+['rep']).mean(); blk.append(b.reset_index().assign(group=g))
        for v in vals:
            a, c = b[v].groupby(keys), r[v].groupby(keys); out.append(pd.DataFrame(dict(mean=a.mean(), block_min=a.min(), block_max=a.max(), blocks_positive=a.apply(lambda x: int((x > 0).sum())), block_sd=a.std(ddof=1), rep_sd=c.std(ddof=1), rep_min=c.min(), rep_max=c.max(), reps_positive=c.apply(lambda x: int((x > 0).sum())))).reset_index().assign(group=g, metric=v))
    return pd.concat(out), pd.concat(blk)
def main(c):
    pr, bs, ce, ct, mi, qa = [], [], [], [], [], []
    for b, f, r in JOBS:
        t = tag(b, f); s = D/f'scores/{c}/{t}/r{r:02d}'; m = dict(block=b, family=f, rep=r); pr.append(pd.read_csv(s/'paired.csv').assign(**m)); x = pd.read_csv(s/'by_seed.csv'); x = x[x.policy.isin(POL)]; assert len(x) == 140; bs.append(x.assign(**m)); ce.append(pd.read_csv(s/'fixed_cells.csv').assign(**m))
        if (s/'controls.csv').exists(): z = pd.read_csv(s/'controls.csv').merge(pd.read_csv(s/'offsets.csv'), on='control'); ct.append(z.assign(kind=z.control.str[:-4], **m))
        o = pd.read_csv(D/f'obs/{c}/{t}_r{r:02d}.csv'); v = o.missing_code.fillna('').value_counts().to_dict(); w = o.range_code.fillna('').value_counts().to_dict(); j = json.loads((D/f'new/{c}/{t}/r{r:02d}/bridge.json').read_text()); q = json.loads((s/'qa.json').read_text()); assert not q['review'], (t, r, q['review'])
        mi.append(dict(**m, slots=len(o), valid_s=int(o.s.notna().sum()), valid_range=int(o.range_m.notna().sum()), rt_filled=int(o.rt_filled.sum()), **{f's_{k}': n for k, n in v.items() if k}, **{f'range_{k}': n for k, n in w.items() if k})); qa.append(dict(**m, n_filled=j['n_filled'], max_dt_s=j['max_dt_s'], max_s_diff=j['max_s_diff'], **{k: q['meta'][k] for k in ('grid_n', 'grid_gt_excluded', 'grid_stale', 'gyro_windows_empty', 'finite_s', 'turn_pool')}))
    P, S, C, M, Q = pd.concat(pr), pd.concat(bs), pd.concat(ce), pd.DataFrame(mi).fillna(0), pd.DataFrame(qa); T = pd.concat(ct)
    assert len(P) == 960*7 and (S.s_attempt == S.nis_reject+S.removed_after_nis+S.s_accept).all(); H = S[~S.policy.isin(['H0', 'H1'])]; assert (H.groupby(['block', 'family', 'rep']).s_attempt.nunique() == 1).all() and (H[H.policy == 'fixed'].removed_after_nis == 0).all() and np.isfinite(S[RM]).all().all()
    X, B = spread(P, ['policy', 'baseline'], list(MET)); X.to_csv(O/f'{c}_paired_summary.csv', index=False); B.to_csv(O/f'{c}_paired_by_block.csv', index=False)
    k = pd.read_csv(O/f'{c}_report_primary.csv').merge(X, on=['group', 'policy', 'baseline', 'metric']); assert len(k) == 11*5*4 and np.abs(k.mean_x-k.mean_y).max() < 1e-9          # report.py 와 같은 값
    L, _ = spread(S.groupby(['block', 'family', 'rep', 'policy'])[RM].median().reset_index(), ['policy'], RM); L.to_csv(O/f'{c}_policy_levels.csv', index=False)
    S.to_csv(O/f'{c}_by_seed.csv.gz', index=False); P.to_csv(O/f'{c}_paired_by_input.csv', index=False)
    N = S.groupby(['family', 'policy'])[CN].mean().reindex(pd.MultiIndex.from_product([FAMS, POL])); N.to_csv(O/f'{c}_counts_policy.csv'); M.to_csv(O/f'{c}_missing_by_input.csv', index=False); Mf = M.groupby('family', sort=False).mean().drop(columns=['block', 'rep']); Mf.to_csv(O/f'{c}_missing_by_family.csv')
    Ce = C.assign(cell='D'+C.D.astype(str)+'T'+C['T'].astype(str)).pivot_table(index='family', columns='cell', values='attempt_per_seed', aggfunc='mean').reindex(FAMS); Ce.to_csv(O/f'{c}_DT_cells.csv')
    cells = C.assign(mean_post_minus_pre_deg2=pd.to_numeric(C.mean_post_minus_pre_deg2)); cells.to_csv(O/f'{c}_fixed_cells_by_input.csv', index=False)
    R = T.groupby(['kind', 'family', 'block']).agg(median_control_minus_rule_deg=('gain_vs_control_deg', 'median'), favour_rule=('gain_vs_control_deg', lambda x: int((x > 0).sum())), n=('control', 'size'), max_accept_difference=('max_accept_difference', 'max'), min_changed_fraction=('changed_fraction', 'min')).reset_index(); R.to_csv(O/f'{c}_controls_by_block.csv', index=False)
    R2 = R.groupby(['kind', 'family']).agg(mean=('median_control_minus_rule_deg', 'mean'), lo=('median_control_minus_rule_deg', 'min'), hi=('median_control_minus_rule_deg', 'max'), blocks_positive=('median_control_minus_rule_deg', lambda x: int((x > 0).sum())), favour=('favour_rule', 'sum'), n=('n', 'sum'), max_accept_difference=('max_accept_difference', 'max')); R2.to_csv(O/f'{c}_controls_summary.csv')
    E = P[P.baseline.isin(['fixed', 'turn'])].groupby(['block', 'family', 'policy', 'baseline']).heading_gain_deg.mean().unstack('family'); V = pd.DataFrame({'P0F-P45F': E.P0F-E.P45F, 'P0S-P45S': E.P0S-E.P45S}).groupby(['policy', 'baseline']).agg(['mean', 'min', 'max', 'std', lambda x: int((x > 0).sum())]); V.columns = [f'{a}_{b}'.replace('<lambda_0>', 'n_pos') for a, b in V]; V.to_csv(O/f'{c}_P0_vs_P45.csv')
    q = dict(inputs=len(Q), rows_by_seed=len(S), accounting_identity='PASS', rt_filled=int(Q.n_filled.sum()), empty_gyro_windows=int(Q.gyro_windows_empty.sum()), grid_gt_excluded=int(Q.grid_gt_excluded.sum()), grid_stale=int(Q.grid_stale.sum()), bridge_max_dt_s=Q.max_dt_s.max(), bridge_max_s_diff=Q.max_s_diff.max(), nis_reject_total_by_policy={p: int(g.nis_reject.sum()) for p, g in S.groupby('policy')}, s_attempt_total=int(H[H.policy == 'fixed'].s_attempt.sum()), control_max_accept_difference=int(T.max_accept_difference.max()), report_py_match=True)
    pd.set_option('display.width', 230, 'display.max_columns', 40, 'display.max_rows', 500); h = X[X.metric == 'heading_gain_deg'].drop(columns='metric').assign(c=lambda d: d.baseline+'-'+d.policy).set_index(['c', 'group'])
    print('=====', c, json.dumps(q)); print(L[L.metric == RM[0]].pivot(index='group', columns='policy', values='mean').loc[list(G), POL].round(3)); print(h.loc[['fixed-both', 'fixed-turn', 'turn-both', 'fixed-turn_other', 'fixed-diag']].drop(columns=['policy', 'baseline']).round(3).to_string()); y = X[X.policy.isin(['both', 'turn']) & (X.baseline == 'fixed') & (X.metric != 'heading_gain_deg')]; print(y.pivot(index='group', columns=['policy', 'metric'], values='mean').loc[list(G)].round(3).to_string()); print(y.pivot(index='group', columns=['policy', 'metric'], values='block_max').loc[list(G)].round(3).to_string()); print(N.unstack().loc[list(FAMS), ['removed_after_nis', 'nis_reject']].round(1).to_string()); print(Mf.round(2).to_string()); print(Ce.round(1)); print(R2.round(3)); print(V.round(3).to_string()); return q
if __name__ == '__main__': r = {c: main(c) for c in sys.argv[1:]}; (O/'summary_qa.json').write_text(json.dumps(r, indent=1), encoding='utf-8')
