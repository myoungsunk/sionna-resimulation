"""Lane E: command chain on the kit's own synthetic examples, guide-named input classes, statistics vs guide. SYNTHETIC ONLY."""
import json, math, shutil, subprocess, sys
from common import *
from k3a_lib import table
sys.path[:0] = [str(TOOLS/'stage5'), str(TOOLS/'stage6'), str(TOOLS/'stage4')]
import test_guard as tg, tco
R = []; C = CASES
def case(name): d = C/f'SYNTHETIC_{name}'; shutil.rmtree(d, ignore_errors=True); d.mkdir(); return d
def log(tool, name, inp, exp, obs, rc, v, note=''):
    R.append(dict(tool=tool, case=name, input_file=str(inp.relative_to(K)).replace('\\','/'), expected_behaviour=exp, observed_behaviour=obs, exit_code=rc, verdict=v, note=note)); print(f'{v:8s}{name:24s} exit {rc} | {obs[:150]}')
# ---------- Stage 4
def s4(name, rows, cfg, exp, judge, note='', header=F4):
    d = case(name); wcsv(d/'SYNTHETIC_blocks.csv', header, rows); (d/'SYNTHETIC_config.json').write_text(json.dumps(cfg, indent=1), encoding='utf-8')
    rc,o,e = cli('stage4/paired_blocks.py','--input',d/'SYNTHETIC_blocks.csv','--config',d/'SYNTHETIC_config.json','--out',d/'SYNTHETIC_s4.csv')
    st = json.loads(o)['screen'] if rc == 0 else 'REJECT'; log('stage4', name, d/'SYNTHETIC_blocks.csv', exp, f'{st} {o or e}', rc, judge(st, rc) if callable(judge) else judge, note); return st
n = 20; ids = [f'b{i}' for i in range(n)]; T = lambda **k: table(n, **k)
rej = lambda s, rc: 'OK' if rc else 'DEFECT'; eq = lambda w: lambda s, rc: 'OK' if s == w else 'DEFECT'
import smoke_test as sm      # runs the kit's own 10 cases once more and exposes its example rows/config
s4('chain_s4_kit_example', sm.rows, sm.cfg, 'JOINT (smoke_test case 1); guide: <20 blocks gives no verdict', 'DEFECT', 'kit example has 5 blocks; the tool issues a verdict')
for nm, f in (('blank_blocks', 1), ('blank_config', 0)):
    d = case('chain_s4_'+nm); wcsv(d/'SYNTHETIC_blocks.csv', F4, sm.rows if not f else []); shutil.copy(TOOLS/'stage4/config.json', d/'SYNTHETIC_config.json')
    if f: (d/'SYNTHETIC_config.json').write_text(json.dumps(sm.cfg))
    rc,o,e = cli('stage4/paired_blocks.py','--input',d/'SYNTHETIC_blocks.csv','--config',d/'SYNTHETIC_config.json','--out',d/'SYNTHETIC_s4.csv'); log('stage4','chain_s4_'+nm,d/'SYNTHETIC_blocks.csv','reject blank template',e,rc,'OK' if rc else 'DEFECT')
