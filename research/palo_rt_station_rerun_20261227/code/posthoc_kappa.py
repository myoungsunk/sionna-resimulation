"""사후 진단(결과를 본 뒤 추가). 4A 잡음의 시간 상관을 그대로 반영한 kappa = 1 + 2 w sum exp(-k/tau) 를 RTgen 평균·refit V_s 와 함께 넣는다. 결과: out/posthoc_kappa.csv"""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); import run3, run48; from run48 import *
KA = lambda c: 1+2*c['w']/(np.exp(1/c['tau'])-1)
def conf(c, i, extra): Mg, Vg, Kg, ig = calibrate(*synth(c, 'gen', i)); return {'RTgen|refit+kACF': (Mg, Vg, KA(c)), 'RTgen|refit': (Mg, Vg, Kg)}, ig
run3.configs = conf; run48.configs = conf
def go(j): return [dict(kind=j[0], **v) for v in (run3.job(j[1]) if j[0] == 'three' else run48.job48(j[1]))[0] if v['model'] != 'C6|C6' and not v['world'].startswith('R0')]
if __name__ == '__main__':
    J = [('three', (r, i)) for r in SPL for i in range(20)]+[('dev48', (b, f, r)) for b in range(6) for f in mr.FAMS for r in range(20)]
    with ProcessPoolExecutor(4) as ex: A = pd.DataFrame([v for r in ex.map(go, J, chunksize=2) for v in r])
    A.to_csv(OUT/'posthoc_kappa.csv.gz', index=False, float_format='%.8g', compression=dict(method='gzip', mtime=0))
    t = A[A.kind == 'three']; print(t.groupby(['world', 'route', 'model', 'policy']).L.median().unstack().round(2)); d = A[A.kind == 'dev48']; g = d.groupby(['model', 'policy', 'family', 'block'])[['L', 'gain', 'gain_H1']].mean().groupby(['model', 'policy']); print(g.mean().round(2)); x = d[(d.policy == 'fixed')].groupby(['model', 'block']).gain_H1.mean().unstack(); print(x.round(2))
    print({r: round(KA(gen.fit(*SPL[r])), 1) for r in SPL})
