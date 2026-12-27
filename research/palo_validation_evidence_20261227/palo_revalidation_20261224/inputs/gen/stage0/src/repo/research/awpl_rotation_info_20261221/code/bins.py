"""Tables by heading and by place, from the outputs of sim_map.py, meas_drive.py and rt_drive.py.
  heading_bins.csv        rotation information vs heading offset from the nearest corridor axis (0/90/180/270 deg)
                          [sim: LoS grid, |dy| <= 0.6 m] and [meas: M4 at the measured poses] with time fractions
  station_axis_info.csv   per C6 station (on the sweep line): M4 contrast, alignment, null headings, sigma per update
                          [meas] next to the LoS FFD values [sim]
  place_pull_bins.csv     rotation pull of the residuals per 0.5 m x-bin and lane (dy sign) [meas, RT-cal, RT multipath]
usage: python -B code/bins.py
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *

OUT = HERE / 'results'
rng = np.random.default_rng(7)


def fold(psi_deg):
    a = np.asarray(psi_deg) % 90.0
    return np.minimum(a, 90.0 - a)          # 0 = along an axis, 45 = diagonal


def heading_bins():
    g = pd.read_csv(OUT / 'sim_grid_los.csv.gz'); g = g[g.dy_m.abs() <= 0.6 + 1e-9]
    g['off'] = fold(g.psi_deg); g['zone'] = np.array(ZONES)[zone(g.dx_m.values)]
    e = pd.read_csv(OUT / 'meas_drive_epochs.csv.gz'); e['off'] = fold(np.degrees(e.psi))
    edges = np.arange(0, 45.01, 7.5); rows = []
    for zn in ('all',) + ZONES:
        gg = g if zn == 'all' else g[g.zone == zn]
        for lo, hi in zip(edges[:-1], edges[1:]):
            q = gg[(gg.off >= lo) & (gg.off < hi + (1e-9 if hi == 45 else 0))]
            rows.append(dict(source='sim_LoS_grid', route='-', zone=zn, off_axis_lo_deg=lo, off_axis_hi_deg=hi, n=len(q), time_frac=np.nan,
                             mean_I_rot=q.I_rot.mean(), mean_I_psi=q.I_psi.mean(), sigma_delta_1upd_deg=np.degrees(1 / np.sqrt(q.I_rot.mean()))))
        for r in ('Loop', 'Zigzag', 'B'):
            ee = e[e.route == r] if zn == 'all' else e[(e.route == r) & (e.zone == zn)]
            for lo, hi in zip(edges[:-1], edges[1:]):
                q = ee[(ee.off >= lo) & (ee.off < hi + (1e-9 if hi == 45 else 0))]
                if len(q) == 0:
                    continue
                I = q.Hg_M4 ** 2 / q.R
                rows.append(dict(source='meas_M4_drive', route=r, zone=zn, off_axis_lo_deg=lo, off_axis_hi_deg=hi, n=len(q), time_frac=len(q) / len(ee),
                                 mean_I_rot=I.mean(), mean_I_psi=(q.dpsi_M4 ** 2 / q.R).mean(), sigma_delta_1upd_deg=np.degrees(1 / np.sqrt(I.mean())),
                                 share_of_route_info=I.sum() / (ee.Hg_M4 ** 2 / ee.R).sum()))
    pd.DataFrame(rows).to_csv(OUT / 'heading_bins.csv', index=False, float_format='%.5g')


def station_axis():
    st = pd.read_csv(REF / 'c6_snapshot' / 'calibration' / 'stations_22.csv')
    S = pd.read_csv(OUT / 'sim_map_summary.csv'); S0 = S[S.dy_m.abs() < 1e-9]
    f = pd.read_csv(OUT / 'sim_frame_check_vs_rt_los.csv')
    rows = []
    for _, r in st.iterrows():
        eta = np.hypot(r.a, r.b); p0 = 0.5 * np.degrees(np.arctan2(r.b, r.a)); R = r_ss(r.dx, 0.0)
        k = (S0.dx_m - r.dx).abs().idxmin(); j = (f.dx_m - r.dx).abs().idxmin()
        rows.append(dict(station=r.station, dx_m=r.dx, meas_M4_eta=eta, meas_M4_psi0_deg=p0, meas_null_headings_deg='; '.join('%.0f' % ((p0 + 90 * i) % 360) for i in range(4)),
                         R_ss=R, meas_sigma_psi_1upd_deg=np.degrees(np.sqrt(R) / (np.sqrt(2) * eta)),
                         meas_sigma_psi_best_heading_deg=np.degrees(np.sqrt(R) / (2 * eta)),
                         sim_LoS_eta=f.ffd_los_eta[j], sim_LoS_psi0_deg=f.ffd_los_psi0_deg[j],
                         sim_sigma_delta_1upd_deg=S0.sigma_delta_1upd_deg[k], sim_sigma_psi_1upd_deg=S0.sigma_psi_1upd_deg[k],
                         sim_rot_over_psi_info=S0.info_ratio_rot_over_psi[k], sim_rms_s180_diff=S0.rms_s180_diff[k]))
    pd.DataFrame(rows).to_csv(OUT / 'station_axis_info.csv', index=False, float_format='%.4g')


def pull_ci(Hg, e, R, t, block=30.0, nb=1000):
    num = np.sum(Hg * e / R); den = np.sum(Hg ** 2 / R)
    blk = (t // block).astype(int); ids = np.unique(blk)
    nn = np.array([np.sum((Hg * e / R)[blk == i]) for i in ids]); dd = np.array([np.sum((Hg ** 2 / R)[blk == i]) for i in ids])
    b = [np.degrees(nn[k].sum() / dd[k].sum()) for k in (rng.integers(0, len(ids), len(ids)) for _ in range(nb))]
    return np.degrees(num / den), *np.percentile(b, [2.5, 97.5]), np.degrees(1 / np.sqrt(den))


def place_bins():
    e = pd.read_csv(OUT / 'meas_drive_epochs.csv.gz'); r = pd.read_csv(OUT / 'rt_drive_epochs.csv.gz')
    rows = []
    for route in ('Loop', 'Zigzag', 'B'):
        q = e[e.route == route].copy(); q['xb'] = np.floor(q.dx / 0.5) * 0.5; q['lane'] = np.where(q.dy >= 0, '+y', '-y')
        rr = r[r.route == route].copy() if route in set(r.route) else None
        if rr is not None:
            rr['xb'] = np.floor(rr.dx / 0.5) * 0.5; rr['lane'] = np.where(rr.dy >= 0, '+y', '-y')
        for (xb, ln), b in q.groupby(['xb', 'lane']):
            if len(b) < 60:
                continue
            p, lo, hi, sd = pull_ci(b.Hg_M4.values, b.e.values, b.R.values, b.t.values)
            row = dict(route=route, dx_lo_m=xb, dx_hi_m=xb + 0.5, lane=ln, n=len(b), median_dy_m=b.dy.median(),
                       frac_near_axis_15deg=np.mean(fold(np.degrees(b.psi)) < 15), J_rot_M4=np.sum(b.Hg_M4 ** 2 / b.R), crlb_sigma_delta_deg=sd,
                       pull_meas_deg=p, pull_meas_ci95_lo=lo, pull_meas_ci95_hi=hi, resid_mean=b.e.mean(), resid_rms=np.sqrt(np.mean(b.e ** 2)))
            if rr is not None:
                c = rr[(rr.xb == xb) & (rr.lane == ln)]
                if len(c) >= 60:
                    row['pull_RTcal_deg'] = np.degrees(np.sum(c.Hg_RTst * c.e_RTcal / c.R) / np.sum(c.Hg_RTst ** 2 / c.R))
                    row['pull_RT_multipath_deg'] = np.degrees(np.sum(c.Hg_LoS * c.e_mp / c.R) / np.sum(c.Hg_LoS ** 2 / c.R))
            rows.append(row)
    P = pd.DataFrame(rows); P.to_csv(OUT / 'place_pull_bins.csv', index=False, float_format='%.4g'); return P


if __name__ == '__main__':
    heading_bins(); station_axis(); P = place_bins()
    print(P.round(2).to_string())
    h = pd.read_csv(OUT / 'heading_bins.csv'); print(h[h.zone == 'all'].round(3).to_string())
