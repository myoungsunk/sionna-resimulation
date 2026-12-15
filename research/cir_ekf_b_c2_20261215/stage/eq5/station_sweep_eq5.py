"""AWPL station sweep: measured and simulated s(psi) at 26 stations, fitted with the closed form (5) of the practical model (4).

Model (manuscript II-B..III-A):
  (1) s = (Q+ - Q-)/(Q+ + Q-)
  (2) Q+- = G+-/2 [1 + rho+- cos 2(tau - beta+-)],  rho = (X - 1)/(X + 1) in [0, 1)
  (4) s ~ s0 + eta cos 2(psi - psi0)
  (5) eta = (rho+ + rho-)/2,  psi0 = psi_a - (delta+ + delta-)/2,  s0 = g (1 - eta^2/2) - eta (rho+ - rho-)/4,  g = (G+ - G-)/(G+ + G-)
Port model fitted per station (reduces to (3) for identical ports; its DC and 2-psi part to first order is (5)):
  Q+ = (1 + g)(1 + rho+ cos 2(psi - a+)),  Q- = (1 - g)(1 - rho- cos 2(psi - a-)),  a+- = psi_a - delta+-
Fit: bounded least squares, 0 <= rho+- <= RHO_MAX, |g| < 1, several starts. Only a+ and a- are identifiable, so psi_a and delta+-
enter through psi0 = (a+ + a-)/2 (exactly (5) for psi0). The unconstrained 3-parameter least-squares fit of (4) is kept for comparison.

Input: derived/rt_meas_matched_fp.csv of PAPER1_AWPL_STATION_ANALYSIS_20261207.zip (read only):
  s_meas = mean over the transactions of a pose of tanh(D ln10/20), D = first-path power of port A minus port B (dB)
  s_sim  = column 'new RT, first path, full': Sionna RT of the test corridor (same geometry as the measured space) at the same poses,
           all paths, first-path processing as the measurement (Hann window, 4x zero-padded inverse FFT, 30 % leading edge)
Outputs in <out>: data/station_sweep_points.csv, data/station_fits.csv, figures/*.png, run_info.json
usage: python station_sweep_eq5.py <PAPER1 zip> <out dir>"""
import csv, hashlib, io, json, os, sys, time, zipfile
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.optimize import least_squares
ZIP, OUT = sys.argv[1], sys.argv[2].rstrip('/\\') + '/'
MEMBER = 'PAPER1_AWPL_STATION_ANALYSIS_20261207/derived/rt_meas_matched_fp.csv'
SIM_COL, RHO_MAX, FIG4A = 'new RT, first path, full', 0.999, 'R5/campaign_p013/P003'
for d in ('data', 'figures'):
    os.makedirs(OUT + d, exist_ok=True)


def model(p, psi):
    g, rp, rm, ap, am = p
    qp = (1 + g) * (1 + rp * np.cos(2 * np.radians(psi - ap)))
    qm = (1 - g) * (1 - rm * np.cos(2 * np.radians(psi - am)))
    return (qp - qm) / (qp + qm)


def eq5(p):
    g, rp, rm, ap, am = p
    eta = (rp + rm) / 2
    return g * (1 - eta ** 2 / 2) - eta * (rp - rm) / 4, eta, (ap + am) / 2


def free_fit(psi, s):
    A = np.c_[np.ones_like(psi), np.cos(2 * np.radians(psi)), np.sin(2 * np.radians(psi))]
    c = np.linalg.lstsq(A, s, rcond=None)[0]
    return c[0], float(np.hypot(c[1], c[2])), float(np.degrees(np.arctan2(c[2], c[1])) / 2), s - A @ c


def port_fit(psi, s, psi0):
    best = None
    for r0 in (0.5, 0.9, 0.99):
        for g0 in (-0.2, 0.0, 0.2):
            f = least_squares(lambda p: model(p, psi) - s, [g0, r0, r0, psi0, psi0],
                              bounds=([-0.99, 0, 0, psi0 - 90, psi0 - 90], [0.99, RHO_MAX, RHO_MAX, psi0 + 90, psi0 + 90]))
            if best is None or f.cost < best.cost:
                best = f
    return best


# self-checks: identical orthogonal ports give (3); (5) is the DC and 2-psi part of the port model to first order
_psi = np.arange(0, 360, 5.0)
assert np.allclose(model([0, .8, .8, 10, 10], _psi), .8 * np.cos(2 * np.radians(_psi - 10)))
_p = [0.01, 0.82, 0.80, 10.4, 9.6]; _e = eq5(_p); _f = free_fit(_psi, model(_p, _psi))
assert abs(_f[0] - _e[0]) < 1e-3 and abs(_f[1] - _e[1]) < 1e-3 and abs(_f[2] - _e[2]) < 0.05

zsha = hashlib.sha256(open(ZIP, 'rb').read()).hexdigest()
with zipfile.ZipFile(ZIP) as z:
    rows = list(csv.DictReader(io.TextIOWrapper(z.open(MEMBER), encoding='utf-8-sig')))
