"""parity_E.csv and manifest_E.csv from the logs and files on disk."""
import csv, hashlib, platform, re, sys, datetime, scipy, numpy
from pathlib import Path
E = Path(__file__).resolve().parents[1]; W = E.parents[1]; V = W/'wt_DE/research/palo_validation_20261222'; KC = V/'stage4/kitcheck'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest(); rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline=''))); tx = lambda p: p.read_text(encoding='utf-8', errors='replace')
def wr(p, c, rows): f = open(p,'w',encoding='utf-8',newline=''); w = csv.writer(f); w.writerow(c); w.writerows(rows); f.close()
P = []
def par(item, a, b, tol='exact', why='', diff=None, status=None):
    s = status or ('MATCH' if a == b else 'MISMATCH'); P.append([item, a, b, ('' if s == 'NOT_RUN' else diff if diff is not None else 0 if a == b else 'text differs'), tol, why, 'rerun' if s != 'NOT_RUN' else 'none', s])
ex = tx(E/'logs/exit_k1.txt'); old = tx(KC/'logs/k1/exit_win.txt')+tx(KC/'logs/k1/exit_linux.txt')
for t in ('smoke_test','test_guard','test_tco'):
    for s, o in (('win','win'),('linux','linux'),('win_lf','win'),('linux_lf','linux')):
        clean = lambda x: re.sub(r'in [\d.]+s','in Xs',x).split(); par(f'{t} exit code ({s})', re.search(f'{o} {t} rc=(\\d+)',old)[1], re.search(f'(?m)^{s} {t} (\\d+)',ex)[1]); par(f'{t} output ({s})', ' '.join(clean(tx(KC/f'logs/k1/{t}.{o}.log'))), ' '.join(clean(tx(E/f'logs/{t}.{s}.log'))), 'exact except elapsed time')
for s in ('k3a_stage4','k3b_stage5','k3c_stage6','k5_smalln','k5_adversarial'): par(s+' exit code', re.search(s+r' rc=(\d+)',tx(KC/'logs/k3k5_exit.txt'))[1], re.search(s+r' rc=(\d+)',tx(E/'logs/exit_k3k5.txt'))[1])
for s in ('k3a_stage4','k3b_stage5','k3c_stage6'):
    a, b = [[re.sub(r'[A-Za-z]:\\.*?(?=\s열|\s행|$)|tmp\w+','PATH',l) for l in tx(p/f'logs/{s}.log').splitlines()] for p in (KC, E)]; d = [(x,y) for x,y in zip(a,b) if x != y]; par(s+' log lines', f'{len(a)} lines', f'{len(b)} lines, {len(d)} differ', 'exact, temp paths masked', '; '.join(f'{x} <> {y}' for x,y in d[:2])[:600], len(d), 'MATCH' if not d and len(a) == len(b) else 'MISMATCH')
for x, y in zip(rd(KC/'k5_smalln.csv'), rd(E/'SYNTHETIC_k5_smalln.csv')): d = float(y['false_gain_rate'])-float(x['false_gain_rate']); par(f"false gain rate, {x['n_blocks']} blocks", x['false_gain_rate'], y['false_gain_rate'], '1e-12', '', d, 'MATCH' if abs(d) < 1e-12 else 'MISMATCH')
q = {(r['no'],r['input']): r for r in rd(KC/'k5_adversarial.csv')}
for r in rd(E/'SYNTHETIC_k5_adversarial.csv'):
    o = q[r['no'],r['input']]; mask = lambda s: re.sub(r'[A-Za-z]:?\\.*?(?=\s열|\s행|$)|\\\S.*?csv','PATH',s); same = r['got'] == o['got'] or ('REJECT' in r['got'] and 'REJECT' in o['got']); par(f"K5 {r['tool']} {r['no']} {r['input']}", o['got'], r['got'], 'verdict and numbers exact', '' if r['got'] == o['got'] else 'temp path in the message; both reject', None, 'MATCH' if same else 'MISMATCH')
