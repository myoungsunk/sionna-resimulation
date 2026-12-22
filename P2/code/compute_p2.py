"""P2 step 1: L3 heading observation on the (r, phi, psi) grid and on the B/C2 poses. Calls meas_ffd_forward only (read only).
usage, from the research folder: python -B P2/code/compute_p2.py   -> P2/runs/{grid_l3.npz, traj_*.csv, compute.json}"""
import hashlib, json, platform, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[2]; REPO = ROOT.parents[1]
sys.path[:0] = [str(REPO), str(ROOT / 'P1/code')]
import meas_ffd_forward as mf
import pol_model as pm

OUT, t0, IN = {}, time.time(), []
D = np.degrees
def use(p): IN.append(Path(p)); return IN[-1]
Z = REPO / 'deliverables/AWPL_3ZONE_GITHUB_20261210/payload'
B = [use(REPO / f'artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/{p}_bank.npz') for p in mf.PORTS]
fw = mf.load_forward(use(REPO / 'deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip'), Z, bank41=(), bank257=tuple(B))   # P0 pose_levels.py call
bank, AX, AY = fw.bank, *mf.RT_ANCHOR[:2]


def q(states, anchor=mf.RT_ANCHOR):
    states = np.asarray(states, float).reshape(-1, 3)
    with ThreadPoolExecutor(8) as ex:
        return np.concatenate(list(ex.map(lambda c: bank.q_map(c, anchor), [states[i:i + 1280] for i in range(0, len(states), 1280)])))


def info(k, v): OUT[k] = v; print('%-60s %s' % (k, v), flush=True)


def derivs(S, dpsi=np.radians(1), dxy=.02):
    """central differences [s_x, s_y, s_psi]; 1 deg equals the FFD angle grid"""
    return np.stack([(q(S + e) - q(S - e)) / (2 * e.max()) for e in np.diag([dxy, dxy, dpsi])], -1)


DL = mf.C0 / (mf.FFT_LEN * 1.95e6)                                       # path length of one first-path tap [m]


def sbar(ri, F, P, n=8):
    """s averaged over the first-path tap phase: same direction, distance dithered over one tap by scaling r and h together."""
    out = 0
    for eps in ((np.arange(n) + .5) / n - .5) * DL:
        lam = 1 + eps / np.hypot(ri, mf.HEIGHT_M); an = np.array([AX, AY, mf.TAG_HEIGHT_M + mf.HEIGHT_M * lam])
        out = out + q(np.stack(np.broadcast_arrays(AX + lam * ri * np.cos(F), AY + lam * ri * np.sin(F), P), -1), an) / n
    return out.reshape(np.broadcast(F, P).shape)


# 1. same poses as P0, FFD conventions
p = pd.read_csv(use(ROOT / 'P0/runs/pose_levels/pose_levels_899.csv'))
src = pd.read_csv(use(Z / 'forward_replay_inputs/poses.csv'), float_precision='round_trip')
d = p.merge(src[['station', 'rf_dir', 'yaw_rad']], on=['station', 'rf_dir'], validate='1:1'); assert len(d) == 899
e = abs(q(d[['x_m', 'y_m', 'yaw_rad']]) - d.s_L3).max(); info('899 poses: max |s - P0 s_L3|', float(e)); assert e < 1e-6
for f, want in zip(B, (45, -45)):
    z = np.load(f); assert z['theta_deg'][0] == 0 and z['theta_deg'][-1] == 180
    ex, ey = z['e_theta'][128, 0, 180], z['e_phi'][128, 0, 180]      # theta=0, phi=0: x and y components
    ang = float(D(np.arctan2(2 * (ex * ey.conj()).real, abs(ex)**2 - abs(ey)**2) / 2)); info(f'{f.stem} boresight polarisation angle, 6.5 GHz [deg]', ang); assert abs(ang - want) < 2
info('largest theta used [deg] (bank covers 0..180, no extrapolation)', float(D(np.arctan(5 / mf.HEIGHT_M))))

