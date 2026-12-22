import hashlib, json
from pathlib import Path
D = Path('research/pol_heading_causal_20261221/P8'); h = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
info = json.loads((D/'run_info.json').read_text(encoding='utf8')); bad = 0
for k, base in (('code', D/'code'), ('inputs', Path('.')), ('results', D/'results'), ('figures', D/'figures')):
    for n, v in info[k].items():
        p = base/n; g = h(p) if p.exists() else 'MISSING'
        if g != v: bad += 1; print('DIFF', k, n, g[:12], v[:12])
    print(k, len(info[k]), 'checked')
main = sorted((D/'runs/main').glob('*/*.npz')); print('main n', len(main), 'tmp', [p.name for p in main if '.tmp.' in p.name])
print('listing', hashlib.sha256(''.join(f'{p.relative_to(D)} {h(p)}\n' for p in main).encode()).hexdigest() == info['main_outputs']['sha256_of_listing'])
print('plan now', h(D/'PLAN_KO.md') == info['plan_now_sha256'], h(D/'PLAN_KO.md')[:12])
for l in (D/'runs/pinned_before_main.txt').read_text().splitlines()[:5]:
    v, n = l.split(' *'); print('pin', n, h(n) == v)
for l in (D/'runs/results_before_rerun.sha').read_text().splitlines():
    v, n = l.split(' *'); 
    if h(D/'results'/n) != v: print('rerun DIFF', n)
print('bad', bad)
