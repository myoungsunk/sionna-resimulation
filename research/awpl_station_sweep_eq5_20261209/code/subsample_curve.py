"""How few headings complete the s(psi) curve of a station? Subsampling of the 36-heading station sweep.
Input: data/station_sweep_points.csv (written by station_sweep_eq5.py).
Reference: the station's practical model (4) fitted by least squares to all its headings.
For N headings in NS:
  even   - N headings evenly spaced in nominal heading (36/N grid), every start offset (36/N subsets); N in {18, 12, 9, 6, 4, 3}
  random - N headings drawn at random without replacement, N_RAND draws (seeded)
  each subset: (4) fitted by least squares (3 parameters, needs N >= 3); for even subsets with N >= 6 also the closed form (5)
  through the port model of station_sweep_eq5.py (0 <= rho+- <= 0.999).
Metrics against the reference: curve_rms = RMS over psi of (subset curve - reference curve), |d psi0| (wrapped to 90 deg), |d eta|, |d s0|,
  holdout_rms = RMS of the subset curve against the measured points it did not use.
Even N = 4 (90 deg apart) samples only two phases of 2 psi, so (4) is not identifiable; it is kept in the tables and left out of the plot.
Groups: near |d| < 0.7 m, far |d| >= 2.4 m (the rest = mid).
Outputs in <out>: data/subsample_station.csv (station x source x scheme x N, medians over subsets), data/subsample_summary.csv (group medians),
  figures/subsample_examples.png, figures/subsample_error_vs_n.png       usage: python subsample_curve.py <dir with data/>"""
import csv, os, sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1].rstrip('/\\') + '/'
NS_EVEN, NS_RAND, N_RAND, SEED = (36, 18, 12, 9, 6, 4, 3), (24, 18, 12, 9, 8, 6, 5, 4, 3), 200, 20261209
EX_NEAR, EX_FAR = 'R5/campaign_p013/P001', 'R5/campaign_p013/P009'
PP = np.linspace(0, 360, 361)
group = lambda d: 'near' if abs(d) < 0.7 else 'far' if abs(d) >= 2.4 else 'mid'


def fit4(psi, s):
    A = np.c_[np.ones_like(psi), np.cos(2 * np.radians(psi)), np.sin(2 * np.radians(psi))]
    c = np.linalg.lstsq(A, s, rcond=None)[0]
    return c[0], float(np.hypot(c[1], c[2])), float(np.degrees(np.arctan2(c[2], c[1])) / 2)


def model(p, psi):   # same port model as station_sweep_eq5.py (that file runs on import, so the two lines are repeated here)
    g, rp, rm, ap, am = p
    qp = (1 + g) * (1 + rp * np.cos(2 * np.radians(psi - ap))); qm = (1 - g) * (1 - rm * np.cos(2 * np.radians(psi - am)))
    return (qp - qm) / (qp + qm)


def eq5(p):
    g, rp, rm, ap, am = p
    eta = (rp + rm) / 2
    return g * (1 - eta ** 2 / 2) - eta * (rp - rm) / 4, eta, (ap + am) / 2


def fit5(psi, s):
    from scipy.optimize import least_squares
    s0, eta, p0 = fit4(psi, s)
    f = least_squares(lambda p: model(p, psi) - s, [0.0, min(eta, .95), min(eta, .95), p0, p0],
                      bounds=([-0.99, 0, 0, p0 - 90, p0 - 90], [0.99, 0.999, 0.999, p0 + 90, p0 + 90]))
    return eq5(f.x)


curve = lambda p, x: p[0] + p[1] * np.cos(2 * np.radians(x - p[2]))
wrap90 = lambda a: (a + 90) % 180 - 90

# self-check: noise-free cosine is recovered exactly from 3 evenly spaced headings
_x = np.array([0., 120., 240.]); _p = fit4(_x, curve((0.05, 0.9, 12.0), _x))
assert abs(_p[0] - .05) < 1e-9 and abs(_p[1] - .9) < 1e-9 and abs(_p[2] - 12) < 1e-6

pts = list(csv.DictReader(open(D + 'data/station_sweep_points.csv', encoding='utf-8')))
st = {}
for p in pts:
    st.setdefault(p['station'], []).append(p)
