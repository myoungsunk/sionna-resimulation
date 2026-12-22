"""Stage 1B: nadir harmonics, eq.(4) residuals, model comparison, 180-deg symmetry, 22-station extension.
Inputs: C6 release inputs/poses.csv, inputs/polarization.csv (PRIMARY, unchanged). Equal pose weights as in the paper.
Usage: python -I stage1b.py <C6 dir> <out dir>"""
import sys, json, numpy as np, pandas as pd
from scipy.optimize import least_squares
from scipy import stats
C6, OUT = sys.argv[1], sys.argv[2]
rng = np.random.default_rng(20261222)
P = pd.read_csv(f'{C6}/inputs/poses.csv'); T = pd.read_csv(f'{C6}/inputs/polarization.csv')
NADIR = 'R5/campaign_p012/P001'

def X(psi, orders):            # psi rad; orders: list of harmonic orders
    cols = [np.ones_like(psi)]
    for k in orders: cols += [np.cos(k*psi), np.sin(k*psi)]
    return np.column_stack(cols)

def lsq(psi, s, orders):
    A = X(psi, orders); b, *_ = np.linalg.lstsq(A, s, rcond=None); return b, A@b

def amp(b, orders, k):
    i = 1 + 2*orders.index(k); return float(np.hypot(b[i], b[i+1]))

def metrics(s, f):
    e = s - f
    return dict(RMSE=float(np.sqrt(np.mean(e**2))), MAE=float(np.mean(np.abs(e))), P95=float(np.percentile(np.abs(e), 95)),
                MAX=float(np.max(np.abs(e))), R2=float(1 - np.sum(e**2)/np.sum((s - s.mean())**2)))

def cv(psi, s, fitfun, block=1):
    """leave-block-out CV in heading order (block contiguous poses)."""
    o = np.argsort(psi); n = len(psi); pred = np.empty(n)
    for st in range(0, n, block):
        te = o[st:st+block]; tr = np.setdiff1d(np.arange(n), te)
        pred[te] = fitfun(psi[tr], s[tr], psi[te])
    return float(np.sqrt(np.mean((s - pred)**2)))

def harm_fit(orders):
    def f(pt, st, pe):
        b, _ = lsq(pt, st, orders); return X(pe, orders) @ b
    return f

# eq.(1)-(2) at nadir: s=(Q+ - Q-)/(Q+ + Q-), Q+=(1+g)(1+rp cos2(psi-fp)), Q-=(1-g)(1-rm cos2(psi-fm))
def nl_model(th, psi):
    g, rp, rm, fp, fm = th
    qp = (1+g)*(1+rp*np.cos(2*(psi-fp))); qm = (1-g)*(1-rm*np.cos(2*(psi-fm)))
    return (qp-qm)/(qp+qm)

def nl_fit(psi, s, th0=None):
    if th0 is None:
        b, _ = lsq(psi, s, [2]); ph = 0.5*np.arctan2(b[2], b[1])
        th0 = [b[0], 0.9, 0.9, ph, ph]
    best = None
    for d in (0, 0.2, -0.2):
        r = least_squares(lambda th: nl_model(th, psi)-s, np.array(th0)+[0, 0, 0, d, -d],
                          bounds=([-0.99, 0, 0, -np.pi, -np.pi], [0.99, 1, 1, np.pi, np.pi]))
        if best is None or r.cost < best.cost: best = r
    return best.x
def nl_cvfun(pt, st, pe): return nl_model(nl_fit(pt, st), pe)

# ---------------- nadir ----------------
n = P[P.station == NADIR].sort_values('psi_deg'); psi = np.deg2rad(n.psi_deg.values); s = n.s_PRIMARY.values
psi_nom = np.deg2rad(np.round(n.psi_deg.values/10)*10)
rows = []; out = {}
b3, f3 = lsq(psi, s, [2]); b5, f5 = lsq(psi, s, [2, 4]); th = nl_fit(psi, s); fnl = nl_model(th, psi)
models = {'ideal cos2psi (eq.3, rho=1, psi_a=0)': (np.cos(2*psi), 0, None),
          'eq.(4) 3-coef': (f3, 3, harm_fit([2])),
          '2psi+4psi harmonic': (f5, 5, harm_fit([2, 4])),
          'eq.(1)-(2) nonlinear': (fnl, 5, nl_cvfun)}
