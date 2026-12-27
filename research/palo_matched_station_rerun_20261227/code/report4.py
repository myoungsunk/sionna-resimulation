"""Stage 4 각도 탐색 표시: 원본 analyze.py 의 pair/cells/표시 규칙을 그대로 쓴다. H1 은 이전 값(편파 모델과 무관), H2 는 새 모델. 사용: report4.py"""
from kern import *; import importlib.util, json
E4 = V/'stage4/explore/out'; O = OUTD; CELL = ['resid', 'sens', 'misscal', 'model']; K = ['route', 'set', 'resid', 'sens', 'misscal']; VV = ['L', 'p95', 'out2', 'fail', 'outage', 'miss', 'n_grid']
def load():
    old = pd.concat([pd.read_csv(E4/f'seeds_{r}.csv.gz', keep_default_na=False, na_values=['']) for r in ROUTES]); old = old[old.resid != 'real']; new = pd.concat([pd.read_csv(O/f's4_seeds_{r}.csv.gz', keep_default_na=False, na_values=['']) for r in ROUTES]); assert new.error.isna().all() and (new.nonfinite == 0).all(); new = new.drop(columns='run_s'); return old, new
def agg(D): g = D.groupby([*K, 'gamma', 'zeta', 'arm', 'model']); assert (g.size() == 20).all(); T = pd.concat([g[['L', 'p95']].median(), g[['out2', 'fail', 'outage', 'n_grid', 'miss']].mean()], axis=1).reset_index(); c = T[(T.resid == 'b') & (T.gamma == 0)].assign(resid='c'); return pd.concat([T, c], ignore_index=True)
def pair(T):
    H1 = T[T.arm == 'H1'][K+['gamma', 'zeta', 'L']]; H = T[T.arm == 'H2']; f = lambda t, n: t.rename(columns={c: f'{c}_{n}' for c in t if c not in K+['zeta', 'model', 'gamma']}); a = f(H[H.gamma != 0][K+['gamma', 'zeta', 'model']+VV], 'h3').merge(f(H1, 'h1g'), on=K+['gamma', 'zeta']); b = f(H[H.gamma == 0][K+['zeta', 'model']+VV], 'h2').merge(f(H1[H1.gamma == 0].drop(columns='gamma'), 'h10'), on=K+['zeta']); m = a.merge(b, on=K+['model', 'zeta']); assert len(m) == len(a)
    return m.assign(A=m.L_h2-m.L_h3, Dpol=(m.L_h1g-m.L_h3)-(m.L_h10-m.L_h2), p95_ratio=m.p95_h3/m.p95_h2, d_out2_pp=100*(m.out2_h3-m.out2_h2), d_fail_pp=100*(m.fail_h3-m.fail_h2), d_outage_s=m.outage_h3-m.outage_h2)
def cells(m):
    q = m.groupby(['gamma', 'zeta']+CELL+['route']); r = q[['A', 'Dpol', 'p95_ratio', 'L_h10', 'L_h1g', 'L_h2', 'L_h3']].median().join(q[['d_out2_pp', 'd_fail_pp', 'd_outage_s']].mean()).join(q.agg(A_sd=('A', 'std'), outage_h3_max=('outage_h3', 'max'), sets_A_pos=('A', lambda v: (v > 0).sum()))).reset_index(); r['buried'] = r.A_sd > r.A.abs(); r['guards'] = (r.p95_ratio <= 1.10) & (r.d_out2_pp <= 5) & (r.d_fail_pp <= 2) & (r.d_outage_s <= 1) & (r.outage_h3_max <= 10); r['guards_rel'] = (r.p95_ratio <= 1.10) & (r.d_out2_pp <= 5) & (r.d_fail_pp <= 2) & (r.d_outage_s <= 1); return r
def label(Z):
    R = []
    for a, d in Z.groupby('gamma'): cel = d.groupby(['resid', 'sens', 'model']); loss = cel.A.min() <= -.5; gain = d.A >= .5; R.append(dict(gamma=a, label='강건한 개선' if (gain & d.guards).all() else '강건한 손실' if loss.all() else '가정 의존', n=len(d), A_ge=int(gain.sum()), A_le=int((d.A <= -.5).sum()), buried=int(d.buried.sum()), gain_rel=int((gain & d.guards_rel).sum()), loss_cells=int(loss.sum()), n_cells=len(loss), A_min=d.A.min(), A_med=d.A.median(), A_max=d.A.max(), Dpol_pos=int((d.Dpol > 0).sum())))
    return pd.DataFrame(R)
if __name__ == '__main__':
    pd.set_option('display.width', 250); old, new = load(); h1 = old[old.arm == 'H1'].drop(columns='run_s'); So = {'old': old}; new['var'] = np.where(new.model.str.contains('refit'), 'refit', 'C6'); new['model'] = new.model.str.replace('|refit', '')
    for v in ('C6', 'refit'): So[v] = pd.concat([h1 if v == 'C6' else h1[(h1.sens == 0) & h1.misscal & (h1.zeta == 0)], new[new['var'] == v].drop(columns='var')])
    So['old, sens 0'] = old[(old.sens == 0) & (old.zeta == 0) & old.misscal]; C_ = []; LL = []
    for v, d in So.items():
        c = cells(pair(agg(d))); c.insert(0, 'var', v); C_.append(c); Z = c[(c.zeta == 0) & c.misscal]; L = label(Z); L.insert(0, 'var', v); LL.append(L); print('==', v); print(L.drop(columns='var').round(2).to_string(index=False))
        s = Z[Z.sens == 0]; s = s.assign(c=s.apply(lambda x: f"{x.A:+.2f}{'†' if x.buried else ''}", axis=1)); print(s.pivot(index=['gamma', 'resid', 'model'], columns='route', values='c')[ROUTES].to_string()); 
        if v != 'old, sens 0': print(Z[(Z.sens == 0) & (Z.gamma == 45)].pivot(index=['resid', 'model'], columns='route', values='L_h2')[ROUTES].round(2).to_string())
    C_ = pd.concat(C_); C_.to_csv(O/'s4_cells.csv', index=False, float_format='%.6g'); pd.concat(LL).to_csv(O/'s4_labels.csv', index=False, float_format='%.5g')
    q = C_[(C_.resid == 'a') & (C_.sens == 0) & C_.misscal & C_['var'].isin(['old', 'C6'])]; print(q.pivot(index=['var', 'gamma', 'model', 'route'], columns='zeta', values='A').round(2).to_string())
