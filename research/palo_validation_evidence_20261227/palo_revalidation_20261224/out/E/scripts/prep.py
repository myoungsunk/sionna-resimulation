"""Point the repo's stored kitcheck harness at this worktree and keep each case on disk. Asserts every edit applied."""
from pathlib import Path
def sub(f, *prs):
    p = Path(f); s = p.read_text(encoding='utf-8')
    for a, b in prs: assert s.count(a) == 1, (f, a, s.count(a)); s = s.replace(a, b)
    p.write_text(s, encoding='utf-8', newline='\n')
sub('common.py',
 ("TOOLS = K.parents[1]/'kit46_in/tools'", "TOOLS = K.parents[1]/'wt_DE/research/palo_validation_20261222/kit46/tools'\nimport shutil, itertools\nCASES = K/'cases'; CALLS = []; _n = itertools.count()\ndef snap(d):\n    p = CASES/f'_tmp{next(_n):04d}'; shutil.copytree(d, p); CALLS.append(p)"),
 ("        return rc, (json.loads(o) if rc == 0 else None), (rcsv(t/'o.csv')", "        (t/'stderr.txt').write_text(e,encoding='utf-8'); (t/'exit.txt').write_text(str(rc)); KEEP and snap(t)\n        return rc, (json.loads(o) if rc == 0 else None), (rcsv(t/'o.csv')"),
 ("        if rc: return rc,'LOCK_REJECTED',e,None\n        return s.evaluate(o)", "        r = (rc,'LOCK_REJECTED',e,None) if rc else s.evaluate(o)\n        (s.d/'stderr.txt').write_text(r[2],encoding='utf-8'); (s.d/'exit.txt').write_text(str(r[0])); KEEP and snap(s.d)\n        return r"),
 ("        return rc, (rcsv(t/'o.csv') if rc == 0 else None), e\ndef costrows", "        (t/'stderr.txt').write_text(e,encoding='utf-8'); (t/'exit.txt').write_text(str(rc)); KEEP and snap(t)\n        return rc, (rcsv(t/'o.csv') if rc == 0 else None), e\ndef costrows"),
 ("import csv, json,", "import os; KEEP = bool(os.environ.get('KEEP_CASES'))\nimport csv, json,"))
sub('k5_adversarial.py',
 ("OUT = []\n", "OUT = []; LOG = []\ndef tag(f):\n    def g(*a,**k): r = f(*a,**k); LOG.append((r, CALLS[-1])); return r\n    return g\n"),
 ("def rec(tool, no, inp, right, got, grade, note=''):\n", "def rec(tool, no, inp, right, got, grade, note=''):\n    d = next((p for r,p in reversed(LOG) if r == got), None); assert d, (no, got)\n    name = no if no != '대조' else f'{tool}-ctl{len(OUT):02d}'; dst = CASES/f'SYNTHETIC_{name}'; shutil.copytree(d, dst); note = f'{note} || exit {(dst/\"exit.txt\").read_text()} || {dst.name}'\n"),
 ("def s4(rows,c,header=F4):", "@tag\ndef s4(rows,c,header=F4):"), ("def s5(s,mode='pose'):", "@tag\ndef s5(s,mode='pose'):"), ("def s6(l,c,**k):", "@tag\ndef s6(l,c,**k):"),
 ("K/'k5_adversarial.csv'", "K/'SYNTHETIC_k5_adversarial.csv'"))
sub('k5_smalln.py', ("K/'k5_smalln.csv'", "K/'SYNTHETIC_k5_smalln.csv'"))
