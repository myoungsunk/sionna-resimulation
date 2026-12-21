"""Break-even of a power-only dual-LP single-anchor deployment against range-only anchors.

Per dual-LP anchor (one coverage cell), over the horizon Y:
  C_A     = c_anchor_hw + c_install + t_commission_h * w_labor            (installed anchor, both systems)
  T_sweep = t_setup_h + n_st * n_yaw * t_pose_s/3600 + (n_st - 1) * t_move_s/3600   [h], 0 if no sweep
  C_sweep = T_sweep * (f_sup * w_labor + w_robot)
  C_cal   = t_align_h * w_labor + C_sweep * (1 + f_recal_per_year * Y)
  C_r     = c_switch + c_cable + c_ant2 + c_pcb_asm        (option S; option T uses c_trx2 + c_pcb_asm)
  dual-LP cost  = C_A + C_cal + rho * C_r
  range cost    = k_eq * C_A
  dC = (k_eq - 1) * C_A - C_cal - rho * C_r        (> 0: dual-LP cheaper)
  rho* = ((k_eq - 1) C_A - C_cal) / C_r            robots per LP anchor at break-even
  k*   = 1 + (C_cal + rho C_r) / C_A               range anchors one LP anchor must replace
usage: python scripts/breakeven.py inputs/params.csv inputs/cal_scenarios.csv out figs"""
import sys, os
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt

pfile, sfile, out, figd = sys.argv[1:5]
P = pd.read_csv(pfile).set_index('key')
S = pd.read_csv(sfile)
base = P['value'].astype(float).to_dict()

def cost(p, sc, option='S'):
    C_A = p['c_anchor_hw'] + p['c_install'] + p['t_commission_h'] * p['w_labor']
    n_st, n_yaw = int(sc['n_station']), int(sc['n_yaw'])
    T = 0.0 if n_st == 0 else p['t_setup_h'] + n_st * n_yaw * p['t_pose_s'] / 3600 + (n_st - 1) * p['t_move_s'] / 3600
    C_sweep = T * (p['f_sup'] * p['w_labor'] + p['w_robot'])
    n_cal = 1 + p['f_recal_per_year'] * p['horizon_y']
    C_cal = (p['t_align_h'] * p['w_labor'] if n_st > 0 else p['t_align_h'] * p['w_labor']) + C_sweep * n_cal
    C_r = (p['c_switch'] + p['c_cable'] + p['c_ant2'] + p['c_pcb_asm']) if option == 'S' else (p['c_trx2'] + p['c_pcb_asm'])
    dC = (p['k_eq'] - 1) * C_A - C_cal - p['rho_robot'] * C_r
    rho_star = ((p['k_eq'] - 1) * C_A - C_cal) / C_r
    k_star = 1 + (C_cal + p['rho_robot'] * C_r) / C_A
    return dict(C_A=C_A, T_sweep_h=T, C_sweep=C_sweep, n_cal=n_cal, C_cal=C_cal, C_r=C_r, dC=dC, rho_star=rho_star, k_star=k_star)

def with_sc(p, sc):
    q = dict(p)
    for k in ('t_pose_s', 't_move_s', 'f_sup'):
        q[k] = float(sc[k])
    return q

# 1. scenario table (reference parameters)
rows = []
for _, sc in S.iterrows():
    for opt in ('S', 'T'):
        r = cost(with_sc(base, sc), sc, opt)
        rows.append(dict(scenario=sc.scenario, label=sc.label, robot_option=opt, n_station=sc.n_station, n_yaw=sc.n_yaw,
                         heading_rmse_deg=sc.heading_rmse_deg, heading_status=sc.heading_status, **{k: round(v, 3) for k, v in r.items()}))
tab = pd.DataFrame(rows)
tab.to_csv(os.path.join(out, 'scenario_costs.csv'), index=False)

# 2. rho* vs k_eq per scenario (option S)
ks = np.linspace(1, 4, 61)
curves = []
for _, sc in S.iterrows():
    for k in ks:
        p = with_sc(base, sc); p['k_eq'] = k
        r = cost(p, sc)
        curves.append(dict(scenario=sc.scenario, k_eq=k, rho_star=r['rho_star']))
cv = pd.DataFrame(curves); cv.to_csv(os.path.join(out, 'rho_star_vs_k.csv'), index=False)
blues = ['#08306b', '#1f4e79', '#2e75b6', '#5b9bd5', '#9dc3e6', '#bdd7ee', '#7f7f7f']
fig, ax = plt.subplots(figsize=(6.4, 4))
for c, (_, sc) in zip(blues, S.iterrows()):
    g = cv[cv.scenario == sc.scenario]
    ax.plot(g.k_eq, g.rho_star, color=c, lw=2 if sc.heading_status == 'EKF_MEASURED' else 1.4,
            ls='-' if sc.heading_status == 'EKF_MEASURED' else '--', label=sc.label)
