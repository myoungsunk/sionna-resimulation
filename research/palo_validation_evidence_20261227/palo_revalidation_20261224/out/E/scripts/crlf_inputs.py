"""Same synthetic inputs in LF and CRLF, on the LF export and the CRLF checkout of the tools. Compares verdict, exit code and output bytes; checks lock portability."""
import csv, subprocess, sys, shutil, hashlib
from pathlib import Path
E = Path(__file__).resolve().parents[1]; P = 'research/palo_validation_20261222/kit46/tools'; T = dict(crlf_tool=E.parents[1]/'wt_DE'/P, lf_tool=E/'kit_lf'/P); X = E/'cases/SYNTHETIC_line_endings'; shutil.rmtree(X, ignore_errors=True); X.mkdir()
def run(t, *a): r = subprocess.run([sys.executable,'-B',str(t/a[0]),*map(str,a[1:])],capture_output=True,text=True,encoding='utf-8'); return r.returncode, r.stdout.strip(), r.stderr.strip()
src = dict(s4=E/'cases/SYNTHETIC_s4_n20_guide_limits', s5=E/'cases/SYNTHETIC_chain_s5_demo_mixed/trial', s6=E/'cases/SYNTHETIC_chain_s6_all_pass'); res = {}; locks = {}
for tn, t in T.items():
    for le, nl in (('lf',b'\n'),('crlf',b'\r\n')):
        d = X/f'{tn}_{le}_input'; d.mkdir()
        for k, s in src.items():
            (d/k).mkdir(); [(d/k/f.name).write_bytes(f.read_bytes().replace(b'\r\n',b'\n').replace(b'\n',nl)) for f in s.iterdir() if f.is_file() and f.name not in ('SYNTHETIC_s4.csv','SYNTHETIC_s6.csv')]
        a = run(t,'stage4/paired_blocks.py','--input',d/'s4/SYNTHETIC_blocks.csv','--config',d/'s4/SYNTHETIC_config.json','--out',d/'SYNTHETIC_s4.csv')
        l = run(t,'stage5/certify_strict.py','lock','--input',d/'s5','--lock',d/'SYNTHETIC_plan.json'); b = run(t,'stage5/certify_strict.py','evaluate','--input',d/'s5','--lock',d/'SYNTHETIC_plan.json','--expected',l[1],'--out',d/'s5_out')
        c = run(t,'stage6/tco.py',d/'s6/SYNTHETIC_matched.csv',d/'s6/SYNTHETIC_prices.csv','--out',d/'SYNTHETIC_s6.csv'); h = lambda f: hashlib.sha256(f.read_bytes()).hexdigest()[:12]
        locks[tn,le] = (d,l[1]); res[tn,le] = (a[0],a[1],b[0],b[1],c[0],h(d/'SYNTHETIC_s4.csv'),h(d/'s5_out/layouts_audit.csv'),h(d/'s5_out/strata_audit.csv'),h(d/'SYNTHETIC_s6.csv')); print(tn,le,res[tn,le],'lock',l[1][:12])
print('results identical over 4 combinations:', len(set(res.values())) == 1, '| distinct lock digests:', len({v[1] for v in locks.values()}))
for tn, le, other in (('lf_tool','lf','crlf'),('lf_tool','crlf','lf')):   # plan locked with one line ending, inputs then converted
    d, dig = locks[tn,le]; e = X/f'converted_{le}_to_{other}'; shutil.copytree(d/'s5', e/'s5')
    for f in (e/'s5').iterdir(): f.write_bytes(f.read_bytes().replace(b'\r\n',b'\n').replace(b'\n', b'\r\n' if other == 'crlf' else b'\n'))
    print('inputs converted after lock', le, '->', other, run(T[tn],'stage5/certify_strict.py','evaluate','--input',e/'s5','--lock',d/'SYNTHETIC_plan.json','--expected',dig,'--out',e/'out')[::2])
d, dig = locks['lf_tool','lf']; print('LF-tool lock evaluated by CRLF tool', run(T['crlf_tool'],'stage5/certify_strict.py','evaluate','--input',d/'s5','--lock',d/'SYNTHETIC_plan.json','--expected',dig,'--out',X/'cross')[::2])
b = (d/'SYNTHETIC_plan.json').read_bytes(); print('lock file itself has CRLF:', b'\r\n' in b)
