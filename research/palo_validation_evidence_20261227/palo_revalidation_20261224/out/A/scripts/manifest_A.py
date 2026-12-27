"""Annotate hash rows of parity_A.csv and write manifest_A.csv."""
from pathlib import Path
import hashlib, csv, datetime, platform
import numpy, pandas as pd
O = Path(__file__).resolve().parent.parent; W = O.parent.parent; S = 'research/awpl_dlp_vs_anchors_20261221'
p = pd.read_csv(O / 'parity_A.csv', keep_default_na=False)
m = p['item'].str.contains('sha16') & (p.status == 'MISMATCH')
p.loc[m, 'mismatch_reason'] = ('bit-level hash only; all numeric CSV values equal at stored 6 significant digits. Changing only the OpenBLAS kernel '
    'on this PC also changes the hash with max heading drift 5.4e-11 deg (logs/probe_prescott.log). Original arrays not stored, so true drift not measurable')
sums = [l.split() for l in (O / 'logs/sha256_check_before.txt').read_text().splitlines()]
rows = [dict(item='SHA256SUMS ' + a[0].rstrip(':'), original='listed hash', rerun='committed bytes', diff='', tolerance='exact',
             mismatch_reason='', adopted='yes' if a[1] == 'OK' else 'no', status='MATCH' if a[1] == 'OK' else 'MISMATCH') for a in sums]
assert len(rows) == 28
p = p[~p['item'].str.startswith('SHA256SUMS ')]
pd.concat([pd.DataFrame(rows), p]).to_csv(O / 'parity_A.csv', index=False)
cmds = {c[3].split('code/')[1].split('.py')[0]: c for c in csv.reader(open(O / 'logs/commands.tsv'), delimiter='\t')}
who = lambda n: 'plot_compare' if n.startswith('fig') else 'summarize' if n in ('equivalence.csv', 'paired_layout_wins.csv') else 'run_compare'
out = []
def add(f, role, c=None):
    out.append(dict(commit='7a82dd8df6574fa56567021a51cb35a731ef5f0e', file_path=f.as_posix(), sha256=hashlib.sha256(f.read_bytes()).hexdigest(), role=role,
        python=platform.python_version() + ' (Windows)', numpy=numpy.__version__, pandas=pd.__version__, command=c[3] if c else '', exit_code=c[2] if c else '',
        timestamp=c[1] if c else datetime.datetime.fromtimestamp(f.stat().st_mtime).astimezone().isoformat(timespec='seconds')))
T = W / 'wt_A' / S
for f in sorted((T / 'c6_snapshot').rglob('*')):
    if f.is_file(): add(f, 'code' if f.suffix == '.py' else 'input')
for f in sorted((T / 'code').glob('*.py')): add(f, 'code')
for d in ('original_results', 'original_figures'):
    for f in sorted((O / d).glob('*')): add(f, 'input')
for d in ('rerun_results', 'rerun_figures'):
    for f in sorted((O / d).glob('*')): add(f, 'output', cmds[who(f.name)])
for f in sorted((O / 'scripts').glob('*.py')): add(f, 'code')
for n in ('parity_A.csv', 'column_diffs.csv', 'per_epoch_c6.csv', 'NOTES_A.md'): add(O / n, 'output')
pd.DataFrame(out).to_csv(O / 'manifest_A.csv', index=False)
print(pd.read_csv(O / 'parity_A.csv').status.value_counts().to_string(), len(out))
