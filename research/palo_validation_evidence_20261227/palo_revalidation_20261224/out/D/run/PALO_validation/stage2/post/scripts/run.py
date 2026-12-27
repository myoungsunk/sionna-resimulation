"""trace 폴더 + 자세 파일 -> 자세별 관측(P2), P1(b), 지표 1/2/3/5/6(P3), 후보 주의 표.
사용: python -B run.py --trace DIR --poses CSV --runs B C2 --out DIR [--tags ...] [--nfreq 257] [--anchor x y z] [--workers 10] [--metrics-only]"""
from rtpost import *
import argparse, json
from scipy.stats import spearmanr
SEED, NB, BLOCK = 20261222, 2000, 30.
NAME = dict(B='B', C2='Zigzag', Loop='Loop')
EPOCHS = V/'stage0/src/repo/research/awpl_rotation_info_20261221/results/meas_drive_epochs.csv.gz'
A = V/'stage0/src/repo_A/research/awpl_heading_rmse_vs_axes_20261221'
WIN = dict(B=A/'supplementary_inputs/B.npz', C2=A/'c6_snapshot/inputs/Zigzag.npz', Loop=A/'c6_snapshot/inputs/Loop.npz')
rms = lambda v, a=0: np.sqrt(np.mean(np.square(v), a))


def poses(a):
    p = pd.read_csv(a.poses)
    if 'trace_file' not in p: p['trace_file'] = [f'position_{i:05d}.npz' for i in range(len(p))]   # RT1: 행마다 위치가 다르고 번호는 행 순서
    p = p[p.run.isin(a.runs)].reset_index(drop=True); E = pd.read_csv(EPOCHS); out, miss = [], []
    for r in a.runs:
        d = p[p.run == r].reset_index(drop=True); e = E[E.route == NAME[r]].reset_index(drop=True); t = d.t_mono_s.values-np.load(WIN[r])['win'][0]
        j = np.abs(t[:, None]-e.t.values).argmin(1); ok = np.abs(t-e.t.values[j]) < 6e-3   # 유효숫자 6자리: t >= 1000 s 에서 반올림 5 ms, 관측 간격은 300 ms
        assert len(set(j[ok])) == ok.sum()
        for c, v in dict(x=d.x_map_m-REAR0, y=d.y_map_m-LAT0, psi=np.deg2rad(d.yaw_deg)).items():
            q = e[c].values[j]-v.values; q = np.angle(np.exp(1j*q)) if c == 'psi' else q; assert not ok.any() or np.abs(q[ok]).max() < 6e-5, (r, c)   # CSV 는 유효숫자 6자리 (Loop psi 최대 17.3 rad)
        d['route'], d['t'], d['in_analysis'] = NAME[r], t, ok
        for c in ('R', 'zone'): d[c] = np.where(ok, e[c].values[j], np.nan if c == 'R' else '')
        h = np.array([(Path(a.trace)/f).exists() for f in d.trace_file]); have = set(j[ok & h])
        miss += [dict(route=NAME[r], t=e.t[k], reason='trace_missing') for k in range(len(e)) if k not in have]; out.append(d[h])
    return pd.concat(out, ignore_index=True), pd.DataFrame(miss, columns=['route', 't', 'reason'])