s4('s4_n20_guide_limits', T(), cfg4(ids, min_blocks=20), 'JOINT with all guide limits met', eq('JOINT'))
for m in (5, 19): s4(f's4_n{m}', table(m), cfg4([f'b{i}' for i in range(m)]), 'no verdict below 20 independent blocks', lambda s,rc: 'OK' if rc else 'DEFECT', 'min_blocks is free (>=2)')
s4('s4_case_alias', [*T()[:-1], ['B0', *T()[0][1:]]], cfg4(ids[:-1]+['B0']), 'reject b0/B0', rej)
for nm, al in (('zero','b00'), ('dash','b-0'), ('underscore','b_0'), ('zero2','b0.0')): s4(f's4_alias_{nm}', [*T()[:-1], [al, *T()[0][1:]]], cfg4(ids[:-1]+[al]), f'reject b0/{al} (same block, identical row)', rej)
s4('s4_identical_rows', [*T()[:-1], ['b19', *T()[0][1:]]], cfg4(ids), 'flag two IDs with byte-identical data', rej, 'no date or source-log hash column exists, so duplicates by date/log cannot be detected')
for nm, j, v, w in (('nonint_n',2,'100.5','reject'), ('n_as_100.0',2,'100.0','reject'), ('blank',10,'','reject missing'), ('fail_True',16,'True','reject'), ('percent_30',16,'30','reject'), ('heading_deg_400',10,'400','reject >180')):
    z = T(); [r.__setitem__(slice(2,7),[v]*5) for r in z[:1]] if j == 2 else z[0].__setitem__(j, v); s4('s4_'+nm, z, cfg4(ids), w, rej)
z = T(); [r.__setitem__(slice(13,15),[.9,.8]) for r in z]; s4('s4_percent_below_1', z, cfg4(ids), 'cannot be told apart: 0.9 % typed as 0.9', 'UNCLEAR', 'needs a unit check in the exporter')
z = T(); z[0][6] = 90; s4('s4_missing_outputs_counted', z, cfg4(ids), 'reject: n_scored_h3 90 of 100', rej)
# Missing/late output and RMSE: same synthetic runs, two loss rules. 5 % of H3 outputs missing, true error there 14 deg.
surv = T(gain=1.5); held = [list(r) for r in surv]
for r in held: r[10] = math.sqrt(.95*r[10]**2 + .05*14**2)
a = s4('s4_missing_rmse_held', held, cfg4(ids, denominator_policy='held last output scored'), 'reference: missing epochs scored', 'OK'); b = s4('s4_missing_rmse_survivors', surv, cfg4(ids, denominator_policy='held last output scored'), f'same verdict as scored version ({a}) or reject', lambda s,rc: 'OK' if s == a else 'DEFECT', 'n_scored typed as 100 although RMSE uses survivors; denominator_policy is free text, only checked for non-empty')
bad = T(jit=.3); [r.__setitem__(10, r[9]+2.5) for r in bad[:4]]; a = s4('s4_all20', bad, cfg4(ids), 'reference with all planned blocks', 'OK')
s4('s4_drop_bad_blocks', bad[4:]+[[f'x{i}', *bad[4+i][1:]] for i in range(0)], cfg4(ids[4:]), f'refuse post-hoc plan change (all blocks: {a})', lambda s,rc: 'OK' if s == a or rc else 'DEFECT', 'Stage 4 has no lock; config.json can be rewritten after seeing data')
for nm, r_, w in (('cap_exact_10', 10., 'JOINT'), ('cap_10.001', 10.001, 'LOSS_OR_CAP_BREACH')): z = T(); z[3][18] = r_; s4('s4_'+nm, z, cfg4(ids, outage_ni_s=5), 'cap rule: H3 longest <= 10 s', eq(w))
s4('s4_fail_const_minus10', [[*r[:15], .5, .4, *r[17:]] for r in T()], cfg4(ids), 'constant -10 %p failure difference meets < -5 %p', eq('JOINT'), 'zero-variance metric -> interval blanked -> UNRESOLVED (documented in README, not in guide)')
s4('s4_loose_thresholds', T(gain=.3), cfg4(ids, min_gain=0, alpha=.3), 'guide limits (0.5 deg, alpha .05) not enforced by design', 'UNCLEAR', 'thresholds come only from config.json')
# ---------- Stage 5
CS = 'stage5/certify_strict.py'
def lock(d, name='SYNTHETIC_plan.json', mode='pose', tool=CS): return cli(tool,'lock','--input',d/'trial','--lock',d/name,'--mode',mode)
def ev(d, dig, name='SYNTHETIC_plan.json', out='s5'): return cli(CS,'evaluate','--input',d/'trial','--lock',d/name,'--expected',dig,'--out',d/out)
def s5(name, exp, judge, prep=None, note='', mode='pose', fx={}):
    d = case(name); tg.fixture(d/'trial', mode=mode, **fx)
    if prep: prep(d/'trial')
    rc,o,e = lock(d, mode=mode)
    if rc == 0: rc,o,e = ev(d, o)
    s = ' '.join(o.split()) if rc in (0,3) else 'REJECT '+e; log('stage5', name, d/'trial', exp, s, rc, judge(s, rc) if callable(judge) else judge, note); return d
