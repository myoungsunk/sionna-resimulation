"""Correlation of packet errors inside one stop of the sweep (error = packet s - prediction from the other sweeps, as in the C6 kappa step), against what (1+r1)/(1-r1) assumes, r1^k."""
import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).parent)); from why import *
def pred(sp):
    psi = 2*np.deg2rad(PO.psi_deg.values); D = np.c_[np.ones(len(psi)), np.cos(psi), np.sin(psi)]; st = PO.station.values; R = []; ok = np.isfinite(sp); p = np.full(len(psi), np.nan)
    for n in SW.station: k = ok & (st == n); R.append([np.median(PO.dx_m.values[st == n]), *np.linalg.lstsq(D[k], sp[k], rcond=None)[0]])
    R = np.array(R)
    for i, n in enumerate(SW.station): k = st == n; Q = np.delete(R, i, 0); p[k] = (np.stack([np.interp(PO.dx_m.values[k], Q[:, 0], Q[:, j]) for j in (1, 2, 3)], 1)*D[k]).sum(1)
    return p
def line(name, sp, row, sk):
    e = sk-pred(sp)[row]; o = []
    for k in (1, 5, 10, 20): m = (row[k:] == row[:-k]) & np.isfinite(e[k:]*e[:-k]); o.append(np.corrcoef(e[k:][m], e[:-k][m])[0, 1])
    print(name, 'sweep corr at 1/5/10/20 packets', np.round(o, 2), '| r1^k', np.round([o[0]**k for k in (1, 5, 10, 20)], 2))
if __name__ == '__main__':
  line('measured', PO.s_PRIMARY.values, PK.pose_row.values, PK.s.values)
  for i in (0, 1): line(f'synthetic {i}', *synth(C, 'gen', i))
  for r in SPL: q = gen.slots(r); a = gen.acf(q.s.values-M_C6.hs(q.x.values, q.yaw.values), 25); print('measured drive', r, np.round(a[[1, 5, 10, 20]], 2))