rng = np.random.default_rng(SEED)
rows, store = [], {}
for a, P in st.items():
    d = float(P[0]['dx_m'])
    nom = np.array([int(float(p['nominal_deg'])) % 360 for p in P]); psi = np.array([float(p['psi_deg']) for p in P])
    for src in ('meas', 'sim'):
        s = np.array([float(p['s_' + src]) for p in P])
        ref = fit4(psi, s); rc = curve(ref, PP)

        def score(idx, use5=False):
            q = fit4(psi[idx], s[idx]) if len(idx) >= 3 else None
            out = np.setdiff1d(np.arange(len(s)), idx)
            m = dict(curve_rms=float(np.sqrt(np.mean((curve(q, PP) - rc) ** 2))), d_psi0=abs(wrap90(q[2] - ref[2])), d_eta=abs(q[1] - ref[1]),
                     d_s0=abs(q[0] - ref[0]), holdout_rms=float(np.sqrt(np.mean((curve(q, psi[out]) - s[out]) ** 2))) if len(out) else np.nan)
            if use5:
                q5 = fit5(psi[idx], s[idx]); m['eq5_curve_rms'] = float(np.sqrt(np.mean((curve(q5, PP) - rc) ** 2)))
            return m, q
        for N in NS_EVEN:
            step = 36 // N; ms = []
            for k in range(step):
                idx = np.flatnonzero(np.isin(nom, (np.arange(N) * step * 10 + k * 10) % 360))
                if len(idx) < 3:
                    continue
                m, q = score(idx, use5=N >= 6 and N < 36)
                ms.append(m); store.setdefault((a, src, N), []).append((idx, q))
            if ms:
                rows.append(dict(station=a, dx_m=d, group=group(d), source=src, scheme='even', N=N, subsets=len(ms),
                                 **{k: round(float(np.nanmedian([m.get(k, np.nan) for m in ms])), 4) for k in ('curve_rms', 'd_psi0', 'd_eta', 'd_s0', 'holdout_rms', 'eq5_curve_rms')},
                                 curve_rms_max=round(float(max(m['curve_rms'] for m in ms)), 4)))
        for N in NS_RAND:
            if N > len(s):
                continue
            ms = [score(np.sort(rng.choice(len(s), N, replace=False)))[0] for _ in range(N_RAND)]
            rows.append(dict(station=a, dx_m=d, group=group(d), source=src, scheme='random', N=N, subsets=len(ms),
                             **{k: round(float(np.nanmedian([m[k] for m in ms])), 4) for k in ('curve_rms', 'd_psi0', 'd_eta', 'd_s0', 'holdout_rms')},
                             curve_rms_p90=round(float(np.percentile([m['curve_rms'] for m in ms], 90)), 4)))
        store[(a, src, 'ref')] = (psi, s, ref)


def write(name, rr):
    keys = list(dict.fromkeys(k for r in rr for k in r))
    with open(D + name, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, keys); w.writeheader(); w.writerows(rr)


write('data/subsample_station.csv', rows)
summ = []
for g in ('near', 'mid', 'far'):
    for src in ('meas', 'sim'):
        for sch, NS in (('even', NS_EVEN), ('random', NS_RAND)):
            for N in NS:
                rr = [r for r in rows if r['group'] == g and r['source'] == src and r['scheme'] == sch and r['N'] == N]
                if rr:
                    summ.append(dict(group=g, source=src, scheme=sch, N=N, stations=len(rr),
                                     **{k: round(float(np.nanmedian([r.get(k, np.nan) for r in rr])), 4) for k in ('curve_rms', 'd_psi0', 'd_eta', 'd_s0', 'holdout_rms', 'eq5_curve_rms')}))
write('data/subsample_summary.csv', summ)

# figures
plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Times New Roman', 'DejaVu Serif'], 'mathtext.fontset': 'stix',
                     'xtick.direction': 'in', 'ytick.direction': 'in', 'font.size': 8})
