"""Check of manuscript Eq. (5), closed form of kappa, excess path of single-bounce reflections, error of the +,-,+ probe sequence under rotation."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *
psi = np.deg2rad(np.arange(0, 360, 1.))
def exact(g, rp, rm, dp, dm): Qp = (1+g)/2*(1+rp*np.cos(2*(psi+dp))); Qm = (1-g)/2*(1-rm*np.cos(2*(psi+dm))); return (Qp-Qm)/(Qp+Qm)
def fit(s):
    Ad = np.column_stack([np.ones_like(psi)]+[f(k*psi) for k in (1, 2, 3, 4, 6) for f in (np.cos, np.sin)]); c = np.linalg.lstsq(Ad, s, rcond=None)[0]; return c[0], np.hypot(c[3], c[4]), np.rad2deg(.5*np.arctan2(c[4], c[3])), np.hypot(c[7], c[8])
rows = []
for g, Xp, Xm, dp, dm in [(0, 16, 16, 0, 0), (.05, 16, 16, 0, 0), (.10, 16, 16, 0, 0), (0, 20, 13, 0, 0), (0, 16, 16, 3, 5), (.05, 20, 13, 3, 5), (.10, 20, 10, 5, 8), (.20, 16, 16, 0, 0), (-.017, 16, 16, 2, 2)]:
    rp, rm = [(10**(v/10)-1)/(10**(v/10)+1) for v in (Xp, Xm)]; s0, eta, p0, a4 = fit(exact(g, rp, rm, np.deg2rad(dp), np.deg2rad(dm))); e = (rp+rm)/2
    rows.append(dict(g=g, XPD_plus_dB=Xp, XPD_minus_dB=Xm, d_plus=dp, d_minus=dm, eta_exact=eta, eta_eq5=e, psi0_exact=p0, psi0_eq5=-(dp+dm)/2, s0_exact=s0, s0_eq5=g*(1-e*e/2)-e*(rp-rm)/4, amp_4psi=a4))
T = pd.DataFrame(rows); print('1) Eq. (5) vs exact Eqs. (1)-(2) at the nadir (psi_a = 0)'); print(T.round(4).to_string(index=False)); T.to_csv(RES/'s09_eq5_check.csv', index=False)
print('\n2) kappa for uniform straight motion: (1-w) + w (1+r)/(1-r), r = exp(-v dt/L); 30-s horizon; approximation 2 w L/(v dt)')
for nm, F, v, dt in [('s', FS, .021, .3), ('s', FS, .021, .6), ('s', FS, .021, 3.), ('s', FS, .21, .3), ('range', FR, .021, .6)]:
    r = np.exp(-v*dt/F['Lx']); K = int(round(30/dt)); print('  %-5s v %.3f m/s dt %.1f s: infinite %.1f  30-s horizon %.1f  approximation %.1f' % (nm, v, dt, (1-F['w'])+F['w']*(1+r)/(1-r), 1+2*F['w']*r*(1-r**K)/(1-r), 2*F['w']*F['Lx']/(v*dt)))
W = 1.978/2; c = .2998; rows = []
for d in (0, .5, 1., 1.5, 2., 2.5, 3.):
    los = np.hypot(d, H); wall = np.sqrt(d*d+(2*W)**2+H*H)-los; rows.append(dict(d_m=d, LoS_m=los, side_wall_excess_m=wall, floor_excess_tag_0p2m=np.hypot(d, H+.4)-los, floor_excess_tag_0p4m=np.hypot(d, H+.8)-los, bandwidth_to_resolve_wall_MHz=1e3*c/wall))
print('\n3) excess path of single-bounce reflections (corridor width 1.978 m; tag antenna height is an assumption). c/B = %.2f m at 500 MHz, %.2f m at 1 GHz' % (c/.5, c/1.)); print(pd.DataFrame(rows).round(3).to_string(index=False))
eta = .93; D = np.deg2rad(22.5); dt = .032; print('\n4) heading error from rotation during one transaction (eta 0.93, Delta 22.5 deg, 32 ms between probes): two probes vs +,-,+ with the two + readings averaged')
for wd in (5, 30, 90, 180):
    w = np.deg2rad(wd); P = lambda t, sg: (1+sg*eta*np.cos(2*(D+w*t)))/2; st = eta*np.cos(2*(D+w*dt)); s2 = (P(0, 1)-P(dt, -1))/(P(0, 1)+P(dt, -1)); pa = (P(0, 1)+P(2*dt, 1))/2; s3 = (pa-P(dt, -1))/(pa+P(dt, -1)); sl = 2*eta*np.sin(2*D)
    print('  %3d deg/s: two probes %.3f deg, three probes %.4f deg' % (wd, np.rad2deg(abs(s2-st)/sl), np.rad2deg(abs(s3-st)/sl)))
