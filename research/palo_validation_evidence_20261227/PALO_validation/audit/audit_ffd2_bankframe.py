"""Bank-level check: per-port boresight polarization axis and +x/-x gain asymmetry, old vs new bank (band centre)."""
import numpy as np
O = 'D:/SLAM_bot/artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/'; N = 'C:/Users/Myoungsun Kim/Documents/Codex/2026-12-22/ffd/outputs/RT_257/'
for nm, d in (('old', O), ('new', N)):
    for p in ('plus45', 'minus45'):
        z = np.load(d + f'LP_{p}_bank.npz'); th, ph = z['theta_deg'], z['phi_deg']; et, ep = z['e_theta'][128], z['e_phi'][128]
        i = int(np.argmin(abs(th - 5)))   # near boresight: Ex = Et cos(phi) - Ep sin(phi), Ey = Et sin(phi) + Ep cos(phi)
        c, s = np.cos(np.radians(ph[:360])), np.sin(np.radians(ph[:360])); Ex = (et[i, :360]*c - ep[i, :360]*s).mean(); Ey = (et[i, :360]*s + ep[i, :360]*c).mean()
        tilt = 0.5*np.degrees(np.arctan2(2*(Ex*np.conj(Ey)).real, abs(Ex)**2 - abs(Ey)**2))
        P = abs(et)**2 + abs(ep)**2; g = lambda t, f: 10*np.log10(P[int(np.argmin(abs(th - t))), int(np.argmin(abs(ph - f)))] / P[0, 0])
        print(nm, p, 'theta0 at index0=%g' % th[0], 'pol axis %.1f deg' % tilt, '| rel gain dB at theta 60: +x %.1f  -x %.1f  +y %.1f  -y %.1f' % (g(60, 0), g(60, 180), g(60, 90), g(60, 270)),
              '| theta 80: +x %.1f  -x %.1f' % (g(80, 0), g(80, 180)))
