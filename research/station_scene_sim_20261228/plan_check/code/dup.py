from chk import *
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()): B = [load(n, 8) for n in ('LP_plus45', 'LP_minus45')]
q = pickle.load(open(W/'sweep_trace.pkl', 'rb')); D = pd.read_csv(W/'s/rf/POSES.csv'); H = np.load(W/'s/rf/H_full.npy', mmap_mode='r'); st = pd.read_csv(W/'x/station_poses.csv').set_index('pose_id'); s = lambda h: (lambda a, b: (b-a)/(a+b))(*fp_obs(h)); out = []
def dedup(r):
    k = [tuple(zip(e, o)) for e, o in zip(r['ev'], r['ob'])]; keep = [a for a in range(len(k)) if not any(k[a] == k[b] and abs(r['tau'][a]-r['tau'][b]) < 1e-12 for b in range(a))]; return dict(r, tau=r['tau'][keep], J=r['J'][keep], ang=[x[keep] for x in r['ang']]), len(k)-len(keep)
for u, r in zip(q['u'].itertuples(), q['r']):
    i = np.flatnonzero((D.x_m == u.x_m) & (D.y_m == u.y_m)); r2, n = dedup(r); y = D.yaw_deg.values[i]; out.append(pd.DataFrame(dict(st=u.attempt, n=n, a=s(chan(r, y, B, 0, 8)), b=s(chan(r2, y, B, 0, 8)), full=st.s_full.reindex(i).values, nod=st.s_nodup.reindex(i).values, in899=st.in899.reindex(i).values)))
o = pd.concat(out); sg = np.sign(np.corrcoef(o.a[o.full.notna()], o.full.dropna())[0, 1]); R = lambda v: (np.sqrt(np.mean(v**2)).round(4), np.abs(v).max().round(3))
o = o[o.in899 == True]; print(len(o), 'vs full', R(sg*o.a-o.full), 'dedup vs nodup', R(sg*o.b-o.nod), 'positions with duplicates', o[o.n > 0].st.nunique()); e = (sg*o.b-o.nod).abs(); print((e > .05).sum(), o[e > .05].st.value_counts().head())
