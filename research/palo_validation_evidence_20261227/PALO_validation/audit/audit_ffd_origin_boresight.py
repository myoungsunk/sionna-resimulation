"""Was the new FFD exported about the patch centre, and is its boresight +z?
(a) raw HFSS exports at 6.5 GHz: native-CS file vs global-CS file -> fitted origin shift (also fixes the phase sign convention)
(b) phase centre of each bank relative to its own FFD origin (fit of co-pol phase over theta<=60)
(c) peak-gain direction and power-weighted beam axis per port, old vs new bank."""
import numpy as np, sys
from scipy.optimize import minimize
R = sys.argv[1] + '/'; C0 = 299792458.
def ffd(f):
    with open(f) as h:
        t = [float(v) for v in h.readline().split()]; p = [float(v) for v in h.readline().split()]; h.readline(); fr = float(h.readline().split()[1]); a = np.loadtxt(h)
    nt, npn = int(t[2]), int(p[2]); a = a.reshape(nt, npn, 4); return np.linspace(t[0], t[1], nt), np.linspace(p[0], p[1], npn), a[..., 0] + 1j*a[..., 1], a[..., 2] + 1j*a[..., 3], fr
def dirs(th, ph): T, P = np.meshgrid(np.radians(th), np.radians(ph), indexing='ij'); return np.stack([np.sin(T)*np.cos(P), np.sin(T)*np.sin(P), np.cos(T)], -1), T, P
def fitshift(z, w, D, k):   # z ~ exp(j k D.v): maximise coherent sum, coarse grid then refine
    J = lambda v: -abs((w*z*np.exp(-1j*k*(D@v))).sum())/(w*abs(z)).sum()
    g = np.arange(-40, 41, 8.)*1e-3; best = min(((J(np.array([x, y, q])), (x, y, q)) for x in g for y in g for q in g), key=lambda t: t[0])
    r = minimize(J, best[1], method='Nelder-Mead', options=dict(xatol=1e-6, fatol=1e-10)); return r.x*1e3, -r.fun
print('(a) origin shift between global and native export, 6.5 GHz. expected v = -(origin) = (+29.828, 0, -3.936) mm if native = global shifted to patch centre')
for port in (1, 4):
    th, ph, gt, gp, fr = ffd(R + f'work/raw_ports/port{port}_global_check/6500MHz.ffd'); th2, ph2, nt, npp, _ = ffd(R + f'work/raw_ports/port{port}_native/6500MHz.ffd')
    print('  port', port, 'global grid', th[[0, -1]], len(th), ph[[0, -1]], len(ph), '| native grid', th2[[0, -1]], len(th2), ph2[[0, -1]], len(ph2))
    if gt.shape != nt.shape: nt, npp = nt[::2, ::2], npp[::2, ::2]   # native is 1 deg, global check is 2 deg
    D, T, P = dirs(th, ph); m = T <= np.radians(90); k = 2*np.pi*fr/C0
    z = (nt*np.conj(gt) + npp*np.conj(gp))[m]; v, coh = fitshift(z/np.maximum(abs(z), 1e-30), abs(z)*np.sin(T[m]) + 1e-12, D[m], k)
    print('  port %d fitted v = (%.3f, %.3f, %.3f) mm, coherence %.5f, |E| ratio native/global mean %.6f' % (port, *v, coh, (np.hypot(abs(nt), abs(npp))/np.hypot(abs(gt), abs(gp)))[m].mean()))
O = 'D:/SLAM_bot/artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/'; N = R + 'outputs/RT_257/'
print('(b) phase centre relative to FFD origin [mm] (source at p gives exp(+j k d.p)); (c) beam direction')
for nm, d in (() if len(sys.argv) > 2 else (('old', O), ('new', N))):
    for p, al in (('plus45', 45.), ('minus45', -45.)):
        b = np.load(d + f'LP_{p}_bank.npz'); th, ph, fq = b['theta_deg'], b['phi_deg'], b['freqs_hz']; D, T, P = dirs(th, ph)
        for i in (0, 128, 256):
            et, ep = b['e_theta'][i], b['e_phi'][i]; co = et*np.cos(P - np.radians(al)) - ep*np.sin(P - np.radians(al)); m = (T <= np.radians(60)) & (np.arange(len(ph))[None] < 360)
            v, coh = fitshift(co[m], np.sin(T[m]) + 1e-3, D[m], 2*np.pi*fq[i]/C0)
            Pw = abs(et)**2 + abs(ep)**2; j = np.unravel_index(Pw.argmax(), Pw.shape); w = (Pw*np.sin(T))[:91, :360]; ax = (w[..., None]*D[:91, :360]).sum((0, 1)); ax /= np.linalg.norm(ax)
            print('  %s %-7s %.3f GHz  phase centre (%.2f, %.2f, %.2f) coh %.4f | peak at theta %.0f phi %.0f (%.2f dB above theta=0) | upper-hemisphere beam axis tilt %.2f deg toward phi %.0f' % (
                nm, p, fq[i]/1e9, *v, coh, th[j[0]], ph[j[1]], 10*np.log10(Pw[j]/Pw[0, 0]), np.degrees(np.arccos(ax[2])), np.degrees(np.arctan2(ax[1], ax[0]))))
        print('  %s %s phi grid %g..%g n=%d' % (nm, p, ph[0], ph[-1], len(ph)))
