"""Tables for the e_psi / e_alpha / e_beta split and the filter-consistency check (reads results/diag/).

Near-anchor zone: truth horizontal distance d < D_NEAR (0.5 m). alpha is the bearing of the robot seen from the anchor;
for d comparable to the position error, alpha_hat is dominated by the position error (e_alpha ~ e_perp / d), so
those epochs are reported separately. Sensitivity: D_NEAR = 0.75 and 1.0 m.

Error type of one (seed, epoch) with |e_psi| >= BIG (10 deg), outside the near-anchor zone:
  rotation-type   |e_beta| <= |e_psi| / 3   (heading and bearing wrong by about the same angle: the estimate is rotated about the anchor)
  other           |e_beta| >  |e_psi| / 3   (relative heading psi - alpha is also wrong)

Usage: python -B code/summarize_diag.py
"""
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent.parent
DIAG = HERE / 'results' / 'diag'
ROUTES = ['Loop', 'Zigzag', 'B']
ARMS = ['H0', 'H1', 'H2']
D_NEAR = 0.5
BIG = 10.0


def load(route, arm):
    with np.load(DIAG / f'diag_{route}_{arm}.npz') as z:
        return {k: z[k] for k in z.files}


def main():
    rows, tb, cons, sens = [], [], [], []
    for route in ROUTES:
        E = pd.read_csv(DIAG / f'diag_epochs_{route}.csv'); d = E.anchor_dist_m.to_numpy()
        for arm in ARMS:
            z = load(route, arm); ep, ea, eb = z['e_psi'], z['e_alpha'], z['e_beta']
            for zone, m in (('far (d >= 0.5 m)', d >= D_NEAR), ('near anchor (d < 0.5 m)', d < D_NEAR)):
                if not m.any():
                    continue
                P, A, B = ep[m], ea[m], eb[m]; big = np.abs(P) >= BIG; rot = big & (np.abs(B) <= np.abs(P) / 3)
                rows.append(dict(route=route, arm=arm, zone=zone, epochs=int(m.sum()),
                                 med_abs_e_psi=np.median(np.abs(P)), med_abs_e_alpha=np.median(np.abs(A)),
                                 med_abs_e_beta=np.median(np.abs(B)), frac_big=big.mean(),
                                 frac_rotation_type_of_big=(rot.sum() / big.sum()) if big.any() else np.nan,
                                 frac_other_of_big=((big & ~rot).sum() / big.sum()) if big.any() else np.nan))
            for dn in (0.5, 0.75, 1.0):
                m = d >= dn; P, B = ep[m], eb[m]; big = np.abs(P) >= BIG; rot = big & (np.abs(B) <= np.abs(P) / 3)
                sens.append(dict(route=route, arm=arm, d_near_m=dn, epochs=int(m.sum()), frac_big=big.mean(),
                                 frac_rotation_type_of_big=(rot.sum() / big.sum()) if big.any() else np.nan))
            # time profile, far zone only, 60 s bins
            el = E.elapsed_s.to_numpy()
            for lo in np.arange(0, el.max(), 60.0):
                m = (el >= lo) & (el < lo + 60) & (d >= D_NEAR)
                if m.sum() < 30:
                    continue
                P, A, B = ep[m], ea[m], eb[m]
                tb.append(dict(route=route, arm=arm, t_lo_s=lo, t_hi_s=lo + 60, epochs=int(m.sum()),
                               med_abs_e_psi=np.median(np.abs(P)), med_abs_e_alpha=np.median(np.abs(A)),
                               med_abs_e_beta=np.median(np.abs(B)),
                               med_e_psi=np.median(P), med_e_alpha=np.median(A), med_e_beta=np.median(B)))
            s = z['sig_psi']; r = np.abs(ep) / s
            cons.append(dict(route=route, arm=arm, med_abs_e_psi=np.median(np.abs(ep)), med_sig_psi=np.median(s),
                             frac_outside_2sig=np.mean(r > 2), frac_outside_3sig=np.mean(r > 3),
                             mean_nees_psi=np.mean(r ** 2),
                             range_updates=int(np.isfinite(z['K_psi_r']).sum()),
                             range_rejected_frac=(1 - z['ok_r'][np.isfinite(z['K_psi_r'])].mean()) if np.isfinite(z['K_psi_r']).any() else np.nan,
                             final_cum_dpsi_r_med=np.median(z['dpsi_r'].sum(0)), final_cum_dpsi_s_med=np.median(z['dpsi_s'].sum(0)), final_bg_int_med=np.median(z['bg_int'][-1]),
                             final_e_psi_med=np.median(ep[-1])))
    pd.DataFrame(rows).round(4).to_csv(DIAG / 'e_beta_split.csv', index=False)
    pd.DataFrame(sens).round(4).to_csv(DIAG / 'e_beta_split_near_threshold_sensitivity.csv', index=False)
    pd.DataFrame(tb).round(4).to_csv(DIAG / 'e_beta_split_vs_time.csv', index=False)
    pd.DataFrame(cons).round(4).to_csv(DIAG / 'heading_consistency_and_corrections.csv', index=False)


if __name__ == '__main__':
    main()
