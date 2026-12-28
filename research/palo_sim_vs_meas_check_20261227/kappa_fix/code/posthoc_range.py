"""POST HOC, after rt.txt and real.txt were seen; not part of the verdict. Why does the long virtual Loop get worse with the corrected kappa?
Range variance x m (m from the command line) with old and corrected kappa_s. World P, driven routes, virtual s, measured range, draws 20-29. usage: posthoc_range.py m"""
import sys, tempfile, importlib.util, os; from pathlib import Path
m = float(sys.argv[1]); W48 = Path(__file__).parents[2]/'why48/code'; T = Path(tempfile.mkdtemp()); s = (W48/'kern2.py').read_text(); a = "VR = COV['kappa_r']"; assert s.count(a) == 1; (T/'kern2.py').write_text(s.replace(a, f"VR = {m}*COV['kappa_r']"))
sys.path.insert(0, os.environ['RERUN_CODE']); sp = importlib.util.spec_from_file_location('kern2', T/'kern2.py'); k2 = importlib.util.module_from_spec(sp); sys.modules['kern2'] = k2; sp.loader.exec_module(k2)
from kfix import *; from test_rt import pw_s
L = []
for r in SPL:
    z = gen.inputs(r); q = gen.slots(r); D = D2(z['U'], z['Tr'], z['win']); p, b, *_ = gen.power(r, 0)
    for i in range(20, 30):
        M, V, K, F, f = world('P', i); X = np.c_[q.t.values, pw_s(f, p, b, q, i), q.rng.values]; v = [np.median(D.run(X, *a)) for a in (('H1',), ('fixed', M, V, K), ('fixed', M, V, kappa(F, D.U, q.t.values)))]; L.append((r, *v))
print('range variance x', m, pd.DataFrame(L, columns=['route', 'H1', 'old', 'new']).groupby('route', sort=False).median().round(2).to_dict('index'))
