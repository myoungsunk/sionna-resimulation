import numpy as np
z = np.load('D:/SLAM_bot/research/pol_heading_causal_20261221/P2/runs/grid_l3.npz'); a, sb, s = z['s_psi'], z['s_tapmean'], z['s']
a5 = (np.roll(sb, -1, 2) - np.roll(sb, 1, 2)) / (2 * np.radians(5)); a5r = (np.roll(s, -1, 2) - np.roll(s, 1, 2)) / (2 * np.radians(5))
I, I5, I5r = a**2 / .0081, a5**2 / .0081, a5r**2 / .0081
for i in (0, 10, 20, 30, 40, 47, 50):
    b, b5 = I[i].mean(1), I5[i].mean(1)
    print('r %.1f heading-mean I: P2 (1deg raw) %.1f | 5deg raw %.1f | 5deg tap-averaged %.1f ; phi max/min P2 %.2f tap-avg %.2f ; median sigma P2 %.2f tap-avg %.2f' % (z['r_m'][i], b.mean(), I5r[i].mean(), b5.mean(), b.max() / b.min(), b5.max() / b5.min(), np.median(np.degrees(.09 / abs(a[i]))), np.median(np.degrees(.09 / np.maximum(abs(a5[i]), 1e-12)))))
big = abs(a5 - a) > .3; print('cells with |a - a_tapavg| > .3:', big.mean(), ' their share of total sum I:', I[big].sum() / I.sum(), ' by r>=4:', big[40:].mean())
nz = np.load('D:/SLAM_bot/research/pol_heading_causal_20261221/P2/runs/ambiguity.npz')['n_zero']; print('positions with >4 raw zeros by r band 0-1,1-2,2-3,3-4,4-5:', [round(float((nz[i:j] > 4).mean()), 2) for i, j in ((0, 10), (10, 20), (20, 30), (30, 40), (40, 51))])
