"""Compare rerun vs stored outputs and recompute the scenario arithmetic from the input CSVs (no import of breakeven.py)."""
import csv, glob, hashlib, os, sys
import numpy as np, pandas as pd, matplotlib
mi_v = matplotlib.__version__
run, inp, dst = sys.argv[1:4]
rows = []
def add(item, o, n, d, tol, why, adopted, ok): rows.append([item, o, n, d, tol, why, adopted, 'MATCH' if ok else 'MISMATCH'])
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
norm = lambda p: open(p, 'rb').read().replace(b'\r\n', b'\n')
for a in sorted(glob.glob('original_out/*')) + sorted(glob.glob('original_figs/*')):
    sub = 'out' if 'original_out' in a else 'figs'; f = os.path.basename(a); b = f'{run}/{sub}/{f}'
    if f.endswith('.csv'):
        x, y = pd.read_csv(a), pd.read_csv(b)
        ok = x.shape == y.shape and list(x.columns) == list(y.columns)
        add(f'out/{f}:shape', x.shape, y.shape, '', 'exact', '', 'rerun', ok)
        if not ok: continue
        for c in x.columns:
            if pd.api.types.is_numeric_dtype(x[c]) and pd.api.types.is_numeric_dtype(y[c]):
                u, v = x[c].to_numpy(float), y[c].to_numpy(float)
                same = (u == v) | (np.isnan(u) & np.isnan(v))
                with np.errstate(invalid='ignore'): d = np.where(same, 0, np.abs(u - v))
                m = float(d.max()); add(f'out/{f}:{c}', f'n={len(u)}', f'n={len(v)}', m, 1e-9, '', 'rerun', m <= 1e-9)
            else:
                k = int((x[c].fillna('') != y[c].fillna('')).sum()); add(f'out/{f}:{c}', 'text', 'text', k, 'exact', '', 'rerun', k == 0)
    raw = sha(a) == sha(b); lf = norm(a) == norm(b)
    if f.endswith('.png'):
        import matplotlib.image as mi
        p, q = mi.imread(a), mi.imread(b); px = float(np.abs(p - q).max()) if p.shape == q.shape else 'shape differs'
        add(f'figs/{f}:max_pixel_diff', p.shape, q.shape, px, 0, '' if px == 0 else 'matplotlib 3.11.2 original vs '+mi_v+' rerun; font and layout', 'rerun', px == 0)
    else:
        add(f'out/{f}:bytes_LF_normalised', sha(a), sha(b), '', 'exact', '' if raw else ('CRLF line endings only' if lf else 'content bytes differ; see numeric rows for max abs diff'), 'rerun', lf)

P = {r['key']: float(r['value']) for r in csv.DictReader(open(f'{inp}/params.csv'))}
S = {r['scenario']: r for r in csv.DictReader(open(f'{inp}/cal_scenarios.csv'))}
st = pd.read_csv('original_out/scenario_costs.csv'); st = st[st.robot_option == 'S'].set_index('scenario')
CA = P['c_anchor_hw'] + P['c_install'] + P['t_commission_h'] * P['w_labor']
CR = P['c_switch'] + P['c_cable'] + P['c_ant2'] + P['c_pcb_asm']; al = P['t_align_h'] * P['w_labor']
ncal = 1 + P['f_recal_per_year'] * P['horizon_y']
H, D, R = {}, {}, {}
for s, r in S.items():
    n, y, tp, tm, f = (float(r[k]) for k in ('n_station', 'n_yaw', 't_pose_s', 't_move_s', 'f_sup'))
    H[s] = 0 if n == 0 else P['t_setup_h'] + (n * y * tp + (n - 1) * tm) / 3600
    R[s] = f * P['w_labor'] + P['w_robot']; D[s] = (P['k_eq'] - 1) * CA - al - H[s] * R[s] * ncal - P['rho_robot'] * CR
    for nm, o, v in (('T_sweep_h', st.T_sweep_h[s], H[s]), ('dC', st.dC[s], D[s])):
        add(f'arith:{s}:{nm}', o, round(v, 6), abs(o - v), 0.0005001, f'inputs used: t_pose={tp}s t_move={tm}s f_sup={f} rate={R[s]}USD/h', 'recomputed', abs(o - v) <= 0.0005001)
lim = (1099 - 5 * 21.58 - 12.5) / 6; lim2 = ((P['k_eq'] - 1) * CA - P['rho_robot'] * CR - al) / ncal
over = (H['CAL_T4_36'] * 60 - lim2 / 55 * 60) * 60
def g(item, guide, v, tol): add('guide:' + item, guide, round(v, 6), abs(guide - v), tol, '', 'recomputed', abs(guide - v) <= tol + 1e-9)
g('limit_formula_USD', 163.10, lim, .005); g('limit_from_inputs_USD', 163.10, lim2, .005); g('limit_minutes_at_55', 177.93, lim2 / 55 * 60, .005)
g('CAL_T4_excess_s (3m32s)', 212, over, .5)
for s, h, d in (('CAL_S26_36', 13.88, -3603), ('CAL_T3_36', 4.06, -361), ('CAL_T4_36', 3.02, -19), ('CAL_T3_9', 1.66, 429)):
    g(s + ':hours', h, H[s], .005); g(s + ':net_saving_USD', d, D[s], .5)
csv.writer(open(dst, 'w', newline='', encoding='utf-8')).writerows([['item','original','rerun','diff','tolerance','mismatch_reason','adopted','status']] + rows)
print(len(rows), 'rows'); [print(r) for r in rows if r[-1] != 'MATCH' or r[0].startswith(('arith', 'guide')) or 'bytes' in r[0] or 'pixel' in r[0]]