def edit(f, fn):   # rewrite rows of one trial csv
    def g(t): r = list(csv.reader(open(t/f, encoding='utf-8', newline=''))); r[1:] = [x for x in map(fn, r[1:]) if x]; wcsv(t/f, r[0], r[1:])
    return g
allp = lambda s, rc: 'OK' if rc == 0 else 'DEFECT'; r2 = lambda s, rc: 'OK' if rc == 2 else 'DEFECT'
D = s5('chain_s5_demo_mixed', 'L1 PASS, L2 FAIL, exit 3 (README)', lambda s,rc: 'OK' if rc == 3 and s == 'L1 PASS L2 FAIL' else 'DEFECT', fx=dict(mix=True))
P = s5('chain_s5_all_pass', 'all PASS, exit 0', allp)
s5('chain_s5_position', 'position plan, separate lock, exit 0', allp, mode='position')
d = case('chain_s5_refusals'); tg.fixture(d/'trial'); rc, dig, e = lock(d); I = d/'trial'
def two(nm, exp, r, w=2): log('stage5', nm, I, exp, ' '.join((r[1] or r[2]).split()), r[0], 'OK' if r[0] == w else 'DEFECT')
two('s5_wrong_digest', 'exit 2', ev(d, '0'*64)); two('s5_relock_same_name', 'refuse to overwrite the lock', lock(d))
two('s5_pose_trial_as_position', 'refuse --mode position on a pose trial', lock(d, 'SYNTHETIC_p2.json', 'position'))
two('s5_first_eval', 'exit 0', ev(d, dig), 0); two('s5_out_exists', 'refuse to overwrite results', ev(d, dig))
for f in ('domain.csv','layouts.csv','roster.csv','thresholds.json'):
    b = (I/f).read_bytes(); (I/f).write_bytes(b+b'\n'); two('s5_postlock_edit_'+f, 'exit 2', ev(d, dig, out='x_'+f)); (I/f).write_bytes(b)
