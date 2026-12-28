import io, contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open('/root/w/floor.py').read())
R = np.array([np.linalg.lstsq(X_[m := PO.station.values == n], y0[m], rcond=None)[0] for n in SW.station]); am = np.hypot(R[:, 1], R[:, 2])
rep = [(k, np.flatnonzero(g == k)) for k in range(22) if (g == k).sum() > 1]
for k, v in rep: print('repeat station', round(dxs[k], 2), 'A', am[v].round(3), 'c0', R[v, 0].round(3), 'ph', np.rad2deg(np.arctan2(R[v, 2], R[v, 1])/2).round(1))
d = np.array([am[v[0]]-am[v[1]] for k, v in rep]); print('rms diff A', rms(d), 'single-visit sd', rms(d)/2**.5)
# split-half: fit on even stations, test on odd
par = st_ % 2
for lab, f in (('W1', lambda v: W1(v[0])), ('W2', lambda v: W2(*v))):
    e = []
    for h in (0, 1):
        o = minimize(lambda v: rms((y0-f(v))[par == h]), [-25.] if lab == 'W1' else [.8, 5], method='Nelder-Mead'); PO['t'] = f(o.x); C = coef('t'); q_ = (A(c['s_PRIMARY'])-A(C)).values[np.arange(22) % 2 != h]; e += list(q_); print(lab, h, o.x.round(2), 'held-out A rms', rms(q_).round(3))
    e = np.array(e); print(lab, 'all held-out', rms(e).round(3), 'max', abs(e).max().round(3))
Am = A(c['s_PRIMARY']).values; fa = abs(dxs) > 2.4; ce = abs(dxs) < 1.6
for k in c: v = A(c[k]).values; print(k, 'far/centre amplitude ratio', round(v[fa].mean()/v[ce].mean(), 3))
