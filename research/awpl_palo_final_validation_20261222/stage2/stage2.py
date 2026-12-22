"""Stage 2 (R1, R2, R5): unchanged C6 filter with internal logging. Per-seed heading-error identity
e_psi(t) = e0 + [gyro - ref change] + bias compensation + sum(K_psi,r nu_r) + sum(K_psi,s nu_s)  (exact, unwrapped).
Bias compensation is further split by the update that moved b_g (range / polarization)."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/user/work/palo_final/code'); import ekf_diag as D
OUT = 'out'; res = []; ts = []; cons = []
for route in ('Loop', 'Zigzag'):
    for arm in ('H0', 'H1', 'H2'):
        per, out, L, info = D.run(route, arm, log=True)
        t = np.array([o['t'] for o in out]); eh = np.array([o['eh'] for o in out])
        psi = np.array([o['psi'] for o in out]); ref = np.array([np.interp(o['t'], D.load(route)['Tr'].t, D.load(route)['Tr'].yaw) for o in out[:1]])
        Tr = D.load(route)['Tr']; pref = np.interp(t, Tr.t, Tr.yaw)
        g = np.array([o['acc_gyro'] for o in out]); b = np.array([o['acc_bias'] for o in out]); r = np.array([o['acc_r'] for o in out]); s = np.array([o['acc_s'] for o in out])
        e0 = out[0]['psi_init'] - out[0]['psi_ref0']; refchg = pref - out[0]['psi_ref0']
        dr = g - refchg[:, None]
        e_id = e0[None, :] + dr + b + r + s; e_true = psi - pref[:, None]
        assert np.abs(e_id - e_true).max() < 1e-9, np.abs(e_id - e_true).max()
        # split bias compensation by source: b_g(t) = sum of K_bg*nu increments; compensation = -sum b_g dt
        bg_r_inc = np.zeros(len(D.SEEDS)); bg_s_inc = np.zeros(len(D.SEEDS))
        if L:
            Ld = pd.DataFrame(dict(t=[l['t'] for l in L], q=[l['q'] for l in L]))
            # integrate: contribution of each bg increment j = -dbg_j * (t_end - t_j) (piecewise-constant b_g between predicts)
            tend = t[-1]
            contrib = {'r': np.zeros(len(D.SEEDS)), 's': np.zeros(len(D.SEEDS))}
            for l in L: contrib[l['q']] += -l['dbg']*(tend - l['t'])
            bg_r_inc, bg_s_inc = contrib['r'], contrib['s']
        deg = np.rad2deg
        for i, sd in enumerate(D.SEEDS):
            res.append(dict(route=route, arm=arm, seed=sd, e_final_deg=deg(e_true[-1, i]), init_deg=deg(e0[i]), gyro_dr_deg=deg(dr[-1, i]),
                bias_comp_deg=deg(b[-1, i]), bias_from_range_deg=deg(bg_r_inc[i]), bias_from_pol_deg=deg(bg_s_inc[i]),
                direct_range_deg=deg(r[-1, i]), direct_pol_deg=deg(s[-1, i]), head_rmse_deg=per.head_rmse[i],
                rms_of_direct_range_path_deg=deg(np.sqrt(np.mean(r[:, i]**2))), rms_of_bias_path_deg=deg(np.sqrt(np.mean(b[:, i]**2)))))
        # R5 consistency: fraction of epochs with |e| > 2 sigma, NIS
        sig = np.sqrt(np.array([o['Ppsi'] for o in out])); frac = float(np.mean(np.abs(e_true) > 2*sig))
        row = dict(route=route, arm=arm, frac_outside_2sigma=frac, median_sigma_psi_deg=float(np.rad2deg(np.median(sig))), median_abs_e_deg=float(np.rad2deg(np.median(np.abs(e_true)))))
        for q in ('r', 's'):
            Lq = [l for l in L if l['q'] == q]
            if Lq:
                nis = np.concatenate([l['nis'] for l in Lq]); okk = np.concatenate([l['ok'] for l in Lq])
                kp = np.concatenate([l['Kpsi'] for l in Lq]); dps = np.concatenate([l['dpsi'] for l in Lq]); dbg = np.concatenate([l['dbg'] for l in Lq])
                row.update({f'{q}_updates': len(nis), f'{q}_mean_NIS': float(nis.mean()), f'{q}_median_NIS': float(np.median(nis)), f'{q}_reject_frac': float(1-okk.mean()),
                            f'{q}_median_abs_Kpsi': float(np.median(np.abs(kp))), f'{q}_median_abs_dpsi_deg': float(np.rad2deg(np.median(np.abs(dps)))),
                            f'{q}_sum_dpsi_median_deg': float(np.rad2deg(np.median(dps.reshape(-1, 20).sum(0)))), f'{q}_median_abs_dbg_deg_s': float(np.rad2deg(np.median(np.abs(dbg))))})
        cons.append(row)
        # time series (median over seeds) for plotting
        ts.append(pd.DataFrame(dict(route=route, arm=arm, t=t-t[0], e_med=deg(np.median(e_true, 1)), dr_med=deg(np.median(dr, 1)), bias_med=deg(np.median(b, 1)),
                                    range_med=deg(np.median(r, 1)), pol_med=deg(np.median(s, 1)), sig_med=deg(np.median(sig, 1)))))
        if route == 'Loop' and arm in ('H1', 'H2'):
            np.savez_compressed(f'{OUT}/log_{route}_{arm}.npz', **{k: np.array([l[k] for l in L]) for k in ('t','nu','S','nis','ok','Kpsi','Kbg','Kx','Ky','Kbr','dpsi','dbg','Ppsi','Pxpsi','Pypsi','Ppsibr','Ppsibg','x','y','psi','bg','br','xr','yr','psir')},
                                q=np.array([l['q'] for l in L]), zm=np.array([l['zm'] for l in L]))
        print(route, arm, D.table(per), row, flush=True)
R = pd.DataFrame(res); R.to_csv(f'{OUT}/R2_heading_identity_per_seed.csv', index=False)
med = R.groupby(['route', 'arm']).median(numeric_only=True).drop(columns='seed'); med.to_csv(f'{OUT}/R2_heading_identity_median.csv')
pd.DataFrame(cons).to_csv(f'{OUT}/R5_consistency.csv', index=False); pd.concat(ts).to_csv(f'{OUT}/R2_timeseries_median.csv.gz', index=False)
print(med.round(2).to_string()); print(pd.DataFrame(cons).round(3).T.to_string())