for name, (f, k, ff) in models.items():
    r = dict(model=name, free_coef=k, **metrics(s, f))
    if ff is not None:
        r['CV_LOO_RMSE'] = cv(psi, s, ff, 1); r['CV_block3_RMSE'] = cv(psi, s, ff, 3); r['CV_block6_RMSE'] = cv(psi, s, ff, 6)
        sse = np.sum((s-f)**2); r['AICc'] = float(36*np.log(sse/36) + 2*k + 2*k*(k+1)/(36-k-1))
    rows.append(r)
# nominal-angle sensitivity for eq.(4)
bn, fn = lsq(psi_nom, s, [2]); rows.append(dict(model='eq.(4) 3-coef, nominal 10-deg grid', free_coef=3, **metrics(s, fn)))
mt = pd.DataFrame(rows); mt.to_csv(f'{OUT}/P1_P3_nadir_models.csv', index=False)

sse3 = np.sum((s-f3)**2); sse5 = np.sum((s-f5)**2)
F = ((sse3-sse5)/2)/(sse5/(36-5)); pF = 1-stats.f.cdf(F, 2, 31)
A2 = amp(b5, [2, 4], 2); A4 = amp(b5, [2, 4], 4)
# full Fourier to order 6 (odd orders = 180-deg asymmetry)
orders = [1, 2, 3, 4, 5, 6]; bF, fF = lsq(psi, s, orders)
spec = {f'A{k}': amp(bF, orders, k) for k in orders}
# bootstraps for A4/A2
def r42(pp, ss):
    b, _ = lsq(pp, ss, [2, 4]); return amp(b, [2, 4], 4), amp(b, [2, 4], 2)
B = 4000
boot_pose = np.array([r42(psi[i], s[i]) for i in (rng.integers(0, 36, 36) for _ in range(B))])
# txn cluster bootstrap: resample transactions within each pose (measurement noise only)
t = T[T.pose_row.isin(n.pose_row)]; groups = [t[t.pose_row == pr].s.values for pr in n.pose_row]
boot_txn = np.array([r42(psi, np.array([rng.choice(g, len(g)).mean() for g in groups])) for _ in range(2000)])
# null: no 4psi (3-coef fit + resampled pose residuals) -> noise-floor A4
res3 = s - f3
null = np.array([r42(psi, f3 + rng.choice(res3, 36))[0] for _ in range(B)])
# measurement-noise-only null: 3-coef curve + txn-resampled noise around pose means
dev = [g - g.mean() for g in groups]
null_txn = np.array([r42(psi, f3 + np.array([rng.choice(d, len(d)).mean() for d in dev]))[0] for _ in range(2000)])
ci = lambda a: [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]
eta = float(np.hypot(b3[1], b3[2])); psi0 = float(np.rad2deg(0.5*np.arctan2(b3[2], b3[1])))
out['nadir'] = dict(poses=36, txn=int(len(t)), eq4_coef=dict(c0=b3[0], a2=b3[1], b2=b3[2], eta=eta, psi0_deg=psi0),
    stored_C6=dict(c0=-0.0167171365612174, a2=0.9177396212854794, b2=0.1313902980787507),
    harm5_coef=dict(c0=b5[0], a2=b5[1], b2=b5[2], a4=b5[3], b4=b5[4]), A2=A2, A4=A4, R42=A4/A2,
    R42_CI95_pose_bootstrap=ci(boot_pose[:, 0]/boot_pose[:, 1]), A4_CI95_pose_bootstrap=ci(boot_pose[:, 0]),
    R42_CI95_txn_bootstrap=ci(boot_txn[:, 0]/boot_txn[:, 1]),
    A4_null_noise_floor_pose_resid_p95=float(np.percentile(null, 95)), p_A4_vs_pose_resid_null=float(np.mean(null >= A4)),
    A4_null_meas_noise_only_p95=float(np.percentile(null_txn, 95)), p_A4_vs_meas_noise_null=float(np.mean(null_txn >= A4)),
    F_test_4psi=dict(F=float(F), df=[2, 31], p=float(pF), dSSE=float(sse3-sse5), dSSE_frac_of_SSE3=float((sse3-sse5)/sse3)),
    fourier_order6=spec, nonlinear_theta=dict(g=th[0], rho_p=th[1], rho_m=th[2], phi_p_deg=float(np.rad2deg(th[3])), phi_m_deg=float(np.rad2deg(th[4]))))
