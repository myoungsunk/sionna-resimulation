import json,hashlib,os,sys
from pathlib import Path
d=json.load(open('research/pol_heading_causal_20261221/P8b/run_info.json',encoding='utf8'))
print({k:(type(v).__name__,len(v) if hasattr(v,'__len__') else v) for k,v in d.items()})
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
for sec,v in d.items():
    if not isinstance(v,dict): print(sec,':',str(v)[:400]); continue
    ok=bad=miss=0; other=[]
    for k,h in v.items():
        if isinstance(h,str) and len(h)==64:
            cands=[Path(k),Path('research/pol_heading_causal_20261221/P8b')/k,Path('research/pol_heading_causal_20261221')/k]
            p=next((c for c in cands if c.exists()),None)
            if p is None: miss+=1; print('MISSING',sec,k); continue
            if sha(p)==h: ok+=1
            else: bad+=1; print('MISMATCH',sec,k, os.path.getmtime(p))
        else: other.append((k,str(h)[:200]))
    print(sec,'ok',ok,'bad',bad,'missing',miss,'other',other[:8])
