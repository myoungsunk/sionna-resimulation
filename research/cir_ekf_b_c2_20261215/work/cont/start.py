from pathlib import Path
import os,sys,json,time,hashlib
import ekf_v3_model_continuity_test as ekf
a=Path(__file__).resolve().parent
w=a.parent
m=json.loads((a/'manifest.json').read_bytes())
run,basis,model=sys.argv[1:]
assert os.environ['MANAGED_PROCESS_THREAD_ID']==m['thread'] and os.environ['MANAGED_PROCESS_RUN_ID']==m['run']
assert run in ('B','C2') and basis in ('R2','box') and model in ('M4','M5')
assert hashlib.sha256((a/'ekf_v3_model_continuity_test.py').read_bytes()).hexdigest()==m['script_executed']
os.environ['CONT_PART']=basis+'_'+model
out=a/f'{run}_{basis}_{model}'
out.mkdir(exist_ok=True)
r=dict(run=m['run'],resource=os.environ['MANAGED_PROCESS_ID'],started=time.time(),part=out.name,script=m['script_executed'],threads=os.environ['OPENBLAS_NUM_THREADS'])
assert r['threads']=='1'
sys.argv=['ekf_v3_model_continuity_test.py','--stage',m['stage'],'--r5-dir',str(w/'v4/ekf_input'),'--'+run.lower()+'-dir',str(w/('v4b/run' if run=='B' else 'v4/ekf_input')),'--out-dir',str(out)]
r['argv']=sys.argv
(out/'receipt.json').write_text(json.dumps(r,indent=2))
ekf.main()
r.update(completed=time.time())
(out/'receipt.json').write_text(json.dumps(r,indent=2))
print("PASS",out.name,flush=True)

