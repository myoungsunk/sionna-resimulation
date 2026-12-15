from pathlib import Path
import subprocess,re,hashlib
g=Path(__file__).resolve().parent/'data'
def git(*args,**kw):return subprocess.check_output(['git','-C',str(g),*args],**kw)
keep={}
for l in git('ls-tree','-r','1690fb5b').decode().splitlines():
 m,p=l.split('\t')
 if re.fullmatch(r'README.md|SHA256SUMS|\.gitattributes|ekf_export/.*|map_reference/(README.md|SHA256SUMS|tools/.*|map/.*|trajectories/.*)|\w+_rf/(collection/rosbag/rosbag_0.db3|collection/capture/(rf_stream/route_001/(segments.tsv|clock_fit.json)|route_progress.json)|events.jsonl)',p):
  keep[p]=m.split()[-1]
oids=list(set(keep.values()))
print(len(oids))
git('fetch','--quiet','--no-tags','--no-write-fetch-head','--filter=blob:none','origin','--stdin',input=('\n'.join(oids)+'\n').encode())
for p,h in keep.items():
 b=git('cat-file','blob',h)
 assert hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==h
 (g/p).parent.mkdir(exist_ok=True,parents=True)
 (g/p).write_bytes(b)
 if b.startswith(b'version https://git-lfs'):print(p,b.decode().splitlines()[-1])