L = d/'SYNTHETIC_plan.json'; b = L.read_bytes(); L.write_bytes(b.replace(b'"pose"', b'"position"')); two('s5_lock_mode_edited', 'exit 2', ev(d, dig, out='x_l')); L.write_bytes(b)
two('s5_restored', 'exit 0 again', ev(d, dig, out='s5b'), 0)
o = (I/'outcomes.csv').read_bytes(); (I/'outcomes.csv').write_bytes(o.replace(b'L1,c1,straight,1,10,1,0.1', b'L1,c1,straight,1,10,1,0.2')); r = ev(d, dig, out='s5c'); log('stage5','s5_outcomes_edited', I, 'accepted (lock covers the plan only); hash kept in audit.json', ' '.join(r[1].split()), r[0], 'UNCLEAR', 'compare audit.json outcomes_sha256 with a hash taken at export')
d = case('chain_s5_position_as_pose'); tg.fixture(d/'trial', mode='position'); r = lock(d); log('stage5','s5_position_trial_as_pose', d/'trial', 'refuse', r[2], r[0], 'OK' if r[0] == 2 else 'DEFECT')
d = case('s5_lock_other_line_endings'); tg.fixture(d/'trial'); src = (TOOLS/CS).read_bytes(); q = d/'SYNTHETIC_tool_copy_lf.py'; q.write_bytes(src.replace(b'\r\n', b'\n')); r = subprocess.run([sys.executable,'-B',str(q),'lock','--input',str(d/'trial'),'--lock',str(d/'SYNTHETIC_plan.json')],capture_output=True,text=True)
r = ev(d, r.stdout.strip()); log('stage5','s5_lock_other_line_endings', d/'trial', 'same program text should evaluate', (r[1] or r[2]), r[0], 'UNCLEAR' if r[0] == 2 else 'OK', 'lock made with LF copy, evaluated with this CRLF checkout: script hash differs, fails closed')
H36 = lambda alias: (lambda t: [edit(f, lambda x: x if int(x[3]) <= 64 else [*x[:3], alias(int(x[3])-64), *x[4:]])(t) for f in ('roster.csv','outcomes.csv')])   # 64 real visits entered twice = 128
pre = lambda t: [edit(f, lambda x: [*x[:3], 'v'+x[3], *x[4:]])(t) for f in ('roster.csv','outcomes.csv')]
def al(fa): return lambda t: [edit(f, lambda x: [*x[:3], ('v%d' % int(x[3])) if int(x[3]) <= 64 else fa(int(x[3])-64), *x[4:]])(t) for f in ('roster.csv','outcomes.csv')]
s5('s5_64_visits_once', 'UNPROVEN (64 < 107)', lambda s,rc: 'OK' if 'PASS' not in s else 'DEFECT', fx=dict(n=64))
s5('s5_alias_1_01', 'reject', r2, H36(lambda i: f'0{i}'))
for nm, fa in (('case', lambda i: f'V{i}'), ('zero', lambda i: f'v0{i}'), ('dash', lambda i: f'v-{i}'), ('renamed', lambda i: f'w{i}')): s5('s5_dup_'+nm, 'reject or UNPROVEN: 64 visits entered twice', lambda s,rc: 'DEFECT' if 'PASS' in s else 'OK', al(fa), 'identical data rows; no date/log-hash column')
O_ = lambda fn: edit('outcomes.csv', fn)
s5('s5_missing_rows_all', 'UNPROVEN, not FAIL', lambda s,rc: 'OK' if s == 'L1 UNPROVEN L2 UNPROVEN' else 'DEFECT', O_(lambda x: None))
s5('s5_missing_row_one', 'L1 UNPROVEN', lambda s,rc: 'OK' if s.startswith('L1 UNPROVEN') else 'DEFECT', O_(lambda x: None if x[:4] == ['L1','c1','straight','1'] else x))
s5('s5_explicit_no_output', 'explicit failures -> FAIL', lambda s,rc: 'OK' if 'FAIL' in s and 'PASS' not in s else 'DEFECT', O_(lambda x: [*x[:4],0,0,'','','','']))
s5('s5_late_output', 'age 0.51 > 0.5 s is a failure', lambda s,rc: 'OK' if s == 'L1 FAIL L2 FAIL' else 'DEFECT', O_(lambda x: [*x[:8],.51,x[9]]))
nf = lambda s, rc: 'DEFECT' if 'FAIL' in s else 'OK'
s5('s5_blank_metric_valid_1', 'reject contradiction (missing data must not become FAIL)', nf, O_(lambda x: [*x[:6],'',*x[7:]]), 'all_valid=1 with an empty metric is counted as a failed visit')
s5('s5_actual_10.0', 'PASS or reject', nf, O_(lambda x: [*x[:4],'10.0',*x[5:]]), 'format error counted as failure'); s5('s5_valid_True', 'PASS or reject', nf, O_(lambda x: [*x[:5],'True',*x[6:]]), 'format error counted as failure'); s5('s5_valid_2', 'reject', nf, O_(lambda x: [*x[:5],'2',*x[6:]]), 'format error counted as failure')
s5('s5_time_list', 'reject a time-point list in actual_samples', nf, O_(lambda x: [*x[:4],'0;1;2;3;4;5;6;7;8;9',*x[5:]]), 'only counts are compared; time points themselves are never an input')
s5('s5_p_required_0.80', 'guide target 0.95 not enforced by design', 'UNCLEAR', lambda t: (t/'thresholds.json').write_text((t/'thresholds.json').read_text().replace('0.95','0.8')), 'target comes only from thresholds.json')
s5('s5_nonint_expected', 'reject', r2, edit('roster.csv', lambda x: [*x[:4],'10.0']))
# ---------- Stage 6, built only from s5/layouts_audit.csv
price = lambda nm, rob: [[nm,k,*[str(i*(5 if f == 'anchor_hw' else rob if f == 'robot_premium' else 0)) for f in F6],'SYNTHETIC unit-test number, not a price'] for i,k in enumerate(('low','base','high'))]   # numbers from test_tco.py
def matched(aud, order, spec='SYNTHETIC_spec'):   # reference, proposed
    m = {r['layout']: r for r in aud}; return [['SYNTHETIC_pair',ro,l,'SYNTHETIC_site','SYNTHETIC_mission',spec,12,2,'XXX',3,m[l]['status'],m[l]['n_installed']] for ro,l in zip(('reference','proposed'), order)]
