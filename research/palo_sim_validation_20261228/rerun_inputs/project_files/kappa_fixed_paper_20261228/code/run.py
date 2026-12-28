"""usage: run.py real | rt.  rt = RT s (confirmed mounting) with the RT station model, measured range, 5 noise sets; kappa parameters of s from the RT sweep of the same noise set."""
from kapset import *
R_ = Path('/home/user/w/rt/s2'); SETR = [q for q in SYM]+[('nominal22', tuple(range(22)))]
def split(a):
    name, start, k, n = a; S = sets_for(name, start)[k::n]; U, X, T = load(name, start); D = Data(); c22 = calibrate(range(22), D); return runset(name, start, U, X, T, S, prep(D, S), fit_s(D, range(22), 'visit'), fit_r(range(22), c22['b0'], c22['b1']), c22)
def rt(a):
    name, sd = a; sys.path.insert(0, '/mnt/project-files/psi0_cause_20261228/code'); import rt_triplets_confirmed as Q
    M = Data(); m22 = calibrate(range(22), M); sg = m22['sig']; D = Q.rtdata(sd, sg); U, X, T = load(name, 'data'); s = np.load(R_/f'{name}.npz')['s']; X = X.copy(); bad = ~np.isfinite(X[:, 1]); X[:, 1] = s+np.random.default_rng([20261228, 2, sd, len(s)]).normal(0, sg, len(s)); X[bad, 1] = np.nan
    return runset(name, 'data', U, X, T, SETR, prep(D, SETR), fit_s(D, range(22), 'visit'), fit_r(range(22), m22['b0'], m22['b1']), m22, dict(noise=sd))
if __name__ == '__main__':
    if sys.argv[1] == 'real': J = [(d, s, k, n) for d, s in JOBS for n in [{('Loop', 'box'): 12, ('Zigzag', 'box'): 4, ('Loop', 'data'): 5, ('B', 'data'): 3, ('B', 'box'): 3}.get((d, s), 2)] for k in range(n)]; g = split; fn = 'real_all.csv.gz'
    else: J = [(d, k) for d, _ in JOBS[:8] for k in range(5)]; g = rt; fn = 'rt_all.csv.gz'
    with Pool(4) as p: r = pd.DataFrame([x for q in p.imap_unordered(g, J, chunksize=1) for x in q])
    r.drop_duplicates([c for c in ('drive', 'start', 'set', 'stations', 'arm', 'noise') if c in r]).to_csv(OUT/fn, index=False)
