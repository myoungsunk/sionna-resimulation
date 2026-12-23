"""seeds_*.csv.gz -> 벌별·칸별 표, 각도 표시, 축별 부호, 영점 민감도, paired_blocks 점검. 규칙은 ../PRERUN_CHOICES_KO.md 11-21."""
import json, subprocess, sys
from pathlib import Path
import numpy as np, pandas as pd
E = Path(__file__).resolve().parents[1]; O = E/'out'; REF = dict(Loop=5.36, Zigzag=2.03, B=3.79); CELL = ['resid', 'sens', 'misscal', 'model']; AX = ['resid', 'sens', 'model', 'route']
D = pd.concat([pd.read_csv(O/f'seeds_{r}.csv.gz', keep_default_na=False, na_values=['']) for r in REF]); assert D.error.isna().all() and (D.nonfinite == 0).all() and len(D) == 3*(5+10*(33+4+24)*3)*20
g = D.groupby(['route', 'set', 'resid', 'sens', 'misscal', 'gamma', 'zeta', 'arm', 'model']); assert (g.size() == 20).all()
T = pd.concat([g[['L', 'p95']].median(), g[['out2', 'fail', 'fail_pos', 'fail_head', 'fail_age', 'outage', 'n_grid', 'miss', 'mirror']].mean()], axis=1).reset_index()
c0 = T[(T.resid == 'b') & (T.gamma == 0)].assign(resid='c'); T = pd.concat([T, c0], ignore_index=True); T.to_csv(O/'arms_per_set.csv', index=False, float_format='%.8g')
real = T[T.resid == 'real']; S = T[T.resid != 'real']; K = ['route', 'set', 'resid', 'sens', 'misscal']; H1 = S[S.arm == 'H1'][K+['gamma', 'zeta', 'L']]; H = S[S.arm == 'H2']
def pair(h2z=None):
    """후보각과 0도를 짝짓는다. h2z=0 이면 H2 쪽 영점 오차를 0 으로 둔다."""
    f = lambda t, n: t.rename(columns={c: f'{c}_{n}' for c in t if c not in K+['zeta', 'model', 'gamma']}); V = ['L', 'p95', 'out2', 'fail', 'outage', 'miss', 'n_grid']
    a = f(H[H.gamma != 0][K+['gamma', 'zeta', 'model']+V], 'h3').merge(f(H1, 'h1g'), on=K+['gamma', 'zeta']); b = f(H[H.gamma == 0][K+['zeta', 'model']+V], 'h2').merge(f(H1[H1.gamma == 0].drop(columns='gamma'), 'h10'), on=K+['zeta']); k = K+['model']
    m = a.merge(b[b.zeta == 0].drop(columns='zeta') if h2z == 0 else b, on=k if h2z == 0 else k+['zeta']); assert len(m) == len(a)
    return m.assign(A=m.L_h2-m.L_h3, Dpol=(m.L_h1g-m.L_h3)-(m.L_h10-m.L_h2), p95_ratio=m.p95_h3/m.p95_h2, d_out2_pp=100*(m.out2_h3-m.out2_h2), d_fail_pp=100*(m.fail_h3-m.fail_h2), d_outage_s=m.outage_h3-m.outage_h2)
def cells(m):
    q = m.groupby(['gamma', 'zeta']+CELL+['route']); r = q[['A', 'Dpol', 'p95_ratio', 'L_h10', 'L_h1g', 'L_h2', 'L_h3']].median().join(q[['d_out2_pp', 'd_fail_pp', 'd_outage_s', 'fail_h2', 'fail_h3', 'outage_h2', 'outage_h3', 'miss_h2', 'miss_h3']].mean()).join(q.agg(A_sd=('A', 'std'), Dpol_sd=('Dpol', 'std'), outage_h3_max=('outage_h3', 'max'), sets_A_pos=('A', lambda v: (v > 0).sum()))).reset_index()
    r['buried'] = r.A_sd > r.A.abs(); r['ok_p95'] = r.p95_ratio <= 1.10; r['ok_out2'] = r.d_out2_pp <= 5; r['ok_fail'] = r.d_fail_pp <= 2; r['ok_outage'] = r.d_outage_s <= 1; r['ok_cap'] = r.outage_h3_max <= 10
    r['guards'] = r[[c for c in r if c[:3] == 'ok_']].all(axis=1); r['h2_minus_real'] = r.L_h2-r.route.map(REF); return r
