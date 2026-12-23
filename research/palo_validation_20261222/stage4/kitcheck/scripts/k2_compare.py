"""K2: 동봉 결과와 재실행 결과의 셀별 대조. 사용: python k2_compare.py  -> ../k2_compare.csv"""
import csv, re, math
from pathlib import Path
K = Path(__file__).resolve().parents[1]; KIT = K.parents[1]/'kit46_in'; RE = K/'rerun'
NUM = re.compile(r'(?<![\w.])[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?(?![\w])')
def isnum(s):
    try: float(s); return True
    except ValueError: return False
def cells(p):
    t = p.read_text(encoding='utf-8-sig')
    if p.suffix == '.csv':
        rows = list(csv.reader(t.splitlines()))
        return [(f'{i}:{rows[0][j] if j < len(rows[0]) else j}', c) for i, r in enumerate(rows) for j, c in enumerate(r)], (len(rows), [len(r) for r in rows])
    out = []                                   # 로그: 공백 정규화 뒤 숫자 토큰과 나머지 글자를 나눠 비교
    lines = [' '.join(l.split()) for l in t.splitlines()]
    for i, l in enumerate(lines):
        out += [(f'{i}:num', m) for m in NUM.findall(l)] + [(f'{i}:text', NUM.sub('#', l))]
    return out, len(lines)
def compare(a, b):
    ca, sa = cells(a); cb, sb = cells(b)
    r = dict(n_cells=len(ca), n_numeric=0, max_rel=0., max_abs=0., n_rel_gt_1e9=0, n_text_diff=0, worst='', shape_equal=sa == sb)
    for (k, x), (_, y) in zip(ca, cb):
        if isnum(x) and isnum(y):
            r['n_numeric'] += 1; x, y = float(x), float(y)
            if x == y or (math.isnan(x) and math.isnan(y)): continue
            d = abs(x-y); rel = d/max(abs(x), abs(y)); r['max_abs'] = max(r['max_abs'], d)
            r['n_rel_gt_1e9'] += rel > 1e-9
            if rel > r['max_rel']: r['max_rel'] = rel; r['worst'] = f'{k} {x!r} vs {y!r}'
        elif x != y: r['n_text_diff'] += 1; r['worst'] = r['worst'] or f'{k} {x[:80]!r} vs {y[:80]!r}'
    r['text_and_verdict_equal'] = r['n_text_diff'] == 0 and r['shape_equal']
    r['meets_1e9'] = r['text_and_verdict_equal'] and r['n_rel_gt_1e9'] == 0
    return r
if __name__ == '__main__':
    todo = [(p, RE/p.name) for p in sorted((KIT/'results').glob('*'))] + [(KIT/'audit'/n, RE/n) for n in ('checks01.log','s2_check.log','results.txt','screen.txt')]
    rows = []
    for a, b in todo:
        if a.name in ('ratio_stress.csv','ratio_check.log'): b = RE/'ratio'/a.name
        rel = a.relative_to(KIT).as_posix()
        rows.append(dict(file=rel, status='compared', **compare(a, b)) if b.exists() else dict(file=rel, status='no_rerun_output'))
    # 비교기 자체 점검: 한 숫자를 1e-8 바꾸면 잡혀야 한다
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        p, q = Path(t)/'a.csv', Path(t)/'b.csv'; p.write_text('x,y\n1.0,A\n'); q.write_text('x,y\n1.00000001,A\n')
        assert not compare(p, q)['meets_1e9'] and compare(p, p)['meets_1e9']
        q.write_text('x,y\n1.0,B\n'); assert not compare(p, q)['text_and_verdict_equal']
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with (K/'k2_compare.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    for r in rows: print(r['file'], r['status'], *(f'{k}={r.get(k)}' for k in ('n_cells','n_numeric','max_rel','max_abs','n_rel_gt_1e9','n_text_diff','meets_1e9','worst')))
