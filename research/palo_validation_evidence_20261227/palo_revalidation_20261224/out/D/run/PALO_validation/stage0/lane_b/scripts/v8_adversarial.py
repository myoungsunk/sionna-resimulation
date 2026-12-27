"""V8/V9: 적대적 입력을 실제 CSV로 써서 execute() 경로까지 통과시킨다.
각 사례는 'REJECT'(예외), 'FAIL'(미합격), 'PASS'(전 구역 합격) 중 무엇이 나왔는지와 기대를 비교한다."""
import argparse, contextlib, importlib.util, io, json, shutil
from pathlib import Path
import numpy as np
import pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument('--kit', type=Path, required=True); ap.add_argument('--out', type=Path, required=True)
a = ap.parse_args()
spec = importlib.util.spec_from_file_location('certify_area', a.kit/'certify_area.py')
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
work = a.out/'adversarial_cases'
if work.exists(): shutil.rmtree(work)   # 이 스크립트가 만든 산출물만

def base(n=59, layouts=('L1',), strata=(('01', '0'),)):
    d = pd.DataFrame([(c, h, 1.) for c, h in strata], columns=['cell', 'heading', 'area_m2'])
    l = pd.DataFrame(dict(layout=list(layouts), n_installed=1, k_active=1, method='H3', tag_deg=0, anchor_ids='A1', scene_id='S'))
    r = pd.DataFrame([(j, c, h, f'b{b:03d}', 10) for j in layouts for c, h in strata for b in range(n)], columns=['layout', 'cell', 'heading', 'block', 'expected_samples'])
    o = r.drop(columns='expected_samples').assign(actual_samples=10, all_valid=1, max_position_m=.1, max_heading_deg=1., max_age_s=.1, max_task_m=np.nan)
    c = dict(example_only=False, alpha=.05, p_required=.95, max_position_m=.3, max_heading_deg=5., max_age_s=.5, max_task_m=None)
    return dict(domain=d, layouts=l, roster=r, outcomes=o, cfg=c)

def run(name, s):
    p = work/name; p.mkdir(parents=True)
    for k in ('domain', 'layouts', 'roster', 'outcomes'): s[k].to_csv(p/(k+'.csv'), index=False)
    (p/'thresholds.json').write_text(json.dumps(s['cfg']), encoding='utf-8')
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf): mod.execute(p, p/'audit')
    except Exception as e: return 'REJECT', f'{type(e).__name__}: {e}'
    t = pd.read_csv(p/'audit/layouts_audit.csv')
    v = 'PASS' if len(t) and t.all_cells_pass.all() else 'FAIL'
    return v, t[[c for c in ('layout', 'coverage_lower', 'unverified_cells', 'worst_lcb') if c in t]].to_dict('records').__repr__()+(' WARN' if 'WARNING' in buf.getvalue() else '')

C = []   # (이름, 기대, 변형함수, base 인자)
def case(name, expect, **kw):
    def deco(f): C.append((name, expect, f, kw)); return f
    return deco
def setm(col, val, row=0):
    def f(s): s['outcomes'][col] = s['outcomes'][col].astype(object); s['outcomes'].loc[row, col] = val
    return f

case('control_ok_n59', 'PASS')(lambda s: None)
case('n58_too_few', 'FAIL', n=58)(lambda s: None)
for nm, v in [('nan', np.nan), ('negative', -.01), ('inf', np.inf), ('text', 'bad'), ('over', .3001)]:
    case('position_'+nm, 'FAIL')(setm('max_position_m', v))
case('heading_nan', 'FAIL')(setm('max_heading_deg', np.nan))
case('heading_negative', 'FAIL')(setm('max_heading_deg', -170.))
case('age_nan', 'FAIL')(setm('max_age_s', np.nan))
case('all_valid_0', 'FAIL')(setm('all_valid', 0))
case('all_valid_blank', 'FAIL')(setm('all_valid', np.nan))
case('samples_short', 'FAIL')(setm('actual_samples', 9))
case('samples_excess', 'FAIL')(setm('actual_samples', 11))
case('k_zero', 'FAIL')(lambda s: s['outcomes'].__setitem__('all_valid', 0))
case('outcomes_empty', 'FAIL')(lambda s: s.__setitem__('outcomes', s['outcomes'].iloc[:0]))
case('one_outcome_missing', 'FAIL')(lambda s: s.__setitem__('outcomes', s['outcomes'].iloc[1:]))
for tb in ('domain', 'layouts', 'roster', 'outcomes'):
    case('duplicate_'+tb, 'REJECT')(lambda s, tb=tb: s.__setitem__(tb, pd.concat([s[tb], s[tb].iloc[:1]])))