if __name__ == '__main__':
    M = pair(); M.to_csv(O/'pairs_per_set.csv', index=False, float_format='%.8g'); C = cells(M); C.to_csv(O/'cells.csv', index=False, float_format='%.6g'); Z = C[(C.zeta == 0) & C.misscal]; assert (Z.groupby('gamma').size() == 54).all(); R = []; F = []
    for a, d in Z.groupby('gamma'):
        cel = d.groupby(['resid', 'sens', 'model']); loss = cel.A.min() <= -.5; gain = (d.A >= .5); lab = '가정에 강건한 개선' if (gain & d.guards).all() else '가정에 강건한 손실' if loss.all() else '가정 의존'
        R.append(dict(gamma=a, label=lab, n=54, A_ge_05=int(gain.sum()), A_le_m05=int((d.A <= -.5).sum()), A_pos=int((d.A > 0).sum()), gain_and_guards=int((gain & d.guards).sum()), cells_all_routes_gain=int((cel.A.min() >= .5).sum()), cells_any_route_loss=int(loss.sum()), buried=int(d.buried.sum()), A_only_label='개선' if gain.all() else '손실' if loss.all() else '의존', **{k: int((~d[k]).sum()) for k in d if k[:3] == 'ok_'}, Dpol_pos=int((d.Dpol > 0).sum()), A_min=d.A.min(), A_med=d.A.median(), A_max=d.A.max()))
        for x in AX:
            p = d.pivot(index=[y for y in AX if y != x], columns=x, values='A')
            for i, u in enumerate(p.columns):
                for v in p.columns[i+1:]: s = p[u]*p[v] < 0; big = (p[[u, v]].abs() >= .5).all(axis=1); F.append(dict(gamma=a, axis=x, lo=u, hi=v, pairs=len(p), flips=int(s.sum()), flips_big=int((s & big).sum()), med_A_lo=p[u].median(), med_A_hi=p[v].median()))
    R, F = pd.DataFrame(R), pd.DataFrame(F); R.to_csv(O/'labels.csv', index=False, float_format='%.5g'); F.to_csv(O/'axis_flips.csv', index=False, float_format='%.5g'); print(R.T.to_string()); print(F.round(2).to_string())
    X = F.groupby(['gamma', 'axis'])[['pairs', 'flips', 'flips_big']].sum(); print(X.assign(pct=100*X.flips/X.pairs, big_pct=100*X.flips_big/X.pairs).round(1).to_string())
    show = lambda d, v: print(v, d.pivot(index=['gamma']+CELL, columns='route', values=v).round(2).to_string(), sep='\n')
    for v in ('A', 'A_sd', 'Dpol', 'd_fail_pp', 'p95_ratio', 'd_out2_pp', 'd_outage_s', 'outage_h3_max'): show(C[C.zeta == 0], v)
    h = C[(C.zeta == 0) & (C.gamma == 45)][CELL+['route', 'L_h2', 'h2_minus_real', 'L_h10', 'miss_h2']]; h.to_csv(O/'h2_vs_real.csv', index=False, float_format='%.5g'); print(h.pivot(index=CELL, columns='route', values=['L_h2', 'h2_minus_real']).round(2).to_string()); print(real.pivot(index=['arm', 'model'], columns='route', values='L').round(3).to_string())
    base = (M.resid == 'a') & (M.sens == 0) & M.misscal; zc = C[(C.resid == 'a') & (C.sens == 0) & C.misscal]; M0 = pair(0); z0 = cells(M0[(M0.resid == 'a') & (M0.sens == 0) & M0.misscal]); zc = zc.merge(z0[['gamma', 'zeta', 'model', 'route', 'A']].rename(columns={'A': 'A_h2_zero0'}), on=['gamma', 'zeta', 'model', 'route']); zc.to_csv(O/'zero_offset.csv', index=False, float_format='%.6g')
    for v in ('A', 'A_h2_zero0', 'L_h3', 'L_h2'): print(v, zc.pivot(index=['gamma', 'model', 'route'], columns='zeta', values=v).round(2).to_string(), sep='\n')
    # Stage 4 도구 점검: +22.5도, 기준 칸, Ma. 독립 블록이 3개라 판정 문구는 결론에 쓰지 않는다
    TK = E.parents[1]/'kit46_in/tools/stage4'; b = M[base & (M.gamma == 22.5) & (M.zeta == 0) & (M.model == 'Ma')].groupby('route').mean(numeric_only=True).reset_index(); hdr = (TK/'blocks.csv').read_text(encoding='utf-8-sig').strip().split(','); B = pd.DataFrame(dict(block_id=b.route, design_id='E_p22_5_Ma', **{k: b.n_grid_h2.round().astype(int) for k in hdr[2:7]}, L_h10=b.L_h10, L_h1g=b.L_h1g, L_h2=b.L_h2, L_h3=b.L_h3, p95_h2_m=b.p95_h2, p95_h3_m=b.p95_h3, out2_h2=b.out2_h2, out2_h3=b.out2_h3, fail_h2=b.fail_h2, fail_h3=b.fail_h3, outage_h2_s=b.outage_h2, outage_h3_s=b.outage_h3)); assert list(B) == hdr; B.to_csv(O/'blocks.csv', index=False)
    cfg = dict(design_id='E_p22_5_Ma', block_ids=list(B.block_id), min_blocks=3, alpha=.05, min_gain=.5, min_dpol=.5, pos_ni_pct=10, out2_ni_pp=5, fail_ni_pp=2, outage_ni_s=1, outage_cap_s=10, fail_improve_pp=5, seed=20261222, draws=10000, denominator_policy='1 s grid over the whole drive; missing or stale output counts as failure', loss_unit='deg', loss_definition='median over 20 filter seeds of heading RMSE, mean over 10 synthetic sets', failure_definition='position error > 0.3 m or heading error > 5 deg or no output or output age > 1 s; fraction of grid points'); (O/'config.json').write_text(json.dumps(cfg, indent=1)); f = O/'paired_blocks_TOOLCHECK.csv'; f.unlink(missing_ok=True)
    r = subprocess.run([sys.executable, '-B', str(TK/'paired_blocks.py'), '--input', str(O/'blocks.csv'), '--config', str(O/'config.json'), '--out', str(f)], capture_output=True, text=True); print('paired_blocks', r.returncode, r.stdout, r.stderr); assert r.returncode == 0; print(f.read_text())
