import hashlib, json, sys
from pathlib import Path
REPO=Path('D:/SLAM_bot'); P4=REPO/'research/pol_heading_causal_20261221/P4'
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<22),b''): h.update(b)
    return h.hexdigest()
ri=json.loads((P4/'run_info.json').read_text(encoding='utf-8'))
res={}
for sec,base in (('input_sha256',REPO),('script_sha256',P4),('document_sha256',P4),('output_sha256',P4)):
    bad=[]; 
    for k,v in ri[sec].items():
        p=base/k
        if not p.exists(): bad.append((k,'MISSING')); continue
        if sha(p)!=v: bad.append((k,'MISMATCH'))
    res[sec]=(len(ri[sec]),bad)
# files on disk not in run_info
disk={str(p.relative_to(P4)).replace('\\','/') for p in list((P4/'runs').glob('*'))+list((P4/'figures').glob('*'))+list((P4/'code').glob('*')) if p.is_file()}
res['not_listed']=sorted(disk-set(ri['output_sha256'])-set(ri['script_sha256']))
bad=[];n=0
for l in (P4/'server_raw_h/SERVER_SHA256SUMS').read_text().splitlines():
    h,f=l.split(); n+=1
    if sha(P4/'server_raw_h'/f.lstrip('*'))!=h: bad.append(f)
res['server_raw_h']=(n,bad)
man=json.loads((P4/'server_trace/rt1/RUN_MANIFEST.json').read_text()); bad=[]
for r in man['receipts']:
    p=P4/'server_trace/rt1'/r['path']
    if not p.exists() or sha(p)!=r['sha256']: bad.append(r['path'])
res['trace_vs_manifest']=(len(man['receipts']),bad[:10],len(bad))
print(json.dumps(res,indent=1))
