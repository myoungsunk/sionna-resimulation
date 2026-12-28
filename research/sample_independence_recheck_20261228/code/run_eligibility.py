"""eligibility.py on the eight measured drives and on LF, LR (24 Dec, 0 deg). Times and logs only; no heading error is computed.
usage: run_eligibility.py <folder with run_lf2 and run_lr1 unpacked>
The eight drives were never 0 deg drives and all ran before the rules, so the date item is shown apart and not used in 'without date'."""
import sys, json, csv; from pathlib import Path; from datetime import datetime, timezone
import numpy as np, pandas as pd, eligibility as E
OUT = Path(__file__).resolve().parents[1]/'results'; I = '/home/user/w/c6x/inputs_r30/'; C6 = '/home/user/w/research/awpl_c6_range_error_20261217/inputs/'
CK = {k['drive']: k for k in map(json.loads, (OUT/'clock_errors.txt').read_text().splitlines())}
# segments done / planned, completion record, RF to the end. Sources: clock_check/README_KO.md in data/r30-map-reference-20261214, README.md and RECOVERY.json in data/b-c2-r13-20261211, exit.json of each drive
D = dict(Loop=('b_loop3_rf', 'b_loop3', 46, 46, None, True), Zigzag=(C6+'Zigzag.npz', 'C2', 17, 99, False, None), B=('B_box', 'B', 27, 46, False, True), b_seam055=('b_seam055_rf', 'b_seam055', 20, 20, True, True),
         c2a=('c2a_rf', 'c2a', 27, 27, True, True), c2s=('c2s_rf', 'c2s', 25, 25, True, True), c2orig=('c2orig_rf', 'c2orig', 20, 99, False, True), c2t=('c2t_rf', 'c2t', 15, 32, False, True))
R = []; L = {}
def add(n, r):
    q = {i['item']: '' for i in r['items']}
    for i in r['items']: q[i['item']] += ('; ' if q[i['item']] else '')+f"{i['status']}: {i['detail']}"
    s = {i['status'] for i in r['items'] if i['item'] != E.DATE}; R.append({'drive': n, 'verdict': r['verdict'], 'without date': E.OUT if E.OUT in s else E.ASK if E.ASK in s else E.PASS, **q})
for n, (p, c, d, k, done, rf) in D.items():
    with np.load(p if '/' in p else I+p+'.npz', allow_pickle=False) as z: U, X, T = z['U'], z['X'], z['Tr']
    L[n] = dict(started=datetime.fromtimestamp(X[0, 0]+CK[c]['wall_minus_mono']*1e-9, timezone.utc).isoformat(), segments_done=d, segments_planned=k, route_complete=done, rf_complete=rf, line_error_ns=CK[c]['line_error_ns'], wall_step_ns=CK[c]['wall_step_ns']); add(n, E.check(U, X, T, L[n]))
with np.load(C6+'Loop.npz', allow_pickle=False) as z: add('Loop (older reference file)', E.check(z['U'], z['X'][z['X'][:, 0] >= z['win'][0]], z['Tr'], L['Loop']))
for n, d in (('LF', 'run_lf2'), ('LR', 'run_lr1')):
    d = next(p.parent.parent for p in Path(sys.argv[1], d).glob('*/F6_execute_E1/collection/capture')); c = d/'collection/capture'; L[n] = E.log_from_run(d)
    t = [int(r['t_begin_mono_ns'])*1e-9 for r in csv.DictReader(open(c/'rf_stream/route_001/uwb_times.csv'))]; w = (t[0], t[-1]); u = np.array([json.loads(l)['source_mono'] for l in open(c/'rf_odom.jsonl')])
    add(n, E.check(np.c_[u, 0*u, 0*u], None, None, L[n], w)); s = np.array([r['scan_t'] for r in map(json.loads, open(c/'lidar_estimate.jsonl')) if r['kind'] == 'scan' and r['error'] is None]); g = E.gaps(s, *w); print(n, 'on-board LiDAR fits (not the reference): stretches over .5 s', sum(x[2] > .5 for x in g), 'longest', round(max(x[2] for x in g), 2), 's')
q = pd.DataFrame(R); q.to_csv(OUT/'eligibility_drives.csv', index=False); (OUT/'eligibility_logs.json').write_text(json.dumps(L, ensure_ascii=False, indent=1)); pd.set_option('display.width', 250, 'display.max_colwidth', 90); print(q.set_index('drive').T.to_string())
