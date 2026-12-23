"""Synthetic plumbing tests. No empirical observations or approved thresholds."""
import csv,json,subprocess,sys,tempfile
from pathlib import Path
import paired_blocks as p
cfg=dict(design_id='test',block_ids=['b'+str(i) for i in range(5)],min_blocks=5,
    alpha=.1,min_gain=.01,min_dpol=.1,pos_ni_pct=5,out2_ni_pp=2,fail_ni_pp=2,
    outage_ni_s=1,outage_cap_s=5,fail_improve_pp=.1,seed=1,draws=3000,
    denominator_policy='synthetic only',loss_unit='m',loss_definition='synthetic',failure_definition='synthetic')
rows=[['b'+str(i),'test']+[100]*5+[4,4.2,3,2+.04*i,1,.8+.01*i,.3,.1+.01*i,.8,.2+.01*i,3,1+.1*i] for i in range(5)]
def run(r,c,want):
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);(d/'cfg').write_text(json.dumps(c))
        with (d/'in').open('w',newline='') as f: csv.writer(f).writerows([p.FIELDS]+r)
        ret=subprocess.run([sys.executable,'-B',str(Path(p.__file__)),'--config',str(d/'cfg'),'--input',str(d/'in'),'--out',str(d/'out')],capture_output=True,text=True)
        if want is None:assert ret.returncode and not (d/'out').exists()
        else:
            assert ret.returncode==0,ret.stderr
            assert json.loads(ret.stdout)['screen']==want,ret.stdout
            with (d/'out').open() as f:
                m=list(csv.DictReader(f)); assert len(m)==6
                if want=='JOINT':assert abs(float(m[1]['mean'])-1.12)<1e-10
                if want=='UNRESOLVED':assert m[3]['interval']=='DEGENERATE'
def change(idx,fn):
    out=[x.copy() for x in rows]
    for i,x in enumerate(out):x[idx]=fn(i)
    return out
run(rows,cfg,'JOINT')
run(rows,dict(cfg,fail_improve_pp=90),'GAIN_WITH_GUARDS')
run(change(-3,lambda i:.8),cfg,'UNRESOLVED')
run(change(12,lambda i:1.2+.01*i),cfg,'LOSS_OR_CAP_BREACH')
run(rows+[rows[0]],cfg,None);run(rows[:-1],cfg,None)
run(change(6,lambda i:50),cfg,None);run(change(9,lambda i:'NaN'),cfg,None)
run(rows,dict(cfg,min_gain=None),None);run(rows,dict(cfg,extra=1),None)
print('PASS 10 synthetic cases')
