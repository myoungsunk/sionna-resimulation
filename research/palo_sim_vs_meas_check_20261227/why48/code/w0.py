"""kern2 equals kern: H1 and fixed on real drives and one development route."""
import sys, os; from pathlib import Path; sys.path.insert(0, str(Path(__file__).parent)); from why import *
for r in SPL:
    z = gen.inputs(r); a, b = Drive(z['U'], z['Tr'], z['win']), D2(z['U'], z['Tr'], z['win']); print(r, [abs(a.run(z['X'], p, M_C6)[:, 0]-b.run(z['X'], p, M_C6)).max() for p in ('H1', 'fixed')])
q = gen.slots('Loop'); a, b, *_ = gen.power('Loop', 0); m = smean(a, b, q.z.values); print('E[s] quadrature vs 60 draws', rms(m-np.nanmean([gen.generate('Loop', 0, i, {**C, 'bias_sd': 0*C['bias_sd']}).s.values for i in range(60)], 0))); print('kappa: refit', [round(v[2], 1) for v in sweeps()['L'][:6]], 'from the generator correlation', round(KFULL, 1), 'w,tau', C['w'], C['tau'])