# nonlinear model's implied A4/A2 (dense grid)
pg = np.linspace(0, 2*np.pi, 721, endpoint=False); bg, _ = lsq(pg, nl_model(th, pg), [2, 4, 6])
out['nadir']['nonlinear_implied'] = dict(A2=amp(bg, [2, 4, 6], 2), A4=amp(bg, [2, 4, 6], 4), A6=amp(bg, [2, 4, 6], 6), R42=amp(bg, [2, 4, 6], 4)/amp(bg, [2, 4, 6], 2))

# ---------------- P4: noise vs model mismatch ----------------
sd = np.array([g.std(ddof=1) for g in groups]); nn = np.array([len(g) for g in groups])
lag1 = []
for pr in n.pose_row:
    v = t[t.pose_row == pr].sort_values('txn').s.values; v = v - v.mean(); lag1.append(np.sum(v[1:]*v[:-1])/np.sum(v*v))
r1 = float(np.median(lag1)); neff = nn*(1-r1)/(1+r1); se = sd/np.sqrt(neff)
out['P4'] = dict(within_pose_sd_median=float(np.median(sd)), within_pose_lag1_median=r1, n_eff_median=float(np.median(neff)),
    pose_mean_SE_rms_naive=float(np.sqrt(np.mean(sd**2/nn))), pose_mean_SE_rms_ar1=float(np.sqrt(np.mean(se**2))),
    eq4_pose_resid_rms=float(np.sqrt(np.mean(res3**2))), harm5_pose_resid_rms=float(np.sqrt(np.mean((s-f5)**2))),
    resid_over_SE_eq4=float(np.sqrt(np.mean((res3/se)**2))), resid_over_SE_harm5=float(np.sqrt(np.mean(((s-f5)/se)**2))),
    systematic_var_eq4=float(max(np.mean(res3**2)-np.mean(se**2), 0)),
    note='Polarization transactions are not independent (lag-1 within pose); SE uses AR(1) effective n. dBm vs mW averaging needs per-port powers, not in C6 inputs.')
pd.DataFrame(dict(pose_row=n.pose_row.values, psi_deg=n.psi_deg.values, s=s, fit_eq4=f3, fit_harm5=f5, fit_nl=fnl, resid_eq4=res3,
                  resid_harm5=s-f5, n_txn=nn, sd_txn=sd, lag1=lag1, SE_ar1=se)).to_csv(f'{OUT}/P1_P5_nadir_poses.csv', index=False)

# ---------------- P5: 180-deg symmetry ----------------
deg = n.psi_deg.values; pairs = []
for i in range(36):
    j = np.argmin(np.abs(((deg - (deg[i]+180)) + 180) % 360 - 180))
    if i < j or True:
        dpsi = ((deg[j]-deg[i]-180)+180) % 360 - 180
        # correct for the actual angle offset with the even (pi-periodic) part of the order-6 fit
        even = lambda p: X(np.atleast_1d(p), orders)[:, [0]+[1+2*orders.index(k)+q for k in (2, 4, 6) for q in (0, 1)]] @ bF[[0]+[1+2*orders.index(k)+q for k in (2, 4, 6) for q in (0, 1)]]
        corr = float(even(np.deg2rad(deg[j]))[0] - even(np.deg2rad(deg[i]+180))[0])
        pairs.append(dict(psi_i=deg[i], psi_j=deg[j], dpsi_from_180=dpsi, s_i=s[i], s_j=s[j], e_pi_raw=s[i]-s[j], e_pi_corrected=s[i]-(s[j]-corr)))
pe = pd.DataFrame(pairs).drop_duplicates(subset=['psi_i']); pe.to_csv(f'{OUT}/P5_nadir_180_pairs.csv', index=False)
odd = np.sqrt(sum(spec[f'A{k}']**2 for k in (1, 3, 5))); evn = np.sqrt(sum(spec[f'A{k}']**2 for k in (2, 4, 6)))
out['P5'] = dict(pairs=int(len(pe)), e_pi_raw_rms=float(np.sqrt(np.mean(pe.e_pi_raw**2))), e_pi_corr_rms=float(np.sqrt(np.mean(pe.e_pi_corrected**2))),
    e_pi_corr_max=float(pe.e_pi_corrected.abs().max()), odd_harm_amp=float(odd), even_harm_amp=float(evn), odd_over_even=float(odd/evn),
    expected_e_pi_rms_from_meas_noise=float(np.sqrt(2)*np.sqrt(np.mean(se**2))))