def table(z, d):
    """한 경로의 태그×변형 지표. z 는 분석 구간 자세만."""
    R, t, tags = d.R.values, d.t.values, z['tags']; rows = []; q = z['q_mod']; b = np.floor(t/60).astype(int)
    use = [np.flatnonzero(b == k) for k in np.unique(b) if (b == k).sum() >= 30]; blk = np.unique(np.floor(t/BLOCK), return_inverse=True)[1]; nb = blk.max()+1
    W = np.random.default_rng(SEED).multinomial(nb, np.ones(nb)/nb, NB)                         # 블록 복원추출 횟수. 모든 태그·변형이 같은 추출을 쓴다
    summ = lambda J, g: (np.nanmean(J), np.nanpercentile(J, 5), min((np.nanmean(J[k]) for k in use), default=np.nan))
    for v, (proc, dup) in enumerate(VAR):
        dB = [10*np.log10(z[p][:, :, v]/z[p][:, [0], v]) for p in ('PA', 'PB')]; S = z['PA']+z['PB']; dB.append(10*np.log10(S[:, :, v]/S[:, [0], v]))
        for g, tag in enumerate(tags):
            ok = z['fail'][:, g, v] == ''; e = np.where(ok, z['s'][:, g, v]-z['s_mod'][:, g], np.nan)
            n = np.bincount(blk, np.where(ok, q[:, g]*e/R, 0), nb); m = np.bincount(blk, np.where(ok, q[:, g]**2/R, 0), nb); B = np.degrees((W@n)/(W@m))
            qr = (z['s_p'][:, g, v]-z['s_m'][:, g, v])/(2*np.deg2rad(DPSI))+q[:, g]-z['h_mod'][:, g]; J = np.where(ok, qr**2/R, np.nan); Jd = q[:, g]**2/R
            a, c = summ(J, g), summ(Jd, g); row = dict(route=d.route.iloc[0], proc=proc, dup=dup, tag_deg=tag, n=len(d), n_fail=int((~ok).sum()), fail_pct=100*(~ok).mean(), rms_e=np.sqrt(np.nanmean(e**2)))
            row |= {f'rms_e_{k}': np.sqrt(np.nanmean(e[d.zone.values == k]**2)) for k in ('near', 'mid', 'far')}
            row |= dict(pull_deg=np.degrees(n.sum()/m.sum()), pull_lo=np.percentile(B, 2.5), pull_hi=np.percentile(B, 97.5), n_blocks=nb)
            for k, x, y in zip(('mean', 'p05', 'min60'), a, c): row |= {f'J_{k}': x, f'Jdir_{k}': y, f'J_{k}_ratio': x/y, f'J_{k}_diff': x-y}
            for k, x in zip(('A', 'B', 'sum'), dB): row |= {f'dB_{k}_med': np.nanmedian(x[:, g]), f'dB_{k}_p05': np.nanpercentile(x[:, g], 5), f'drop10_{k}_pct': 100*np.mean(~(x[:, g] >= -10))}
            row['drop10_either_pct'] = 100*np.mean(~(np.minimum(dB[0], dB[1])[:, g] >= -10))
            if v < NG:
                T = z['tap'][:, g, :, v]; Td = z['tap'][:, g, 0, 0]; row |= dict(tap_vs_direct_pct=100*np.mean(T[:, 0] != Td), tap_vs_direct_max=int(np.abs(T[:, 0]-Td).max()), tap_jump_in_diff_pct=100*np.mean((T[:, 1] != T[:, 0]) | (T[:, 2] != T[:, 0])))
            rows.append(row)
    return pd.DataFrame(rows)


def ranks(T):
    """지표 6: 13개 각도 순위상관과 최적 각도. 경로별 세 통계와 주어진 경로 묶음의 목적함수 네 개."""
    rows = []
    for (proc, dup), g in T.groupby(['proc', 'dup'], sort=False):
        S = {(r, k): (h.set_index('tag_deg')[f'J_{k}'], h.set_index('tag_deg')[f'Jdir_{k}']) for r, h in g.groupby('route') for k in ('mean', 'p05', 'min60')}
        if g.route.nunique() > 1:
            f = lambda c, h: getattr(g.groupby('tag_deg', sort=False)[c], h)()
            S |= {('ALL', n): (f(f'J_{k}', h), f(f'Jdir_{k}', h)) for n, k, h in (('equal_mean', 'mean', 'mean'), ('worst_mean', 'mean', 'min'), ('worst_p05', 'p05', 'min'), ('worst_min60', 'min60', 'min'))}
        for (r, k), (a, b) in S.items():
            if a.notna().all() and b.notna().all(): rows.append(dict(route=r, objective=k, proc=proc, dup=dup, spearman=spearmanr(a, b)[0], best_rt=a.idxmax(), best_direct=b.idxmax(), direct_J_at_rt_best=b[a.idxmax()], direct_J_max=b.max()))
    return pd.DataFrame(rows)


def cautions(T):
    F = T[T.proc == 'first'].copy(); z = F[F.tag_deg == 0].set_index(['route', 'dup']); at = lambda c: z[c].reindex(pd.MultiIndex.from_frame(F[['route', 'dup']])).values
    F['c1_pull'] = (F.pull_deg.abs() > 2*np.abs(at('pull_deg'))) & (F.pull_deg.abs() > 1); F['c2_either'] = F.drop10_either_pct > 5; F['c2_port_A'] = F.drop10_A_pct > 5; F['c2_port_B'] = F.drop10_B_pct > 5; F['c3_info'] = F.J_mean < .5*F.Jdir_mean; F['c4_fail'] = F.fail_pct > at('fail_pct')+2
    F['pull0_deg'] = at('pull_deg'); F['caution_either'] = F[['c1_pull', 'c2_either', 'c3_info', 'c4_fail']].any(axis=1); F['caution_perport'] = F[['c1_pull', 'c2_port_A', 'c2_port_B', 'c3_info', 'c4_fail']].any(axis=1)
    return F[['route', 'dup', 'tag_deg', 'caution_either', 'caution_perport', 'c1_pull', 'c2_either', 'c2_port_A', 'c2_port_B', 'c3_info', 'c4_fail', 'pull_deg', 'pull0_deg', 'pull_lo', 'pull_hi', 'drop10_A_pct', 'drop10_B_pct', 'drop10_either_pct', 'drop10_sum_pct', 'J_mean', 'Jdir_mean', 'J_mean_ratio', 'fail_pct']]


