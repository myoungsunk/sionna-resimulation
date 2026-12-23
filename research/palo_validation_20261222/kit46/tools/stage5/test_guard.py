"""Synthetic dry run and regression tests for certify_strict.py. No field observations."""
import argparse,csv,math,sys,tempfile
from pathlib import Path
import certify_strict as g

def fixture(loc,n=128,mode='pose',mix=False):
    loc.mkdir(parents=True,exist_ok=False)
    def csvfile(stem,rows):
        with (loc/(stem+'.csv')).open('w',encoding='utf-8',newline='') as h:
            w=csv.writer(h); w.writerow(g.HEADERS[stem].split(','));w.writerows(rows)
    sec=mode=='position'
    cfg=dict(example_only=False,alpha=.05,p_required=.95,max_position_m=.3,max_heading_deg=None if sec else 5,max_age_s=.5,max_task_m=None if sec else .4)
    (loc/'thresholds.json').write_text(g.encode(cfg),encoding='utf-8')
    csvfile('domain',[['c1','straight',2],['c2','straight',1],['c2','turn',1]])
    if sec:lis=[['L1',3,3,'T3','','a b c','demo'],['L2',4,4,'T4','','a b c d','demo']]
    else:lis=[['L1',1,1,'H3',22.5,'007','demo'],['L2',3,3,'R3','','a b|c','demo']]
    csvfile('layouts',lis)
    rows=[[l,c,h,str(i),10] for l in ('L1','L2') for c,h in (('c1','straight'),('c2','straight'),('c2','turn')) for i in range(1,n+1)]
    csvfile('roster',rows)
    v=[]
    for r in rows:
        e=.5 if mix and r[0]=='L2' and r[2]=='turn' else .1
        v.append([*r,1,e,'' if sec else 2,.3,'' if sec else .2])
    csvfile('outcomes',v)
def trial(dir,n=128,mode='pose',change=None,after=False):
    p=dir/'input'
    fixture(p,n,mode)
    lock=dir/'frozen.json'
    if change and not after:change(p)
    k=g.freeze(p,mode,lock)
    if change and after:change(p)
    return g.evaluate(p,lock,k,dir/'result')
def textreplace(f,old,new,all_=False):
    def replace(p):
        q=p/f
        txt=q.read_text(encoding='utf-8')
        assert old in txt
        q.write_text(txt.replace(old,new,-1 if all_ else 1),encoding='utf-8')
    return replace
def runtests():
    def run(*a,**kw):
        with tempfile.TemporaryDirectory() as d: return trial(Path(d),*a,**kw)
    assert all(z['status']=='PASS' for z in run())
    assert all(z['status']=='PASS' for z in run(mode='position'))
    assert all(z['status']=='UNPROVEN' for z in run(106))
    assert all(z['status']=='PASS' for z in run(107))
    for file,old,new,after in [
        ('thresholds.json','0.3','Infinity',False),('thresholds.json','max_task_m','max_task',False),
        ('thresholds.json','false','true',False),('thresholds.json','0.3','-0.3',False),
        ('layouts.csv','H3','H2',False),('layouts.csv','R3','R2',False),('layouts.csv','007','a|b',False),('layouts.csv','a b|c','a a|c',False),
        ('layouts.csv','scene_id','worst_lcb',False),('roster.csv',',128,10',',01,10',False),
        ('roster.csv',',128,10',',1,10',False),('roster.csv',',128,10',',128,11',False),
        ('roster.csv','L1,c1,straight,1,10\n','',False),
        ('thresholds.json','0.3','0.4',True),('domain.csv','c1','c3',True),
        ('outcomes.csv','L1','L3',True),('outcomes.csv','L1,c1,straight,1,10','L1,c1,straight,2,10',True)
    ]:
        try:run(change=textreplace(file,old,new),after=after)
        except ValueError:pass
        else:raise AssertionError((file,old,new))
    def empty(p): (p/'outcomes.csv').write_text(g.HEADERS['outcomes']+'\n',encoding='utf-8')
    assert all(z['status']=='UNPROVEN' for z in run(change=empty))
    assert run(change=textreplace('outcomes.csv','L1,c1,straight,1,10,1,0.1,2,0.3,0.2\n',''))[0]['status']=='UNPROVEN'
    for bad in (',10,1,NaN,',',10,1,Infinity,',',10,0,0.1,',',10,1,-1,',',9,1,0.1,',',11,1,0.1,'):
        assert all(z['status']=='FAIL' for z in run(change=textreplace('outcomes.csv',',10,1,0.1,',bad,True)))
    assert g.bounds(71,71,0,.025,.95)[2]=='UNPROVEN'
    assert g.bounds(72,72,0,.025,.95)[2]=='PASS'
    lo,hi,s=g.bounds(0,72,0,.025,.95)
    assert math.isclose(hi,1-.025**(1/72)) and s=='FAIL'
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        fixture(d/'trial',mix=True)
        k=g.freeze(d/'trial','pose',d/'lock.json')
        res=g.evaluate(d/'trial',d/'lock.json',k,d/'audit')
        assert res[0]['status']=='PASS' and res[1]['status']=='FAIL'
        assert math.isclose(res[1]['coverage_lower'],2/3) and math.isclose(res[1]['coverage_upper'],2/3)
        assert res[0]['anchor_ids']=='007'
    print('PASS: simulated inputs only. Pose, position, missingness, invalid thresholds/IDs, pairing, lock, bounds, weighted coverage.')
if __name__=='__main__':
    par=argparse.ArgumentParser(description=__doc__);par.add_argument('--demo',type=Path);args=par.parse_args()
    if not args.demo:runtests()
    else:fixture(args.demo,mix=True);print('Synthetic trial written to',args.demo)