ax.axhline(0, color='k', lw=.8)
ax.set_xlabel('k_eq: range anchors replaced by one dual-LP anchor (task 3)')
ax.set_ylabel('break-even robots per dual-LP anchor')
ax.set_yscale('symlog', linthresh=10); ax.grid(alpha=.3)
ax.set_title('Dual-LP cheaper below each line (reference prices)', fontsize=10)
ax.legend(fontsize=7, frameon=False, loc='upper left'); fig.tight_layout()
fig.savefig(os.path.join(figd, 'breakeven_rho_vs_k.png'), dpi=200); plt.close(fig)

# 3. k* vs installed anchor cost (rho fixed)
CA = np.linspace(150, 2500, 95)
fig, ax = plt.subplots(figsize=(6.4, 4))
kk = []
for c, (_, sc) in zip(blues, S.iterrows()):
    p = with_sc(base, sc); r0 = cost(p, sc)
    other = r0['C_cal'] + p['rho_robot'] * r0['C_r']
    kst = 1 + other / CA
    kk += [dict(scenario=sc.scenario, C_A=a, k_star=b) for a, b in zip(CA, kst)]
    ax.plot(CA, kst, color=c, lw=2 if sc.heading_status == 'EKF_MEASURED' else 1.4,
            ls='-' if sc.heading_status == 'EKF_MEASURED' else '--', label=sc.label)
pd.DataFrame(kk).to_csv(os.path.join(out, 'k_star_vs_anchor_cost.csv'), index=False)
ref_CA = cost(base, S.iloc[0])['C_A']
ax.axvline(ref_CA, color='r', lw=.8); ax.text(ref_CA, 0.02, ' reference', color='r', fontsize=7, transform=ax.get_xaxis_transform())
ax.set_xlabel('installed cost of one anchor C_A [USD] (hardware + install + commissioning)')
ax.set_ylabel('k*: needed range anchors per dual-LP anchor')
ax.set_ylim(1, 6); ax.grid(alpha=.3); ax.legend(fontsize=7, frameon=False)
ax.set_title(f'rho = {base["rho_robot"]:g} robots per anchor, {base["horizon_y"]:g} y, recal {base["f_recal_per_year"]:g}/y', fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(figd, 'kstar_vs_anchor_cost.png'), dpi=200); plt.close(fig)

# 4. tornado on dC for the reference scenario
ref_sc = S.set_index('scenario').loc['CAL_T3_36'].copy(); ref_sc['scenario'] = 'CAL_T3_36'
p0 = with_sc(base, ref_sc); d0 = cost(p0, ref_sc)['dC']
tor = []
for key in P.index:
    if key in ('c_trx2', 'H_ref_m', 'elev_min_deg'):
        continue
    lo, hi = float(P.loc[key, 'low']), float(P.loc[key, 'high'])
    if lo == hi:
        continue
    vals = []
    for v in (lo, hi):
        p = dict(p0); p[key] = v
        vals.append(cost(p, ref_sc)['dC'])
    tor.append(dict(param=key, status=P.loc[key, 'status'], low=lo, high=hi, dC_low=vals[0], dC_high=vals[1], swing=abs(vals[1] - vals[0])))
tor = pd.DataFrame(tor).sort_values('swing'); tor.to_csv(os.path.join(out, 'tornado_dC_T3_36.csv'), index=False)
fig, ax = plt.subplots(figsize=(6.4, 4.4))
for i, r in enumerate(tor.itertuples()):
    ax.barh(i, r.dC_low - d0, left=d0, color='#9dc3e6'); ax.barh(i, r.dC_high - d0, left=d0, color='#1f4e79')
ax.set_yticks(range(len(tor))); ax.set_yticklabels([f'{a} [{s}]' for a, s in zip(tor.param, tor.status)], fontsize=7)
ax.axvline(d0, color='k', lw=.8); ax.axvline(0, color='r', lw=.8)
ax.set_xlabel('dC per dual-LP anchor [USD], >0: dual-LP cheaper\nlight bar = param low, dark bar = param high', fontsize=8)
ax.set_title(f'T3 7 st x 36, reference dC = {d0:,.0f} USD', fontsize=10); ax.grid(alpha=.3, axis='x')
fig.tight_layout(); fig.savefig(os.path.join(figd, 'tornado_dC_T3_36.png'), dpi=200); plt.close(fig)