def p1b(z, d):
    rows = []
    for r in list(dict.fromkeys(d.route))+['ALL']:
        k = (d.route.values == r) | (r == 'ALL'); v = rms((z['s'][:, :, 0]-z['s_mod'])[k]); w = rms((z['s'][:, :, 0]-z['s_mod'])[k & d.in_analysis.values])
        rows += [dict(route=r, tag_deg=t, rms_all=v[i], ratio_all=v[i]/v[0], rms_analysis=w[i], ratio_analysis=w[i]/w[0], PASS=bool(v[i] <= 1.5*v[0] and w[i] <= 1.5*w[0])) for i, t in enumerate(z['tags'])]
    return pd.DataFrame(rows)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--trace', required=True); p.add_argument('--poses', required=True); p.add_argument('--runs', nargs='+', required=True); p.add_argument('--out', type=Path, required=True)
    p.add_argument('--tags', nargs='+', type=float, default=TAGS); p.add_argument('--nfreq', type=int, default=257); p.add_argument('--anchor', nargs=3, type=float, default=[5.3586, .0156, 1.8]); p.add_argument('--workers', type=int, default=10); p.add_argument('--metrics-only', action='store_true')
    a = p.parse_args(); assert a.tags[0] == 0, '첫 태그 각도는 0 이어야 한다 (0도 대비 지표)'; a.out.mkdir(parents=True, exist_ok=True)
    d, miss = poses(a); miss.to_csv(a.out/'missing_epochs.csv', index=False); print(d.groupby('route', sort=False).in_analysis.agg(['size', 'sum']).to_string(), '\nmissing epochs', len(miss))
    if a.metrics_only: z = dict(np.load(a.out/'obs.npz')); assert (z['trace_file'] == d.trace_file.values.astype(str)).all()
    else:
        z = synth(a.trace, d, a.tags, a.nfreq, a.anchor, a.workers); np.savez_compressed(a.out/'obs.npz', trace_file=d.trace_file.values.astype(str), **z)
        cols = d[['route', 't', 'trace_file', 'x_map_m', 'y_map_m', 'yaw_deg', 'zone', 'R', 'in_analysis']].assign(n_path=z['n_path'], n_dup=z['n_dup'], n_dup1=z['n_dup1']); L = []
        for g, t in enumerate(a.tags):
            for v, (pr, du) in enumerate(VAR):
                L.append(cols.assign(tag_deg=t, proc=pr, dup=du, s=z['s'][:, g, v], P_A_dB=10*np.log10(z['PA'][:, g, v]), P_B_dB=10*np.log10(z['PB'][:, g, v]), tap=z['tap'][:, g, 0, v] if v < NG else -1,
                                     s_yaw_minus=z['s_m'][:, g, v], s_yaw_plus=z['s_p'][:, g, v], s_direct_model=z['s_mod'][:, g], q_model=z['q_mod'][:, g], hpsi_model=z['h_mod'][:, g], fail=z['fail'][:, g, v]))
        pd.concat(L).to_csv(a.out/'observations.csv.gz', index=False, float_format='%.8g')
    B = p1b(z, d); B.to_csv(a.out/'p1b.csv', index=False, float_format='%.6g'); T = []
    for r in dict.fromkeys(d.route):
        k = np.flatnonzero((d.route == r) & d.in_analysis); T.append(table({n: (v if n == 'tags' else v[k]) for n, v in z.items()}, d.iloc[k]))
    T = pd.concat(T, ignore_index=True); T.to_csv(a.out/'metrics.csv', index=False, float_format='%.6g'); K = ranks(T); K.to_csv(a.out/'ranks.csv', index=False, float_format='%.6g'); C = cautions(T); C.to_csv(a.out/'cautions.csv', index=False, float_format='%.6g')
    f = d[['route']].assign(**{f'{x}': (z['fail'] == x).sum((1, 2)) for x in ('no_signal', 'port_missing', 'first_path_undetected')}).groupby('route', sort=False).sum(); f['saturation'] = 'not_modelled'; f.to_csv(a.out/'failures.csv')
    pd.set_option('display.width', 250); pd.set_option('display.max_columns', 60); pd.set_option('display.max_rows', 500)
    for n, x in dict(P1b=B, metrics=T[['route', 'proc', 'dup', 'tag_deg', 'rms_e', 'pull_deg', 'pull_lo', 'pull_hi', 'J_mean', 'Jdir_mean', 'J_p05', 'Jdir_p05', 'J_min60', 'Jdir_min60']], ranks=K, cautions=C, failures=f).items(): print('\n##', n); print(x.round(3).to_string())
    (a.out/'run_info.json').write_text(json.dumps(dict(argv=sys.argv, seed=SEED, n_boot=NB, block_s=BLOCK, n_pose=len(d), nfreq=a.nfreq, dpsi_deg=DPSI), indent=1))
