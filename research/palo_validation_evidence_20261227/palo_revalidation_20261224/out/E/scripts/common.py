import os; KEEP = bool(os.environ.get('KEEP_CASES'))
import csv, json, subprocess, sys, tempfile, hashlib
from pathlib import Path
K = Path(__file__).resolve().parents[1]; TOOLS = K.parents[1]/'wt_DE/research/palo_validation_20261222/kit46/tools'
import shutil, itertools
CASES = K/'cases'; CALLS = []; _n = itertools.count()
def snap(d):
    p = CASES/f'_tmp{next(_n):04d}'; shutil.copytree(d, p); CALLS.append(p)
def cli(tool, *a):
    r = subprocess.run([sys.executable,'-B',str(TOOLS/tool),*map(str,a)],capture_output=True,text=True,encoding='utf-8')
    return r.returncode, r.stdout.strip(), r.stderr.strip()
def wcsv(p, header, rows):
    with open(p,'w',encoding='utf-8',newline='') as f: w = csv.writer(f); w.writerow(header); w.writerows(rows)
def rcsv(p):
    with open(p,encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
# ---- Stage 4
F4 = ('block_id design_id n_expected n_scored_h10 n_scored_h1g n_scored_h2 n_scored_h3 L_h10 L_h1g L_h2 L_h3 p95_h2_m p95_h3_m '
      'out2_h2 out2_h3 fail_h2 fail_h3 outage_h2_s outage_h3_s').split()
def cfg4(ids, **k):
    c = dict(design_id='d1',block_ids=ids,min_blocks=2,alpha=.05,min_gain=.5,min_dpol=.5,pos_ni_pct=10,out2_ni_pp=5,fail_ni_pp=2,
        outage_ni_s=1,outage_cap_s=10,fail_improve_pp=5,seed=7,draws=5000,denominator_policy='x',loss_unit='deg',loss_definition='x',failure_definition='x')
    c.update(k); return c
def run4(rows, cfg, header=F4):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); wcsv(t/'b.csv',header,rows); (t/'c.json').write_text(json.dumps(cfg))
        rc,o,e = cli('stage4/paired_blocks.py','--input',t/'b.csv','--config',t/'c.json','--out',t/'o.csv')
        (t/'stderr.txt').write_text(e,encoding='utf-8'); (t/'exit.txt').write_text(str(rc)); KEEP and snap(t)
        return rc, (json.loads(o) if rc == 0 else None), (rcsv(t/'o.csv') if rc == 0 else None), e
# ---- Stage 5
H5 = dict(domain='cell,heading,area_m2',layouts='layout,n_installed,k_active,method,tag_deg,anchor_ids,scene_id',
    roster='layout,cell,heading,block,expected_samples',
    outcomes='layout,cell,heading,block,actual_samples,all_valid,max_position_m,max_heading_deg,max_age_s,max_task_m')
TH = dict(example_only=False,alpha=.05,p_required=.95,max_position_m=.3,max_heading_deg=5,max_age_s=1,max_task_m=None)
class S5:
    """합성 Stage 5 입력. 기본은 셀 하나, 배치 하나(H3), 전부 성공."""
    def __init__(s, n=72, cells=(('c1','N',1),), lay=(('L1',1,1,'H3',22.5,'a1','s'),), blocks=None, th=None):
        s.t = tempfile.TemporaryDirectory(); s.d = Path(s.t.name); s.n = n
        s.blocks = blocks or [str(i) for i in range(1,n+1)]; s.dom=[list(c) for c in cells]; s.lay=[list(l) for l in lay]
        s.th = dict(TH, **(th or {})); s.H = dict(H5)
        s.ros = [[l[0],c[0],c[1],b,10] for l in s.lay for c in s.dom for b in s.blocks]
        s.out = [[*r[:4],10,1,.1,2,.2,''] for r in s.ros]
    def write(s):
        for k,r in (('domain',s.dom),('layouts',s.lay),('roster',s.ros),('outcomes',s.out)): wcsv(s.d/(k+'.csv'),s.H[k].split(','),r)
        (s.d/'thresholds.json').write_text(json.dumps(s.th))
    def lock(s, mode='pose', name='lock.json'):
        rc,o,e = cli('stage5/certify_strict.py','lock','--input',s.d,'--lock',s.d/name,'--mode',mode); return rc,o,e
    def evaluate(s, dig, name='lock.json', out='res'):
        rc,o,e = cli('stage5/certify_strict.py','evaluate','--input',s.d,'--lock',s.d/name,'--expected',dig,'--out',s.d/out)
        return rc,o,e,(s.d/out)
    def run(s, mode='pose'):
        import shutil; (s.d/'lock.json').unlink(missing_ok=True); shutil.rmtree(s.d/'res',ignore_errors=True)  # 임시 폴더 안, 재실행용
        s.write(); rc,o,e = s.lock(mode)
        r = (rc,'LOCK_REJECTED',e,None) if rc else s.evaluate(o)
        (s.d/'stderr.txt').write_text(r[2],encoding='utf-8'); (s.d/'exit.txt').write_text(str(r[0])); KEEP and snap(s.d)
        return r
# ---- Stage 6
F6 = ('site_fixed site_operation_yr anchor_hw anchor_install anchor_survey anchor_cal anchor_maintenance_yr anchor_operation_yr '
      'robot_hw robot_premium robot_cal robot_maintenance_yr robot_operation_yr').split()
L6 = 'pair_id role layout_id site_id mission_id service_spec_id capacity_robots years currency robots stage5_status n_anchors'.split()
def run6(lay, costs, hl=L6, hc=('layout_id','case',*F6,'source_note')):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); wcsv(t/'l.csv',hl,lay); wcsv(t/'c.csv',hc,costs)
        rc,o,e = cli('stage6/tco.py',t/'l.csv',t/'c.csv','--out',t/'o.csv')
        (t/'stderr.txt').write_text(e,encoding='utf-8'); (t/'exit.txt').write_text(str(rc)); KEEP and snap(t)
        return rc, (rcsv(t/'o.csv') if rc == 0 else None), e
def costrows(name, lo, ba=None, hi=None):
    return [[name,c,*[d.get(f,0) for f in F6],'synthetic'] for c,d in (('low',lo),('base',ba or lo),('high',hi or ba or lo))]