GREEN, BLUE, ORANGE = '#009E73', '#0072B2', '#D55E00'
fig, axs = plt.subplots(2, 4, figsize=(12, 5.2), sharex=True, sharey=True)
for row, a in enumerate((EX_NEAR, EX_FAR)):
    psi, s, ref = store[(a, 'meas', 'ref')]
    for col, N in enumerate((12, 9, 6, 3)):
        ax = axs[row][col]
        ax.plot(psi, s, 'D', ms=2.6, color='0.75', mec='none')
        for idx, q in store[(a, 'meas', N)]:
            ax.plot(PP, curve(q, PP), color=ORANGE, lw=0.6, alpha=0.7)
        idx, q = store[(a, 'meas', N)][0]
        ax.plot(psi[idx], s[idx], 'D', ms=3.4, color=GREEN, mec='none')
        ax.plot(PP, curve(ref, PP), color='k', lw=1.2)
        ax.set_title('%s (d = %+.2f m), N = %d' % (a.replace('R5/', ''), float(st[a][0]['dx_m']), N), fontsize=8)
        ax.set_xticks([0, 90, 180, 270, 360]); ax.grid(True, color='0.9', lw=0.3); ax.set_ylim(-1.15, 1.15)
axs[1][0].set_xlabel(r'Robot heading $\psi$ (deg)'); axs[0][0].set_ylabel('$s$'); axs[1][0].set_ylabel('$s$')
fig.legend([plt.Line2D([], [], color='k'), plt.Line2D([], [], color=ORANGE), plt.Line2D([], [], marker='D', color=GREEN, ls=''),
                  plt.Line2D([], [], marker='D', color='0.75', ls='')],
                 ['all 36 headings, (4)', 'N evenly spaced, every start', 'one subset used', 'all measured'], fontsize=8, frameon=False, loc='lower center', ncol=4)
fig.suptitle('Measured station sweep: curves from N evenly spaced headings (top near, bottom far)', fontsize=10)
fig.tight_layout(rect=(0, 0.05, 1, 1)); fig.savefig(D + 'figures/subsample_examples.png', dpi=200); plt.close(fig)

fig, axs = plt.subplots(1, 3, figsize=(12, 3.4))
for ax, k, lab in zip(axs, ('curve_rms', 'd_psi0', 'holdout_rms'), ('curve RMS vs 36-heading curve', r'$|\Delta\psi_0|$ (deg)', 'RMS on unused measured points')):
    for g, c in (('near', GREEN), ('far', ORANGE)):
        for src, ls in (('meas', '-'), ('sim', ':')):
            for sch, mk in (('even', 'o'), ('random', 's')):
                rr = sorted([r for r in summ if r['group'] == g and r['source'] == src and r['scheme'] == sch and not np.isnan(r[k])
                             and not (sch == 'even' and r['N'] == 4)], key=lambda r: r['N'])   # 4 headings 90 deg apart: only 2 phases of 2 psi, (4) not identifiable
                ax.plot([r['N'] for r in rr], [r[k] for r in rr], ls=ls, marker=mk, ms=3, color=c, mfc=c if sch == 'even' else 'white', lw=1,
                        label='%s, %s, %s' % (g, {'meas': 'measured', 'sim': 'simulated'}[src], sch))
    ax.set_xlabel('headings used, N'); ax.set_title(lab, fontsize=9); ax.grid(True, color='0.9', lw=0.3); ax.set_xticks([3, 6, 9, 12, 18, 24, 36])
axs[0].legend(fontsize=6, frameon=False, ncol=2)
fig.suptitle('Group medians: near |d| < 0.7 m (6 stations), far |d| >= 2.4 m (9 stations)', fontsize=10)
fig.tight_layout(); fig.savefig(D + 'figures/subsample_error_vs_n.png', dpi=200); plt.close(fig)
for r in summ:
    if r['group'] != 'mid':
        print('%-4s %-4s %-6s N %2d st %d | curve %.3f dpsi0 %5.2f deta %.3f ds0 %.3f hold %.3f eq5 %s' % (
            r['group'], r['source'], r['scheme'], r['N'], r['stations'], r['curve_rms'], r['d_psi0'], r['d_eta'], r['d_s0'], r['holdout_rms'], r['eq5_curve_rms']))