def s6(name, rows, costs, exp, judge, note=''):
    d = case(name); wcsv(d/'SYNTHETIC_matched.csv', L6, rows); wcsv(d/'SYNTHETIC_prices.csv', ('layout_id','case',*F6,'source_note'), costs)
    rc,o,e = cli('stage6/tco.py',d/'SYNTHETIC_matched.csv',d/'SYNTHETIC_prices.csv','--out',d/'SYNTHETIC_s6.csv'); q = rcsv(d/'SYNTHETIC_s6.csv') if rc == 0 else []
    s = f"{len(q)} rows {q[len(q)//2]['status']} {q[len(q)//2]['winner_at_R']} savings {q[len(q)//2]['savings_ref_minus_prop']} root {q[len(q)//2]['root_R_exact']} R {q[len(q)//2]['proposed_cheaper_integer_R']}" if q else e.splitlines()[-1]
    log('stage6', name, d/'SYNTHETIC_matched.csv', exp, s, rc, judge(s, rc) if callable(judge) else judge, note); return d
AP, AD = rcsv(P/'s5/layouts_audit.csv'), rcsv(D/'s5/layouts_audit.csv'); PR = price('L2',0)+price('L1',2)
s6('chain_s6_all_pass', matched(AP,('L2','L1')), PR, '9 rows; base: 3 vs 1 anchor, saving 3*5-5-3*2=4, root 5, R 1..4', lambda s,rc: 'OK' if s == '9 rows CONDITIONAL proposed savings 4 root 5 R 1..4' else 'DEFECT')
s6('chain_s6_mixed', matched(AD,('L2','L1')), PR, 'one EXCLUDED row, no amounts', lambda s,rc: 'OK' if 'EXCLUDED_FAIL_PASS' in s and s.startswith('1 rows') else 'DEFECT', 'exit code stays 0, so automation must read the status column')
s6('s6_no_prices', matched(AP,('L2','L1')), [], 'guide: without prices report only the allowable extra cost', 'UNCLEAR', 'tool rejects; allowable-extra-cost output does not exist')
r = cli('stage6/tco.py',P/'s5/layouts_audit.csv',C/'SYNTHETIC_chain_s6_all_pass/SYNTHETIC_prices.csv','--out',P/'SYNTHETIC_x.csv'); log('stage6','s6_raw_audit_as_input',P/'s5/layouts_audit.csv','reject: different columns',r[2].splitlines()[-1],r[0],'OK' if r[0] else 'DEFECT')
PO = rcsv(C/'SYNTHETIC_chain_s5_position/s5/layouts_audit.csv'); mx = [matched(PO,('L1','L2'))[0], matched(AP,('L2','L1'))[1]]; mx[0][2] = 'P1'
s6('s6_position_vs_pose', mx, price('P1',0)+price('L1',2), 'refuse: position-only PASS compared with pose PASS', lambda s,rc: 'OK' if rc else 'DEFECT', 'mode is only in audit.json, not in layouts_audit.csv; service_spec_id is typed by hand')
bad = case('s6_existing_out'); shutil.copytree(C/'SYNTHETIC_chain_s6_all_pass', bad, dirs_exist_ok=True); r = cli('stage6/tco.py',bad/'SYNTHETIC_matched.csv',bad/'SYNTHETIC_prices.csv','--out',bad/'SYNTHETIC_s6.csv'); log('stage6','s6_existing_out',bad/'SYNTHETIC_matched.csv','refuse to overwrite',r[2].splitlines()[-1],r[0],'OK' if r[0] else 'DEFECT')
# ---------- Statistics vs guide, through the CLI's own audit.json
for k_, w in ((1,72),(6,107),(100,162)):
    f = math.ceil(math.log(.05/(2*k_))/math.log(.95)); got = []
    for m in (w-1, w):
        d = case(f'stat_K{k_}_n{m}'); s = S5(m, cells=[(f'c{i}','N',1) for i in range(k_)]); s.write(); (d/'trial').mkdir(); [shutil.copy(s.d/x, d/'trial'/x) for x in ('domain.csv','layouts.csv','roster.csv','outcomes.csv','thresholds.json')]
        rc,o,e = lock(d); rc,o,e = ev(d, o); got.append((rc, o, json.loads((d/'s5/audit.json').read_text())['minimum_n_zero_failures']))
    ok = f == w and got == [(3,'L1 UNPROVEN',w),(0,'L1 PASS',w)]; log('stage5', f'stat_K{k_}', d/'trial', f'min visits {w}: n={w-1} UNPROVEN exit 3, n={w} PASS exit 0', f'formula {f}; {got}', got[-1][0], 'OK' if ok else 'DEFECT')