st = {}
for r in rows:
    st.setdefault(r['attempt'], []).append(r)
order = sorted(st, key=lambda a: float(np.median([float(r['dx']) for r in st[a]])))

pts, fits = [], []
for a in order:
    rr = sorted(st[a], key=lambda r: float(r['psi_deg']))
    dx = float(np.median([float(r['dx']) for r in rr]))
    for r in rr:
        pts.append(dict(station=a, station_id=r['station_id'], dx_m=round(dx, 4), x_m=r['x_m'], y_m=r['y_m'], rf_dir=r['rf_dir'], psi_deg=r['psi_deg'],
                        nominal_deg=r['nominal_deg'], yaw_source=r['yaw_source'], meas_A_dbm=r['meas_A_dbm'], meas_B_dbm=r['meas_B_dbm'],
                        meas_A_probe_n=r['meas_A_probe_n'], meas_B_probe_n=r['meas_B_probe_n'], s_meas=r['s_meas'], s_sim=r[SIM_COL]))
    psi = np.array([float(r['psi_deg']) for r in rr])
    for src, col in (('meas', 's_meas'), ('sim', SIM_COL)):
        s = np.array([float(r[col]) for r in rr])
        fs0, feta, fpsi0, fres = free_fit(psi, s)
        f = port_fit(psi, s, fpsi0)
        s0, eta, psi0 = eq5(f.x)
        pp = np.linspace(0, 360, 721)
        cur = s0 + eta * np.cos(2 * np.radians(pp - psi0)); ex = model(f.x, pp)
        res5 = s - (s0 + eta * np.cos(2 * np.radians(psi - psi0)))
        fits.append(dict(station=a, dx_m=round(dx, 4), source=src, n_points=len(s), s_min=round(float(s.min()), 4), s_max=round(float(s.max()), 4),
                         free_s0=round(fs0, 4), free_eta=round(feta, 4), free_psi0_deg=round(fpsi0, 3), free_rms=round(float(np.sqrt(np.mean(fres ** 2))), 4),
                         g=round(f.x[0], 4), rho_plus=round(f.x[1], 4), rho_minus=round(f.x[2], 4), a_plus_deg=round(f.x[3], 3), a_minus_deg=round(f.x[4], 3),
                         rho_at_bound=int(max(f.x[1], f.x[2]) > RHO_MAX - 1e-6),
                         eq5_s0=round(s0, 4), eq5_eta=round(eta, 4), eq5_psi0_deg=round(psi0, 3), eq5_rms=round(float(np.sqrt(np.mean(res5 ** 2))), 4),
                         eq5_curve_max=round(float(cur.max()), 4), eq5_curve_min=round(float(cur.min()), 4),
                         exact_rms=round(float(np.sqrt(np.mean((s - model(f.x, psi)) ** 2))), 4),
                         exact_curve_max=round(float(ex.max()), 4), exact_curve_min=round(float(ex.min()), 4)))


def write(name, rr):
    with open(OUT + name, 'w', newline='', encoding='utf-8') as fo:
        w = csv.DictWriter(fo, list(rr[0])); w.writeheader(); w.writerows(rr)


write('data/station_sweep_points.csv', pts); write('data/station_fits.csv', fits)
F = {(f['station'], f['source']): f for f in fits}

plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Times New Roman', 'DejaVu Serif'], 'mathtext.fontset': 'stix',
                     'xtick.direction': 'in', 'ytick.direction': 'in', 'xtick.top': True, 'ytick.right': True, 'font.size': 8})
GREEN, BLUE = '#009E73', '#0072B2'
pp = np.linspace(0, 360, 721)
curve = lambda f: f['eq5_s0'] + f['eq5_eta'] * np.cos(2 * np.radians(pp - f['eq5_psi0_deg']))

# 1. all stations: measured and simulated points with their (4)-(5) curves
fig, axs = plt.subplots(5, 6, figsize=(13, 10), sharex=True, sharey=True)
for ax, a in zip(axs.flat, order):
    P = [p for p in pts if p['station'] == a]
    psi = [float(p['psi_deg']) for p in P]
    ax.axhline(0, color='0.7', lw=0.4, ls=':')
    ax.plot(pp, curve(F[(a, 'sim')]), color=BLUE, lw=0.9, ls='--')
    ax.plot(pp, curve(F[(a, 'meas')]), color='k', lw=1.0)
    ax.plot(psi, [float(p['s_sim']) for p in P], 'o', ms=2.4, mfc='white', mec=BLUE, mew=0.7)
    ax.plot(psi, [float(p['s_meas']) for p in P], 'D', ms=2.4, color=GREEN, mec='none')
    ax.set_title('%s  d = %+.2f m' % (a.replace('R5/', ''), F[(a, 'meas')]['dx_m']), fontsize=7)
    ax.grid(True, color='0.9', lw=0.3)