# 2. grid
r, phi, psi1 = np.arange(51) / 10, np.radians(np.arange(0, 360, 5)), np.radians(np.arange(360))
R, F, P1 = np.meshgrid(r, phi, psi1, indexing='ij')
st = lambda R, F, P: np.stack([AX + R * np.cos(F), AY + R * np.sin(F), P], -1).reshape(-1, 3)
s1 = q(st(R, F, P1)).reshape(R.shape)                                  # 1 deg heading curves
info('seconds after heading curves', round(time.time() - t0)); S5 = st(R[..., ::5], F[..., ::5], P1[..., ::5]); shp = R[..., ::5].shape
h = np.radians(1)
s, a = s1[..., ::5], ((np.roll(s1, -1, 2) - np.roll(s1, 1, 2)) / (2 * h))[..., ::5]
rx, ry = [((q(S5 + e) - q(S5 - e)) / .04).reshape(shp) for e in (np.array([.02, 0, 0]), np.array([0, .02, 0]))]


sb = np.stack([sbar(ri, F[0, :, ::5], P1[0, :, ::5]) for ri in r])         # smooth in position
Fg = F[..., ::5]; s_r = np.gradient(sb, .1, axis=0); s_t = np.zeros(shp)
s_t[1:] = ((np.roll(sb, -1, 1) - np.roll(sb, 1, 1)) / (2 * np.radians(5)))[1:] / R[1:, :, ::5]
sx, sy = s_r * np.cos(Fg) - s_t * np.sin(Fg), s_r * np.sin(Fg) + s_t * np.cos(Fg)
sx[0], sy[0] = (sb[1, 0] - sb[1, 36]) / .2, (sb[1, 18] - sb[1, 54]) / .2
info('one tap in path length [m]', round(DL, 4)); info('tap-phase effect |s - sbar|: RMS, p99, max', [round(float(v), 4) for v in (np.sqrt(np.mean((s - sb)**2)), np.quantile(abs(s - sb), .99), abs(s - sb).max())])
info('seconds after tap-phase average', round(time.time() - t0))
er = []
for i in (5, 10, 20, 30, 45):                                          # grid slopes against 2 cm / 1 deg differences of sbar, and 8 against 16 dither steps
    f, p_ = Fg[i, ::7], P1[i, ::7, ::5]
    er += [abs((sbar(r[i] + .02, f, p_) - sbar(r[i] - .02, f, p_)) / .04 - s_r[i, ::7]).ravel(), abs((sbar(r[i], f + h, p_) - sbar(r[i], f - h, p_)) / (2 * h * r[i]) - s_t[i, ::7]).ravel(), abs(sbar(r[i], f, p_, 16) - sb[i, ::7]).ravel()]
for nm, k in (('radial slope [1/m]', 0), ('tangential slope [1/m]', 1), ('sbar 8 vs 16 steps', 2)): v = np.concatenate(er[k::3]); info(f'{nm}: RMS and p99 difference', [round(float(np.sqrt(np.mean(v**2))), 4), round(float(np.quantile(v, .99)), 4)]); assert np.sqrt(np.mean(v**2)) < .03
info('RMS of sbar slopes s_x, s_y [1/m]', [round(float(np.sqrt(np.mean(v**2))), 4) for v in (sx, sy)])


def power(c):
    x = c - [AX, AY, 0]; assert np.hypot(x[:, 0], x[:, 1]).max() < 5.01
    return (abs(bank._channel_tx0(c, mf.RT_ANCHOR))**2).mean(1).sum(1)


with ThreadPoolExecutor(8) as ex:                                      # band-mean Q_A+Q_B, used only for the SNR-scaled noise variant
    T = np.concatenate(list(ex.map(power, [S5[i:i + 128] for i in range(0, len(S5), 128)]))).reshape(shp)
info('seconds after grid', round(time.time() - t0))

# 3. derivative convergence on random grid points, and against the analytic Jacobian off the FFD nodes
g = np.random.default_rng(20261221); S = S5[g.choice(len(S5), 4000, replace=False)]; J = derivs(S)
for nm, k in (('0.5 deg / 1 cm', .5), ('2 deg / 4 cm', 2)):
    J2 = derivs(S, np.radians(k), .02 * k)
    info(f'derivative change with step {nm}: RMS, p99, max for [s_x, s_y, s_psi]', [[round(float(f(abs(J2 - J)[:, i])), 4) for f in (lambda v: np.sqrt(np.mean(v**2)), lambda v: np.quantile(v, .99), np.max)] for i in range(3)])
