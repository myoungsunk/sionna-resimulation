"""trace -> gen.py(R1)/post.r0(R0) -> bridge.py -> policy_replay.py. 키트와 gen.py 는 명령행 그대로 호출한다. 이미 끝난 단계는 건너뛴다.
python -B pipeline.py power|R1|R0"""
import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd
D = Path(os.environ.get('PALO_DEV48', Path(__file__).resolve().parents[1])); HERE = Path(__file__).resolve().parents[1]; W = D/'work'; KIT = HERE/'kit'; GEN = HERE/'work/tree/PALO_validation/stage4/gen'; TRACE = Path(os.environ.get('PALO_TRACE', D/'rt/C0/trace'))
FAMS = ('A', 'D', 'P0F', 'P45F', 'P0S', 'P45S', 'S', 'Z'); JOBS = [(b, f, r) for b in range(6) for f in FAMS for r in range(20)]; SHIFT = ('P0F', 'P45F', 'S')
tag = lambda b, f: f'dev{b:02d}_{f}'; seed = lambda b, f, r: 100000+1000*b+100*FAMS.index(f)+r; inp = lambda b, f, r: W/f'routes/dev_r{r:02d}/{tag(b, f)}/input.npz'
def sh(*a):
    q = subprocess.run([sys.executable, '-B', *map(str, a)], capture_output=True, text=True, encoding='utf-8', env={**os.environ, 'PYTHONUTF8': '1', 'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1'})
    if q.returncode: raise RuntimeError(f'{a}\n{q.stdout[-1500:]}\n{q.stderr[-3000:]}')
def r1(j):
    b, f, r = j; t = tag(b, f); o = D/f'obs/R1/{t}_r{r:02d}.npz'
    if not o.with_suffix('.csv').exists(): sh(GEN/'scripts/gen.py', '--route', t, '--gamma', 0, '--seed', seed(*j), '--train', 'Loop', 'B', '--plevel', 4, '--rlevel', 2, '--poses', W/f'poses/{t}.csv', '--trace', TRACE, '--inputs', inp(*j), '--out', o)
def replay(cond, j):
    b, f, r = j; t = tag(b, f); n = D/f'new/{cond}/{t}/r{r:02d}'; s = D/f'scores/{cond}/{t}/r{r:02d}'
    if not (n/'bridge.json').exists(): sh(KIT/'bridge.py', inp(*j), D/f'obs/{cond}/{t}_r{r:02d}.csv', n)
    if not (s/'samples_1s.csv').exists(): sh(KIT/'policy_replay.py', n/'syn.npz', '--source', KIT, '--out', s, '--shifts', 20 if r == 0 and f in SHIFT else 0)
def r0_all():
    """step3 post.py 의 r0() 그대로. gen 은 작업 사본을 먼저 불러 원본 cache 에 쓰지 않는다."""
    sys.dont_write_bytecode = True; sys.path.insert(0, str(GEN/'scripts')); import gen; assert gen.G == GEN
    sys.path.insert(0, str(HERE.parent/'step3_rt_prep/scripts')); import post; assert post.gen is gen
    for b, f, r in JOBS:
        t = tag(b, f); o = D/f'obs/R0/{t}_r{r:02d}.csv'
        if not o.exists(): post.r0(t, (str(W/f'poses/{t}.csv'), str(TRACE), str(inp(b, f, 0))), seed(b, f, r)).to_csv(o, index=False, float_format='%.17g')
def each(fn, L, n=12):
    with ThreadPoolExecutor(n) as ex:
        for i, _ in enumerate(ex.map(fn, L), 1):
            if i % 100 == 0 or i == len(L): print(i, '/', len(L), flush=True)
if __name__ == '__main__':
    k = sys.argv[1]; (D/'obs/R1').mkdir(parents=True, exist_ok=True); (D/'obs/R0').mkdir(parents=True, exist_ok=True)
    if k == 'power': each(r1, [j for j in JOBS if j[2] == 0], 1)       # 경로마다 전력 cache 를 한 번 만든다. rtpost 가 안에서 12개로 나눈다
    if k == 'R1': each(r1, JOBS); each(lambda j: replay('R1', j), JOBS)
    if k == 'R0': r0_all(); each(lambda j: replay('R0', j), JOBS)
