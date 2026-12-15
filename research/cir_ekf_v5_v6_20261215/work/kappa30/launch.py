from execute import *
part,job=sys.argv[1:]
m=read(here/'manifest.json')
assert part in jobs and m['run']==os.environ['MANAGED_PROCESS_RUN_ID'] and m['thread']==os.environ['MANAGED_PROCESS_THREAD_ID']
assert os.environ['OPENBLAS_NUM_THREADS']=='1'
for n,h in m['code'].items():assert sha(here/n)==h
out=here/job;out.mkdir()
rec=dict(run=m['run'],part=part,resource=os.environ['MANAGED_PROCESS_ID'],manifest=sha(here/'manifest.json'),started=stamp(),argv=sys.argv[1:],threads=1)
def flush():save(out/'receipt.json',rec)
flush()
replay(part,out,rec,flush)
rec.update(completed=stamp(),sha256={p.name:sha(p) for p in out.iterdir() if p.is_file() and p.name!='receipt.json'})
flush()
print('done',part,rec['max_control_abs'])
