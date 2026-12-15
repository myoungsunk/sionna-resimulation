from replay import *
from datetime import datetime,timezone
record=read(a/'manifest.json')
assert (os.environ['MANAGED_PROCESS_THREAD_ID'],os.environ['MANAGED_PROCESS_RUN_ID'])==(record['thread'],record['run'])
assert os.environ['OPENBLAS_NUM_THREADS']=='1'
for k,h in record['scripts'].items():assert sha(a/k)==h
for k,h in record['inputs'].items():
 if k.endswith(('.pkl','.py','.csv')): assert sha(w.parent/k)==h,k
job,folder=sys.argv[1:];run,basis=job.split('_')
assert run in ('B','C2') and basis in ('R2','box')
out=a/folder;out.mkdir()
receipt=dict(id=os.environ['MANAGED_PROCESS_ID'],run=record['run'],started=datetime.now(timezone.utc).isoformat(),argv=sys.argv,manifest=sha(a/'manifest.json'),blas_threads=1)
save(out/'receipt.json',receipt)
res=execute(run,basis,out)
receipt.update(result=res,finished=datetime.now(timezone.utc).isoformat(),hashes={p.name:sha(p) for p in out.glob('*.csv')})
save(out/'receipt.json',receipt)
print('PASS',job)

