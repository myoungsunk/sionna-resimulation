from pathlib import Path
import sys,ast,re,json,os,hashlib
a=Path(__file__).resolve().parent
p=Path(sys.argv[1])
s=p.read_text(encoding='utf-8-sig')
code=s.split("script_code = r'''")[1].split("\n'''\n")[0]+'\n'
for i in (10,11):
 body=s.split('code_event_index='+str(i)+'\n')[1].split('\nassert old_re in code')[0]
 pair={v:ast.literal_eval(re.search(v+r" = ('''.*?''')",body,re.S).group(1)) for v in ('old_re','new_re')}
 assert code.count(pair['old_re'])==1
 code=code.replace(pair['old_re'],pair['new_re'])
ast.parse(code)
(a/'as_supplied.py').write_bytes(code.encode())
m=json.loads((a.parent/'v5/manifest.json').read_bytes())
j={k:m[k] for k in ('governance','repo','role','upstream','source_commit','branch')}
j.update(question="R30-blind-v5-C6-C7-6",run=sys.argv[2],thread=os.environ['CODEX_THREAD_ID'],attachment_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),supplied_sha256=hashlib.sha256(code.encode()).hexdigest(),r30_data="1690fb5b0ded3da3ac2642715ceac0dfb3cae6d8",cir_data="ec42188d424127f4aaba88cd75d3b4ea25891983",contract="R5 scale=1.008314, kappa_s=7.309, kappa_r=6.98, 22st_lin contR M5/M4, matched and fixed, paired 20 seeds, no fitting or selection, no v6",claims="descriptive within these drives; clustered seeds, map references; no adoption or independent audit")
(a/'manifest.json').write_text(json.dumps(j,indent=2))
