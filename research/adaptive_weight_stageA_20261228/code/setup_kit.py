"""Arrays of the default filter F for the eight drives, taken from the kit's own loader. usage: setup_kit.py KIT OUT.npz"""
import sys, os; os.environ['OPENBLAS_NUM_THREADS'] = '1'; from pathlib import Path; K = Path(sys.argv[1]).resolve(); OUTF = Path(sys.argv[2]).resolve(); sys.path.insert(0, str(K/'review/work'))
import env; env.start(); from env import *
c = C22; d = dict(b0=c['b0'], b1=c['b1'], lo=c['lo'], hi=c['hi'], prof=np.asarray(c['prof'])[:3], vr=c['vr'], vs=c['vs'], VK=kern.VK, KNOT=lib.KNOT, H=H, AX=kern.AX, AY=kern.AY, GATE=kern.GATE, SW=(common.SW_S, common.SW_R), drives=np.array(common.O)); sys.path.insert(0, '/mnt/project-files/jacobian_causal_kappa_20261228/code'); import importlib.util
src = open('/mnt/project-files/jacobian_causal_kappa_20261228/code/kappa_def.py').read(); g = {}; exec(src, g)
for n in common.O:
    U, X, T = common.get(n); a = U[0, 0]; rng = [np.random.default_rng(s) for s in kernj.SEEDS]; e = lambda sd: np.array([q.normal(0, sd) for q in rng]); x0 = np.stack([np.interp(a, T[:, 0], T[:, 1])+e(.1), np.interp(a, T[:, 0], T[:, 2])+e(.1), np.interp(a, T[:, 0], T[:, 3])+e(np.deg2rad(3))], 1)
    k = common.kappas(n)[0]; on, wh = g['kappa_s'](U, X); el = X[:, 0]-X[0, 0]; ks = dict(sweep=np.full(len(X), common.SW_S), online=on, online_start=np.where(el < 30, np.maximum(on, common.SW_S), on)); kr = {q: k['r'][q] for q in ks}
    p = lib.kern  # hist of the untouched filter with stored motion states, to check the fast copy
    r = {}
    for q in ks: o = score1s.RUN(U, X, T, [kernj.opt({**C22, 'ks': ks[q], 'kr': kr[q]}, 1, 1, 'exact')]); r[q] = o['hist'][:, :, 0]; r[q+'_head'] = o['head'][0]
    d.update({f'{n}_{a_}': v for a_, v in dict(U=U, X=X, T=T, x0=x0, **{'ks_'+q: ks[q] for q in ks}, **{'kr_'+q: kr[q] for q in ks}, **{'hist_'+q: v for q, v in r.items()}).items()})
np.savez(OUTF, **d); print('saved', OUTF)