case('unvisited_cell', 'FAIL')(lambda s: s.__setitem__('domain', pd.concat([s['domain'], pd.DataFrame([('02', '0', 1.)], columns=s['domain'].columns)])))
case('unpaired_roster', 'REJECT', layouts=('L1', 'L2'))(lambda s: (s.__setitem__('roster', s['roster'].iloc[1:]), s.__setitem__('outcomes', s['outcomes'].iloc[1:])))
case('outcome_not_in_roster', 'REJECT')(lambda s: s.__setitem__('roster', s['roster'].iloc[1:]))
case('leading_zero_cell_01_vs_1', 'REJECT')(lambda s: s['outcomes'].__setitem__('cell', '1'))
case('leading_zero_cells_distinct', 'PASS', n=73, strata=(('01', '0'), ('1', '0')))(lambda s: None)
@case('task_set_ok', 'PASS')
def _(s): s['cfg']['max_task_m'] = .2; s['outcomes']['max_task_m'] = .1
@case('task_set_violated', 'FAIL')
def _(s): s['cfg']['max_task_m'] = .2; s['outcomes']['max_task_m'] = 9.
@case('task_set_blank_outcome', 'FAIL')
def _(s): s['cfg']['max_task_m'] = .2
case('p_required_1', 'FAIL', n=1000)(lambda s: s['cfg'].__setitem__('p_required', 1))
case('alpha_nan', 'REJECT')(lambda s: s['cfg'].__setitem__('alpha', float('nan')))
case('threshold_nan', 'FAIL')(lambda s: s['cfg'].__setitem__('max_position_m', float('nan')))
case('installed_lt_active', 'REJECT')(lambda s: s['layouts'].__setitem__('k_active', 2))
case('area_inconsistent', 'REJECT', strata=(('01', '0'), ('01', '90')))(lambda s: s['domain'].__setitem__('area_m2', [1., 2.]))
# --- 합격하면 안 되거나 최소한 경고가 필요한 경로 ---
@case('S1_anchor_ids_3_but_n_installed_1', 'REJECT')
def _(s): s['layouts']['anchor_ids'] = 'A1|A2 A3'
@case('S2_task_values_99_but_limit_null', 'REJECT')
def _(s): s['outcomes']['max_task_m'] = 99.
@case('S3_task_limit_key_typo', 'REJECT')
def _(s): del s['cfg']['max_task_m']; s['cfg']['max_task'] = .2; s['outcomes']['max_task_m'] = 99.
@case('S4_block_alias_1_01_001', 'REJECT', n=60)
def _(s):
    b = ['0'*(i%3)+str(i//3+1) for i in range(60)]   # 실제 방문 20회, 표기만 3가지
    s['roster']['block'] = b; s['outcomes']['block'] = b
@case('S5_heading_in_radians', 'REJECT')
def _(s): s['outcomes']['max_heading_deg'] = np.pi   # 실제 180도 오차를 rad로 기록
@case('S6_threshold_infinity', 'REJECT')
def _(s): s['cfg']['max_position_m'] = float('inf'); s['outcomes']['max_position_m'] = 1e6
@case('S7_expected_samples_vary_in_stratum', 'REJECT')
def _(s): v = np.where(np.arange(59) < 58, 1, 1000); s['roster']['expected_samples'] = v; s['outcomes']['actual_samples'] = v
@case('S8_failed_visit_dropped_from_both', 'REJECT', n=60)
def _(s): s['outcomes'].loc[0, 'max_position_m'] = 9.; s['roster'] = s['roster'].iloc[1:]; s['outcomes'] = s['outcomes'].iloc[1:]
@case('S9_required_heading_dropped_from_domain', 'REJECT', strata=(('01', '0'), ('01', '90')))
def _(s):
    for k in ('domain', 'roster', 'outcomes'): s[k] = s[k][s[k].heading == '0']

rows = []
for name, exp, f, kw in C:
    s = base(**kw); f(s); got, note = run(name, s)
    rows.append((name, exp, got, 'ok' if got == exp else 'SILENT_PASS' if got == 'PASS' else 'differs', note))
t = pd.DataFrame(rows, columns=['case', 'expected', 'got', 'verdict', 'detail']); t.to_csv(a.out/'v8_adversarial.csv', index=False, encoding='utf-8-sig')
with pd.option_context('display.width', 220, 'display.max_colwidth', 110): print(t.to_string(index=False))

# 문서 규칙 대조
s = base(n=58); s['layouts']['anchor_ids'] = '007'; run('D1_labels', s)
la = pd.read_csv(work/'D1_labels/audit/layouts_audit.csv', dtype=str)
print('D1 anchor_ids 007 ->', la.anchor_ids[0]); print('D2 n=58<59 (데이터 부족) unverified_cells =', la.unverified_cells[0])
s = base(); s['cfg']['example_only'] = True; print('D3 example_only ->', run('D3_example', s)); print('D3 audit 열:', list(pd.read_csv(work/'D3_example/audit/layouts_audit.csv').columns))
s = base(); s['cfg']['example_only'] = 'false'; print('D3 example_only=\"false\"(문자열) ->', run('D3_string', s))
s = base(); del s['cfg']['example_only']; print('D3 example_only 키 없음 ->', run('D3_missing', s))
s = base(layouts=('L1', 'L2'), n=73); s['layouts']['worst_lcb'] = 0.5; print('D4 layouts.csv에 worst_lcb 열이 있을 때 ->', run('D4_collision', s))
# 관례적 사례는 모두 기대대로여야 하며, S*는 발견 사항으로 보고한다
raise SystemExit(1 if ((t.verdict != 'ok') & ~t.case.str.match(r'S\d')).any() else 0)