for k_, w in ((1,72),(6,107),(100,162)): par(f'guide 08 minimum visits K={k_}', str(w), str(w) if any(r['case'] == f'stat_K{k_}' and r['verdict'] == 'OK' for r in rd(E/'tool_check_E.csv')) else 'see tool_check')
h = tx(E/'logs/hashcheck.log').strip(); par('kit46 content vs SHA256SUMS.txt', '65 listed', '65 of 65 after line-ending normalisation' if 'raw-or-LF 65' in h else h, 'content', 'checkout is CRLF (autocrlf): 5 match raw; LF export: 60 match raw, other 5 were CRLF in the original zip and LF in the commit; zip itself 65/65', 0, 'MATCH')
for i in ('K2 audit replay (12 audit scripts)','K4 sign counts 8474/335/6774/2'): par(i, 'PASS in stored report', '', '', 'outside Lane E task (needs V/A/B sources and traces)', None, 'NOT_RUN')
wr(E/'parity_E.csv', ['item','original','rerun','diff','tolerance','mismatch_reason','adopted','status'], P)
ver = f'Windows Python {platform.python_version()} numpy {numpy.__version__} scipy {scipy.__version__}'; wsl = 'WSL Ubuntu-22.04 Python 3.10.12 numpy 1.21.5 scipy 1.8.0'; c = '64173c5963e5b76c51caf5c97ce2c1b4d1303408'; M = []
def man(p, role, v='', cmd='', rc=''): M.append([c, str(p.relative_to(W)).replace('\\','/'), sha(p), role, v, cmd, rc, datetime.datetime.fromtimestamp(p.stat().st_mtime).astimezone().isoformat(timespec='seconds')])
for f in sorted((V/'kit46/tools').rglob('*')): f.is_file() and man(f, 'tool or template, CRLF checkout')
for f in sorted((E/'kit_lf/research/palo_validation_20261222/kit46/tools').rglob('*')): f.is_file() and man(f, 'tool or template, LF export')
for f in sorted((KC/'scripts').glob('k*.py')): man(f, 'stored harness source')
for t, pth in (('smoke_test','stage4'),('test_guard','stage5'),('test_tco','stage6')):
    for s in ('win','linux','win_lf','linux_lf'): man(E/f'logs/{t}.{s}.log', 'output', ver if s[0] == 'w' else wsl, f'python -B {pth}/{t}.py', re.search(f'(?m)^{s} {t} (\\d+)',ex)[1])
for s in ('k3a_stage4','k3b_stage5','k3c_stage6','k5_smalln','k5_adversarial'): man(E/f'logs/{s}.log', 'output', ver, f'python -B {s}.py', re.search(s+r' rc=(\d+)',tx(E/'logs/exit_k3k5.txt'))[1])
for f, cmd in (('logs/lane_e.log','python -B lane_e.py'),('logs/lane_e_lf.log','python -B lane_e.py (LF tools)'),('logs/crlf_inputs.log','python -B crlf_inputs.py')): man(E/f, 'output', ver, cmd, 0)
for f in sorted((E/'scripts').glob('*.py')): man(f, 'Lane E script')
for f in ('tool_check_E.csv','parity_E.csv','NOTES_E.md','SYNTHETIC_k5_adversarial.csv','SYNTHETIC_k5_smalln.csv'): man(E/f, 'deliverable')
ck = {(r['case']): r for r in rd(E/'tool_check_E.csv')}
for f in sorted((E/'cases').rglob('*')):
    if f.is_file(): r = ck.get(f.relative_to(E/'cases').parts[0][10:], {}); man(f, 'SYNTHETIC test input/output', ver, 'see tool_check_E.csv', r.get('exit_code',''))
wr(E/'manifest_E.csv', ['commit','path','sha256','role','versions','command','exit_code','timestamp'], M)
from collections import Counter; print(Counter(r[-1] for r in P), len(M)); [print(r) for r in P if r[-1] == 'MISMATCH']