# 5. calibration effort vs heading (measured EKF points)
m = tab[(tab.robot_option == 'S')]
fig, ax = plt.subplots(figsize=(6.4, 3.8))
off = {'CAL_T2_36': (4, -10), 'CAL_T3_36': (-30, -14)}
for _, r in m.iterrows():
    if r.heading_status == 'EKF_MEASURED':
        ax.plot(r.T_sweep_h, r.heading_rmse_deg, 'o', color='#1f4e79')
        ax.annotate(r.label, (r.T_sweep_h, r.heading_rmse_deg), fontsize=7, xytext=off.get(r.scenario, (4, 4)), textcoords='offset points')
ax.axhline(9.93, color='#7f7f7f', ls='--', lw=1); ax.text(0.55, 9.55, 'H0 (DR only) 9.93 deg', fontsize=7, color='#7f7f7f')
for i, (_, r) in enumerate(m[m.heading_status == 'NOT_RUN'].iterrows()):
    if r.n_station > 0:
        ax.axvline(r.T_sweep_h, color='#9dc3e6', ls=':', lw=1)
        ax.text(r.T_sweep_h, 7.6 - 1.3 * i, ' ' + r.label + '\n (EKF not run)', fontsize=6, color='#2e75b6')
ax.set_xscale('log'); ax.set_xlim(0.5, 25); ax.set_xlabel('sweep time per anchor [h] (log)'); ax.set_ylabel('H2 heading RMSE, mean of 8 drives [deg]')
ax.set_ylim(0, 11); ax.grid(alpha=.3); fig.tight_layout(); fig.savefig(os.path.join(figd, 'sweep_time_vs_heading.png'), dpi=200); plt.close(fig)

# 6. usable area per anchor under elevation similarity (ASSUMED scaling beyond measured 3.3 m)
el = base['elev_min_deg']
cov = []
for Hrel in (1.335, 2.0, 2.5, 4.0, 6.0):
    R = Hrel / np.tan(np.radians(el))
    cov.append(dict(H_anchor_above_tag_m=Hrel, R_usable_m=round(R, 2), corridor_1p92m_m2=round(2 * R * 1.92, 1),
                    aisle_3m_m2=round(2 * R * 3.0, 1), open_disc_m2=round(np.pi * R ** 2, 1),
                    status='MEASURED_EXTENT (data ends here, lower bound)' if Hrel == 1.335 else 'ASSUMED (same elevation limit)'))
pd.DataFrame(cov).to_csv(os.path.join(out, 'coverage_per_anchor.csv'), index=False)

print(tab[tab.robot_option == 'S'][['scenario', 'T_sweep_h', 'C_A', 'C_cal', 'C_r', 'dC', 'rho_star', 'k_star', 'heading_rmse_deg']].round(1).to_string(index=False))
print('option T C_r', tab[tab.robot_option == 'T'].C_r.iloc[0])
print(tor[['param', 'dC_low', 'dC_high', 'swing']].round(0).tail(8).to_string(index=False))
print(pd.DataFrame(cov).to_string(index=False))

# 7. validity conditions per scenario at the reference k_eq, rho: max recal/year, max labor rate, and dC with first sweep only
cond = []
for _, sc in S.iterrows():
    p = with_sc(base, sc); r = cost(p, sc)
    budget = (p['k_eq'] - 1) * r['C_A'] - p['t_align_h'] * p['w_labor'] - p['rho_robot'] * r['C_r']
    f_star = (budget / r['C_sweep'] - 1) / p['horizon_y'] if r['C_sweep'] > 0 else np.inf
    p0 = dict(p); p0['f_recal_per_year'] = 0
    # labor rate where dC = 0 (C_A also contains commissioning labor)
    w = np.linspace(5, 300, 2951); dcs = []
    for wl in w:
        q = dict(p); q['w_labor'] = wl; dcs.append(cost(q, sc)['dC'])
    dcs = np.array(dcs); w_star = w[np.argmax(dcs < 0)] if (dcs < 0).any() else np.inf
    cond.append(dict(scenario=sc.scenario, label=sc.label, T_sweep_h=round(r['T_sweep_h'], 2), C_sweep=round(r['C_sweep'], 0),
                     dC_ref=round(r['dC'], 0), dC_first_sweep_only=round(cost(p0, sc)['dC'], 0),
                     max_recal_per_year=round(f_star, 2), max_labor_usd_h=w_star, rho_star=round(r['rho_star'], 1), k_star=round(r['k_star'], 2)))
cond = pd.DataFrame(cond); cond.to_csv(os.path.join(out, 'validity_conditions.csv'), index=False)
print(cond.to_string(index=False))