# ---------- merge the 24+ stored cases
G = {'결과를 바꿈':'DEFECT','범위를 좁힘':'UNCLEAR','사소':'UNCLEAR','거절됨(문제 없음)':'OK'}; old = {(r['no'],r['input']): r for r in rcsv(K.parents[1]/'wt_DE/research/palo_validation_20261222/stage4/kitcheck/k5_adversarial.csv')}
K5 = []; five = {'4-1','4-2','4-7','5-1','5-2','5-5','5-6','5-7','5-8','5-9','5-10','6-1','6-2'}
for r in rcsv(K/'SYNTHETIC_k5_adversarial.csv'):
    note, ex, dn = r['note'].rsplit(' || ', 2); q = old[r['no'], r['input']]; grp = ('REPORTED24_file_detectable' if r['no'] in five else 'REPORTED24_not_in_file') if r['grade'] == '결과를 바꿈' else 'other_reported' if r['no'] != '대조' else 'control'
    K5.append(dict(tool='stage'+r['tool'], case=dn[10:], input_file='cases/'+dn, expected_behaviour=f"{r['input']} -> {r['correct']}", observed_behaviour=r['got'], exit_code=ex[5:], verdict=G[r['grade']], note=f"[{grp}] {'changes the verdict silently' if grp.startswith('REP') else 'accepted' if grp[0]=='o' else 'rejected or failed visit as documented'}; stored output {'same' if q['got']==r['got'] else 'DIFFERENT: '+q['got']}. {note}"))
assert sum('REPORTED24' in r['note'] for r in K5) == 24
cols = list(R[0]); wcsv(K/'tool_check_E.csv', cols, [[r[c] for c in cols] for r in K5+R])
from collections import Counter; print(Counter(r['verdict'] for r in K5), Counter(r['verdict'] for r in R), 'stored differs:', sum('DIFFERENT' in r['note'] for r in K5))