for ax in axs.flat[len(order):]:
    ax.axis('off')
for ax in axs[-1]:
    ax.set_xticks([0, 90, 180, 270, 360])
axs[-1][0].set_xlabel(r'Robot heading $\psi$ (deg)'); axs[0][0].set_ylabel('$s$')
axs.flat[len(order)].legend([plt.Line2D([], [], color='k'), plt.Line2D([], [], color=BLUE, ls='--'),
                             plt.Line2D([], [], marker='D', color=GREEN, ls=''), plt.Line2D([], [], marker='o', mfc='white', mec=BLUE, ls='')],
                            ['Measured, (4)-(5) fit', 'Simulated, (4)-(5) fit', 'Measured', 'Simulated'], loc='center', frameon=False, fontsize=8)
ax.set_ylim(-1.15, 1.15)
fig.suptitle('Station sweep: measured and simulated $s$ with the practical model (4), parameters from the closed form (5)', fontsize=10)
fig.tight_layout(); fig.savefig(OUT + 'figures/station_sweep_all_eq5.png', dpi=200); plt.close(fig)

# 2. parameters of (5) against the horizontal offset d
fig, axs = plt.subplots(1, 3, figsize=(10, 3))
for k, lab, ax in (('eq5_eta', r'$\eta$', axs[0]), ('eq5_psi0_deg', r'$\psi_0$ (deg)', axs[1]), ('eq5_s0', r'$s_0$', axs[2])):
    for src, mk, c in (('meas', 'D', GREEN), ('sim', 'o', BLUE)):
        f = [F[(a, src)] for a in order]
        ax.plot([x['dx_m'] for x in f], [x[k] for x in f], mk, color=c, mfc=c if src == 'meas' else 'white', ms=4, label={'meas': 'Measured', 'sim': 'Simulated'}[src])
    ax.set_xlabel('Horizontal offset $d$ (m)'); ax.set_ylabel(lab); ax.grid(True, color='0.9', lw=0.3)
axs[0].legend(frameon=False)
fig.tight_layout(); fig.savefig(OUT + 'figures/eq5_parameters_vs_offset.png', dpi=200); plt.close(fig)

# 3. Fig. 4(a) station
P = [p for p in pts if p['station'] == FIG4A]; psi = [float(p['psi_deg']) for p in P]
fig, ax = plt.subplots(figsize=(3.5, 2.55))
ax.axhline(0, color='0.6', lw=0.5, ls=':')
ax.plot(pp, np.cos(2 * np.radians(pp)), color='0.55', ls='--', lw=1.0, label='Ideal, (3)')
ax.plot(pp, curve(F[(FIG4A, 'meas')]), color='k', lw=1.2, label='Practical, (4)–(5)')
ax.plot(psi, [float(p['s_sim']) for p in P], 'o', ms=3.0, mfc='white', mec=BLUE, mew=0.9, label='Simulated')
ax.plot(psi, [float(p['s_meas']) for p in P], 'D', ms=3.2, color=GREEN, mec='none', label='Measured')
ax.set_xlim(0, 360); ax.set_xticks([0, 90, 180, 270, 360]); ax.set_ylim(-1.12, 1.12); ax.set_yticks([-1, -0.5, 0, 0.5, 1])
ax.set_xlabel(r'Robot heading $\psi$ (deg)'); ax.set_ylabel(r'Normalized power difference $s$'); ax.grid(True, color='0.88', lw=0.4)
ax.legend(loc='lower center', bbox_to_anchor=(0.5, 1.0), ncol=4, handlelength=1.5, columnspacing=0.8, handletextpad=0.4, borderaxespad=0.2, frameon=False, fontsize=7)
fig.tight_layout(); fig.savefig(OUT + 'figures/Fig04a_practical_eq5_station.png', dpi=600); plt.close(fig)

json.dump(dict(created_local=time.strftime('%Y-%m-%dT%H:%M:%S%z'), command='python code/station_sweep_eq5.py <PAPER1 zip> <out>',
               input_zip=os.path.basename(ZIP), input_zip_sha256=zsha, input_member=MEMBER, sim_column=SIM_COL, rho_max=RHO_MAX,
               script_sha256=hashlib.sha256(open(__file__, 'rb').read()).hexdigest(), stations=len(order), points=len(pts)),
          open(OUT + 'run_info.json', 'w', encoding='utf-8'), indent=1)
for f in fits:
    print('%-24s %+6.2f %-4s free eta %.3f max %.3f | eq5 s0 %+.3f eta %.3f psi0 %+6.1f max %.3f rms %.3f | exact max %.3f rms %.3f bound %d' % (
        f['station'][3:], f['dx_m'], f['source'], f['free_eta'], f['free_s0'] + f['free_eta'], f['eq5_s0'], f['eq5_eta'], f['eq5_psi0_deg'],
        f['eq5_curve_max'], f['eq5_rms'], f['exact_curve_max'], f['exact_rms'], f['rho_at_bound']))
