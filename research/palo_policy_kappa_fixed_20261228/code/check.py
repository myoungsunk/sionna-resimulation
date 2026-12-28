"""Run before any policy result: kern4 = kern3, kept kappa with nothing left out = kfix.kappa, old-kappa policies = policy kit. Prints agreement only, no corrected-kappa policy errors."""
from plan import *; from kern import Drive as D1
KIT_ = Path(os.environ.get('PALO_KIT', '/home/user/ev/research/palo_validation_evidence_20261227/palo_policy_validation_20261224/inputs/policy_kit/PALO-policy-kit')); ref = pd.read_csv(X4/'kappa_range/out/real.csv').set_index('drive')
for n in SPL:
    z = gen.inputs(n); X = z['X']; E = kern4.Drive(z['U'], z['Tr'], z['win']); D = D3(z['U'], z['Tr'], z['win']); t = X[(X[:, 0] >= D.w[0]) & (X[:, 0] <= D.w[1]), 0]; k = kappa(FM, D.U, t); kk = kept(FM, D.U, t, np.zeros((len(t), 20), bool)); kr = kapr(FR, D.U, tr(X, D))/KR6; k2 = pd.read_csv(KIT_/'evidence'/n/'by_seed.csv'); d = {}
    for p in ('fixed', 'diag', 'turn', 'both'): d[p] = abs(E.run(X, p, M_C6)-k2[k2.policy == p].sort_values('seed').grid_heading_rmse_deg.values).max()
    a, i = E.run(X, 'both', M_C6, full=True); b = E.run(X, 'ctl', M_C6, ctl=i['chosen']); print(n, 'kit', max(d.values()), 'kept-all kappa', abs(kk-k), 'given pattern = policy', abs(a-b).max(), 'fixed = confirmed result', abs(np.median(E.run(X, 'fixed', M_C6, VS6, k, krm=kr))-ref.both[n]))
