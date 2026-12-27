"""Old (no feed network) vs new (feed network) FFD bank: gain, cuts, polarization, port balance, frequency behaviour."""
import numpy as np
O = 'D:/SLAM_bot/artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/'; N = 'C:/Users/Myoungsun Kim/Documents/Codex/2026-12-22/ffd/outputs/RT_257/'
def ld(f):
    z = np.load(f); return {k: z[k] for k in ('theta_deg', 'phi_deg', 'freqs_hz', 'e_theta', 'e_phi')}   # read once: npz re-decompresses on every access
B = {n: {p: ld(d + f'LP_{p}_bank.npz') for p in ('plus45', 'minus45')} for n, d in (('old', O), ('new', N))}
th, ph, fq = B['old']['plus45']['theta_deg'], B['old']['plus45']['phi_deg'], B['old']['plus45']['freqs_hz']; T, P = np.meshgrid(np.radians(th), np.radians(ph), indexing='ij'); ip = lambda f: int(np.argmin(abs(ph - f)))
G = lambda b, i: 10*np.log10(2*np.pi*(abs(b['e_theta'][i])**2 + abs(b['e_phi'][i])**2)/376.730313668)   # realized gain if rE is peak V for 1 W incident
def xy(b, i, t, f): c, s = np.cos(np.radians(f)), np.sin(np.radians(f)); et, ep = b['e_theta'][i][t, ip(f)], b['e_phi'][i][t, ip(f)]; ct = np.cos(np.radians(th[t])); return et*ct*c - ep*s, et*ct*s + ep*c   # tangential field projected on x, y
print('1) boresight realized gain [dBi] at 6.25 / 6.5 / 6.75 GHz, band mean, band ripple')
for n in B:
    for p in B[n]: g = np.array([G(B[n][p], i)[0, 0] for i in range(257)]); print('  %s %-7s %.2f / %.2f / %.2f  mean %.2f  max-min %.2f dB' % (n, p, g[0], g[128], g[256], g.mean(), np.ptp(g)))
print('2) gain relative to boresight [dB], 6.5 GHz, cuts toward +x(connector) / -x / +y / -y')
for n in B:
    for p in B[n]:
        g = G(B[n][p], 128); print('  %s %-7s' % (n, p), ' | '.join('th%d: %s' % (t, ' '.join('%+.1f' % (g[t, ip(f)] - g[0, 0]) for f in (0, 180, 90, -90))) for t in (30, 45, 60, 75, 90)))
print('3) new minus old gain [dB], 6.5 GHz, same cuts'); 
for p in ('plus45', 'minus45'):
    d = G(B['new'][p], 128) - G(B['old'][p], 128); print('  %-7s' % p, ' | '.join('th%d: %s' % (t, ' '.join('%+.1f' % d[t, ip(f)] for f in (0, 180, 90, -90))) for t in (0, 30, 45, 60, 75, 90)), '| rms over theta<=80: %.2f dB' % np.sqrt((d[:81]**2 * np.sin(T[:81])).sum()/np.sin(T[:81]).sum()))
print('4) polarization at boresight: tilt of major axis [deg], axial ratio [dB], and port orthogonality')
for n in B:
    v = {}
    for p in B[n]:
        ex, ey = xy(B[n][p], 128, 0, 0); v[p] = np.array([ex, ey]); S = np.array([abs(ex)**2 + abs(ey)**2, abs(ex)**2 - abs(ey)**2, 2*(ex*np.conj(ey)).real, -2*(ex*np.conj(ey)).imag])
        print('  %s %-7s tilt %+.2f  axial ratio %.1f dB' % (n, p, 0.5*np.degrees(np.arctan2(S[2], S[1])), 20*np.log10(1/np.tan(0.5*np.arcsin(abs(S[3])/S[0]) + 1e-9))))
    a, c = v['plus45'], v['minus45']; print('  %s port field correlation |<a,b>|/(|a||b|) = %.4f (0 = orthogonal), port-to-port phase %.1f deg' % (n, abs(np.vdot(a, c))/np.linalg.norm(a)/np.linalg.norm(c), np.degrees(np.angle(np.vdot(a, np.array([1, -1])*c)))))
print('5) polarization tilt off boresight, 6.5 GHz, plus45 port (minus45 mirrors): theta 30/60 toward +x, -x, +y, -y')
for n in B:
    r = []
    for t in (30, 60):
        for f in (0, 180, 90, -90): ex, ey = xy(B[n]['plus45'], 128, t, f); r.append('%+.1f' % (0.5*np.degrees(np.arctan2(2*(ex*np.conj(ey)).real, abs(ex)**2 - abs(ey)**2))))
    print('  %s' % n, ' '.join(r))
print('6) the PALO observable from pattern alone: s0 = (P- - P+)/(P- + P+) of the two port gains in a direction (unpolarized illumination); max |new-old| and rms over theta<=80, 6.5 GHz')
s = {n: (lambda a, c: (c - a)/(c + a))(*[abs(B[n][p]['e_theta'][128])**2 + abs(B[n][p]['e_phi'][128])**2 for p in ('plus45', 'minus45')]) for n in B}; d = (s['new'] - s['old'])[:81]
print('  rms %.3f  max %.3f  | old rms |s0| %.3f  new rms |s0| %.3f' % (np.sqrt((d**2*np.sin(T[:81])).sum()/np.sin(T[:81]).sum()), abs(d).max(), np.sqrt((s['old'][:81]**2).mean()), np.sqrt((s['new'][:81]**2).mean())))
print('7) group delay at boresight [ns] (co-pol phase slope over band), and co-pol phase difference new-old at 6.5 GHz')
for n in B:
    for p, al in (('plus45', 1), ('minus45', -1)):
        co = np.array([(lambda e: (e[0] + al*e[1])/np.sqrt(2))(xy(B[n][p], i, 0, 0)) for i in range(257)]); ph_ = np.unwrap(np.angle(co)); print('  %s %-7s delay %.3f ns  phase at 6.5 GHz %.1f deg' % (n, p, -np.polyfit(fq, ph_, 1)[0]/(2*np.pi)*1e9, np.degrees(np.angle(co[128]))))
print('8) total radiated power fraction (efficiency incl. mismatch if 1 W incident), 6.5 GHz, and front-to-back [dB]')
for n in B:
    for p in B[n]:
        Pw = (abs(B[n][p]['e_theta'][128])**2 + abs(B[n][p]['e_phi'][128])**2)[:, :360]; w = np.sin(T[:, :360])*np.radians(1)**2
        print('  %s %-7s radiated %.3f W per 1 W, front/back %.1f dB, back-hemisphere share %.1f%%' % (n, p, (Pw*w).sum()/(2*376.730313668), 10*np.log10(Pw[0, 0]/Pw[180, 0]), 100*(Pw*w)[91:].sum()/(Pw*w).sum()))
