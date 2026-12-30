from pathlib import Path
import csv,os,hashlib,time,re
b=Path(os.environ['LANE_PATH'])
cache=Path('private');cache.mkdir(exist_ok=True)
def need(n):
 if 'F6_execute_E1/collection/capture/' not in n:return False
 return n.endswith(('/capture/capture.json','/capture/checkpoint.json','/tag_raw.rfb5','/receipt.json','/request.json','/capture/scans/P001.npz'))
done=set()
while True:
 ars=[q['tar'] for q in csv.DictReader(open('audit.csv')) if q['outer']=='True']
 if len(ars)!=34 or len(ars)!=len(list(b.glob('*.tar'))):raise ValueError('Check LANE_PATH and all 34 outer hashes first')
 for ar in ars:
  if ar in done:continue
  rows=[q for q in csv.DictReader(open('members.csv')) if q['tar']==ar and need(q['path'])]
  with open(b/ar,'rb') as f:
   for q in rows:
    dest=cache/q['sha256']
    if dest.exists() and dest.stat().st_size==int(q['size']):continue
    f.seek(int(q['offset'])); z=f.read(int(q['size']))
    assert hashlib.sha256(z).hexdigest()==q['sha256']
    dest.write_bytes(z)
  done.add(ar);print(ar,len(rows),flush=True)
 if len(done)==len(list(b.glob('*.tar'))) or os.getenv('STOP_CACHE'):break
 time.sleep(1)