dj = abs(derivs(S, np.radians(.5)) - J)[:, 2]; info('s_psi, 0.5 vs 1 deg step: share with change > .02 / > .1', [round(float((dj > t).mean()), 4) for t in (.02, .1)]); assert (dj > .02).mean() < .02
info('RMS of [s_x, s_y, s_psi] itself', [round(float(v), 4) for v in np.sqrt((J**2).mean(0))])
S = S + g.uniform(-.01, .01, S.shape); an = bank.q_map(S, mf.RT_ANCHOR, (0, 1, 2))[1]; fd = derivs(S, 1e-6, 1e-6)
er = abs(an - fd); info('analytic Jacobian of meas_ffd_forward vs 1e-6 difference: median, p99', [float(np.median(er)), float(np.quantile(er, .99))]); assert np.quantile(er, .99) < 1e-4
dj = abs(an - derivs(S))[:, 2]; info('s_psi, 1 deg difference vs analytic: median, p90, p99', [round(float(np.quantile(dj, t)), 4) for t in (.5, .9, .99)]); assert np.quantile(dj, .9) < .05
info('position slope size, analytic (inside one tap) RMS s_x, s_y [1/m]', [round(float(v), 4) for v in np.sqrt((an[:, :2]**2).mean(0))])

# 4. RT anchor or measured anchor, same tag position
dv = abs(q(S5, mf.V4_ANCHOR).reshape(shp) - s)
info('|s(measured anchor) - s(RT anchor)|: r, RMS, max', [[float(r[i]), round(float(np.sqrt(np.mean(dv[i]**2))), 4), round(float(dv[i].max()), 4)] for i in (0, 1, 2, 5, 10, 20, 30, 50)])

np.savez_compressed(ROOT / 'P2/runs/grid_l3.npz', r_m=r, phi_deg=np.arange(0, 360, 5), psi_deg=np.arange(0, 360, 5), s=s, s_psi=a, s_x=sx, s_y=sy, s_x_raw2cm=rx, s_y_raw2cm=ry, s_tapmean=sb, power_rel=T, s_1deg=s1.astype('f4'))

# 5. drives: poses and time only (no RF columns are read)
for run in ('B', 'C2'):
    f = use(REPO / f'artifacts/F6_MEASTRAJ_RT_GITHUB_20261213/data/F6_RF_PACKAGE_MEASTRAJ_20261212/{run}/RF_MEASUREMENTS.csv')
    m = pd.read_csv(f, usecols=['t_mono_s', 'time_s', 'x_m', 'y_m', 'yaw_deg'])
    G = pd.read_pickle(use(REPO / f'meas_ffd_ekf_results/phase1_inputs/reference_precompute/mapicp_{run}.pkl')).dropna(subset=['mx']).sort_values('t')
    ex = m.x_m - np.interp(m.t_mono_s, G.t, G.mx) - mf.REAR0; ey = m.y_m - np.interp(m.t_mono_s, G.t, G.my) - mf.LAT0
    dy = D(np.angle(np.exp(1j * (np.radians(m.yaw_deg) - np.interp(m.t_mono_s, G.t, np.unwrap(G.myaw))))))
    info(f'{run}: poses, vs map-ICP max |dx|,|dy| [m], yaw offset median and max deviation [deg]', [len(m), round(float(abs(ex).max()), 5), round(float(abs(ey).max()), 5), round(float(np.median(dy)), 3), round(float(abs(dy - np.median(dy)).max()), 3)])
    S = np.c_[m.x_m, m.y_m, np.radians(m.yaw_deg)]
    m['r_m'], m['phi_deg'], m['s_L3'] = np.hypot(m.x_m - AX, m.y_m - AY), D(np.arctan2(m.y_m - AY, m.x_m - AX)), q(S)
    m['s_psi'] = derivs(S)[:, 2]
    m.drop(columns='t_mono_s').to_csv(ROOT / f'P2/runs/traj_{run}.csv', index=False, float_format='%.6f')

sha = lambda f: hashlib.sha256(Path(f).read_bytes()).hexdigest()
json.dump(dict(created_local=time.strftime('%Y-%m-%dT%H:%M:%S%z'), command='python -B P2/code/compute_p2.py', cwd=str(ROOT), python=platform.python_version(), numpy=np.__version__, seconds=round(time.time() - t0), seed=20261221,
               inputs={str(f.relative_to(REPO)): sha(f) for f in IN}, scripts={str(f.relative_to(REPO)): sha(f) for f in (Path(__file__).resolve(), REPO / 'meas_ffd_forward.py', ROOT / 'P1/code/pol_model.py')},
               output={'grid_l3.npz': sha(ROOT / 'P2/runs/grid_l3.npz')}, values=OUT), open(ROOT / 'P2/runs/compute.json', 'w', encoding='utf-8'), indent=1)
print('P2 compute PASS')
