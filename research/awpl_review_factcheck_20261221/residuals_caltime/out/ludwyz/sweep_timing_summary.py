"""Summarise measured station-sweep timing (R5, 2026-12-04..06) from out/sweep_pose_times.csv.
usage: python scripts/sweep_timing_summary.py out/sweep_pose_times.csv out/sweep_timing_summary.csv"""
import sys
import pandas as pd
src, dst = sys.argv[1:3]
d = pd.read_csv(src)
d = d[d.campaign != 'campaign_superseded'].copy()
d['capture_s'] = (d.t1_us - d.t0_us) / 1e6
d = d.sort_values(['campaign', 'boot', 't0_us'])
d['gap_s'] = d.groupby(['campaign', 'boot']).t0_us.diff() / 1e6
same = d.station.eq(d.station.shift()) & d.campaign.eq(d.campaign.shift())
st = (d.groupby(['campaign', 'station', 'boot'])
        .agg(n_pose=('angle_deg', 'size'), t0=('t0_us', 'min'), t1=('t1_us', 'max')).reset_index())
st['dur_min'] = (st.t1 - st.t0) / 6e7
full = st[st.n_pose >= 35]                      # stations swept in one boot with ~36 headings
rows = [
    ('poses_total', len(d), 'pose files (excl. superseded)'),
    ('poses_complete_frac', round((d.status == 'COMPLETE').mean(), 3), 'rf_status_final == COMPLETE'),
    ('capture_s_median', round(d.loc[d.status == 'COMPLETE', 'capture_s'].median(), 2), 'RF capture per pose (30 RESULT)'),
    ('pose_cycle_s_median', round(d.loc[same & (d.gap_s > 0), 'gap_s'].median(), 1), 'start-to-start, same station'),
    ('pose_cycle_s_p25', round(d.loc[same & (d.gap_s > 0), 'gap_s'].quantile(.25), 1), ''),
    ('pose_cycle_s_p75', round(d.loc[same & (d.gap_s > 0), 'gap_s'].quantile(.75), 1), ''),
    ('station_change_gap_s_median', round(d.loc[~same & (d.gap_s > 0), 'gap_s'].median(), 1),
     'last pose start -> next station first pose start (includes one pose cycle)'),
    ('stations_full', len(full), 'stations with >=35 poses in one boot'),
    ('station_dur_min_median', round(full.dur_min.median(), 2), 'first pose start -> last pose end'),
    ('station_dur_min_min', round(full.dur_min.min(), 2), ''),
    ('station_dur_min_max', round(full.dur_min.max(), 2), ''),
    ('poses_per_full_station_median', full.n_pose.median(), 'incl. retries'),
    ('eff_pose_s', round(60 * full.dur_min.median() / 36, 1), 'station duration / 36 nominal headings'),
]
pd.DataFrame(rows, columns=['metric', 'value', 'note']).to_csv(dst, index=False)
st.to_csv(dst.replace('.csv', '_per_station.csv'), index=False)
print(pd.DataFrame(rows, columns=['metric', 'value', 'note']).to_string(index=False))
