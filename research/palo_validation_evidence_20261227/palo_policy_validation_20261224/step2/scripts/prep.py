"""Local. 2a alignment table for 60 sets, and the filter inputs for replay.py (step 1 mix rule)."""
import sys, json, warnings; from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT/'work/gen/scripts'), str(ROOT/'scripts')]
import holdout as h
from holdout import *
from policy import MODEL, load, base
RT2 = ROOT/'work'; f0 = lambda x: int(np.isfinite(x).sum()); cor = lambda x, y: float(pd.Series(np.asarray(x)).corr(pd.Series(np.asarray(y)))); rows = []
for r in ('Loop', 'B', 'Zigzag'):
    z = load(r); zi = inputs(r); assert all(np.array_equal(z[k], zi[k], equal_nan=True) for k in ('U', 'X', 'Tr', 'win')); q = slots(r); w = z['win']; k = (z['X'][:, 0] >= w[0]) & (z['X'][:, 0] <= w[1]); a, b, _, filled = power(r, 0); m = 10**((a-b)/10); s0 = (m-1)/(m+1)
    mt = pd.read_csv(G/'out/meas_txn.csv').query('route==@r').set_index('txn').reindex(q.txn); model = MODEL.hs(q.x.values, q.yaw.values)[0]; real_r = q.rng.between(.5, 15, inclusive='neither'); odd = q.txn % 2 == 1; S = [pd.read_csv(D_/f'{r}_{i:02d}.csv.gz') for i in range(NSET)]
    assert all(np.array_equal(o.t, S[0].t) for o in S)   # so real_all does not depend on the set
    inwin = (S[0].t >= w[0]) & (S[0].t <= w[1]); rms = lambda e: float(np.sqrt(np.nanmean(e**2)))
    for i, o in enumerate(S):
        P = 10**(o[['pA_dbm', 'pB_dbm']]/10); own = (P.pA_dbm-P.pB_dbm)/P.sum(axis=1, skipna=False); syn_miss = o.s.isna(); syn_r = o.range_m
        rows.append(dict(route=r, set=i, slots=len(o), slots_real=len(q), rows_in_window=int(k.sum()), restored_slots=int((~q.row).sum()), slots_inside_filter_window=int(inwin.sum()), txn_equal=bool(np.array_equal(o.txn, q.txn)), txn_contiguous=bool((np.diff(o.txn) == 1).all()), time_monotone=bool((np.diff(o.t) > 0).all()), max_dt_s=float(np.abs(o.t-q.t).max()), existing_rows_time_exact=bool(np.array_equal(q.t[q.row].values, z['X'][k, 0])),
            max_dpos_m=float(np.hypot(o.x-q.x, o.y-q.y).max()), max_dyaw_rad=float(np.abs(base.wrap(o.yaw-q.yaw)).max()), rt_nearest_filled_slots=int(filled.sum()), valid_s_real=f0(q.s), valid_s_syn=f0(o.s), valid_s_both=int((q.s.notna() & o.s.notna()).sum()), valid_range_real_finite=f0(q.rng), valid_range_real_in_gate=int(real_r.sum()), valid_range_syn=f0(syn_r), valid_range_syn_in_gate=int(syn_r.between(.5, 15, inclusive='neither').sum()), range_real_on_odd=int((q.rng.notna() & odd).sum()), range_syn_on_odd=int((syn_r.notna() & odd).sum()),
            s_nan_only=int((syn_miss & syn_r.notna()).sum()), range_nan_only_even=int((~syn_miss & syn_r.isna() & ~odd).sum()), s_zero=int((o.s == 0).sum()), range_zero=int((syn_r == 0).sum()), s_finite_iff_both_powers=bool((o.s.notna() == P.notna().all(axis=1)).all()),
            syn_s_vs_own_AminusB_max=float(np.nanmax(np.abs(o.s-own))), real_s_vs_measured_AminusB_max=float(np.nanmax(np.abs(q.s.values-mt.s_P.values))), corr_real_syn=cor(q.s, o.s), corr_real_RT=cor(q.s, s0), corr_syn_RT=cor(o.s, s0), rms_real_minus_M4=rms(q.s.values-model), rms_syn_minus_M4=rms(o.s.values-model), rms_syn_flipped_minus_M4=rms(-o.s.values-model)))
    np.savez(RT2/f'X_{r}.npz', t=S[0].t, txn=q.txn, s_real=q.s, r_real=q.rng, s_syn=np.stack([o.s for o in S]), r_syn=np.stack([o.range_m for o in S]))
T = pd.DataFrame(rows); T['sign_ok'] = (T.syn_s_vs_own_AminusB_max < 1e-6) & (T.real_s_vs_measured_AminusB_max < 1e-4) & (T.corr_real_RT > 0) & (T.corr_syn_RT > 0) & (T.rms_syn_minus_M4 < T.rms_syn_flipped_minus_M4)
T.to_csv(ROOT/'out/txn_alignment.csv', index=False); d = np.load(RT2/'X_Zigzag.npz')
for c, s, g in (('syn', d['s_syn'][0], d['r_syn'][0]), ('real_all', d['s_real'], d['r_real']), ('real_s', d['s_real'], d['r_syn'][0]), ('real_range', d['s_syn'][0], d['r_real'])): assert np.array_equal(np.c_[d['t'], s, g], np.load(ROOT.parent/f'step1/work/X_{c}.npy'), equal_nan=True), c
print('Zigzag_00 inputs identical to step 1 for all four combos'); print(T.groupby('route', sort=False).agg(['min', 'max']).T.to_string())