# ---------------- P6: 26 sweeps / 22 stations ----------------
sw = pd.read_csv(f'{C6}/calibration/sweeps_26.csv')
def station_rows(key, frame, dx):
    pp = np.deg2rad(frame.psi_deg.values); ss = frame.s_PRIMARY.values; m = len(ss)
    b3_, f3_ = lsq(pp, ss, [2]); b5_, f5_ = lsq(pp, ss, [2, 4])
    s3 = np.sum((ss-f3_)**2); s5 = np.sum((ss-f5_)**2); Fv = ((s3-s5)/2)/(s5/(m-5))
    nul = np.array([r42(pp, f3_ + rng.choice(ss-f3_, m))[0] for _ in range(1000)])
    return dict(unit=key, dx_m=dx, abs_dx_m=abs(dx), poses=m, A2=amp(b5_, [2, 4], 2), A4=amp(b5_, [2, 4], 4), R42=amp(b5_, [2, 4], 4)/amp(b5_, [2, 4], 2),
        eta_eq4=float(np.hypot(b3_[1], b3_[2])), RMSE_eq4=float(np.sqrt(s3/m)), RMSE_harm5=float(np.sqrt(s5/m)),
        CV_LOO_eq4=cv(pp, ss, harm_fit([2])), CV_LOO_harm5=cv(pp, ss, harm_fit([2, 4])),
        CV_block3_eq4=cv(pp, ss, harm_fit([2]), 3), CV_block3_harm5=cv(pp, ss, harm_fit([2, 4]), 3),
        F_4psi=float(Fv), p_F=float(1-stats.f.cdf(Fv, 2, m-5)), A4_null_p95=float(np.percentile(nul, 95)), p_A4_null=float(np.mean(nul >= amp(b5_, [2, 4], 4))),
        zone='Nadir' if abs(dx) < 1e-6 else ('Near' if abs(dx) < 0.8 else ('Mid' if abs(dx) < 2.0 else 'Far')))
st_sweep = pd.DataFrame([station_rows(r.station, P[P.station == r.station], r.dx) for r in sw.itertuples()])
st_sweep.to_csv(f'{OUT}/P6_sweeps_26.csv', index=False)
# merged 22 stations (gap < 0.05 m along dx, as in the C6 calibration)
sw2 = sw.sort_values('dx').reset_index(drop=True); grp = [0]
for i in range(1, len(sw2)): grp.append(grp[-1] + (1 if sw2.dx[i]-sw2.dx[i-1] >= 0.05 else 0))
sw2['g'] = grp; merged = []
for g, d in sw2.groupby('g'):
    fr = P[P.station.isin(d.station)]; merged.append(station_rows('+'.join(d.station), fr, float(d.dx.mean())))
st22 = pd.DataFrame(merged); st22.to_csv(f'{OUT}/P6_stations_22.csv', index=False)
z = st_sweep.groupby('zone').agg(sweeps=('unit', 'size'), R42_median=('R42', 'median'), R42_max=('R42', 'max'), A4_median=('A4', 'median'),
    A2_median=('A2', 'median'), RMSE_eq4_median=('RMSE_eq4', 'median'), RMSE_harm5_median=('RMSE_harm5', 'median'),
    CV_LOO_eq4_median=('CV_LOO_eq4', 'median'), CV_LOO_harm5_median=('CV_LOO_harm5', 'median'),
    CV_block3_eq4_median=('CV_block3_eq4', 'median'), CV_block3_harm5_median=('CV_block3_harm5', 'median'),
    n_p_F_lt_0p05=('p_F', lambda v: int((v < 0.05).sum())), n_harm5_CVblock3_better=('CV_block3_harm5', 'size'))
z['n_harm5_CVblock3_better'] = st_sweep.assign(b=st_sweep.CV_block3_harm5 < st_sweep.CV_block3_eq4).groupby('zone').b.sum()
z = z.reindex(['Nadir', 'Near', 'Mid', 'Far']); z.to_csv(f'{OUT}/P6_zone_summary.csv')
out['P6_note'] = 'Zones by |dx| of each sweep. R42 grows when A2 is small, so A4 is reported too. Eq.(5) is derived at nadir; off-nadir rows test only the empirical 3-coef form.'
json.dump(out, open(f'{OUT}/stage1b_summary.json', 'w'), indent=2, default=float)
print(mt.to_string()); print(json.dumps(out, indent=1, default=float)); print(z.to_string())
