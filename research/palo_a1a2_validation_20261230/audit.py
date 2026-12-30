from pathlib import Path
import hashlib,csv,tarfile,os,sys,re
b=Path(os.environ['LANE_PATH'])
class Stream:
 def __init__(self,f):self.f=f;self.h=hashlib.sha256()
 def read(self,n=-1):
  buf=self.f.read(n)
  self.h.update(buf)
  return buf
def writer(p,header):
 f=open(p,'w',newline='',encoding='utf8');w=csv.writer(f);w.writerow(header.split());return f,w
ff,fw=writer('members.csv','tar path offset size sha256')
sf,w=writer('audit.csv','tar bytes sha256 expected outer members pi_entries matched different missing extra')
for p in sorted(b.glob('*.tar')):
 files={}
 with p.open('rb') as f:
  st=Stream(f)
  with tarfile.open(fileobj=st,mode='r|',bufsize=1024*256) as tar:
   for q in tar:
    if not q.isfile():continue
    h=hashlib.sha256()
    with tar.extractfile(q) as fi:
     while block:=fi.read(2**20):h.update(block)
    name=q.name.removeprefix('./')
    fw.writerow([p.name,name,q.offset_data,q.size,h.hexdigest()])
    files[name]=h.hexdigest()
  while st.read(2**20):pass
 sums=next((i for i in [Path(str(p)+'.sha256'),Path(str(p)+'.pisha')] if i.exists()),None)
 expected=sums.read_text(encoding='utf-8-sig').strip().split()[0] if sums else ''
 chk=next((i for i in [Path(str(p)+'.pi_sha256sums.txt'),p.with_suffix('.pi_sha256sums.txt')] if i.exists()),None)
 side={}
 if chk:
  for ln in chk.read_text(encoding='utf-8-sig').splitlines():
   if ln.strip():
    h,n=ln.split(maxsplit=1);side[n.lstrip('*').removeprefix('./')]=h
 shared=set(files)&set(side); bad=sum(files[k]!=side[k] for k in shared)
 stat=[p.name,p.stat().st_size,st.h.hexdigest(),expected,st.h.hexdigest()==expected,len(files),len(side),len(shared)-bad,bad,len(side.keys()-files.keys()),len(files.keys()-side.keys()) if chk else '']
 w.writerow(stat);sf.flush();ff.flush();print(p.stem,*stat[4:],flush=True)
sf.close();ff.close()
