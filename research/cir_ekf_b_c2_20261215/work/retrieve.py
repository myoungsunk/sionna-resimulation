import os, subprocess as sp, sys, hashlib, json, re
from pathlib import Path
here=Path(__file__).resolve().parent
src=here/'src'
os.chdir(src)
os.environ.update(GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='never',GIT_LFS_SKIP_SMUDGE='1')
def git(*args):
    return sp.check_output(['git',*args],text=True,encoding='utf-8').strip()
def check_stop():
    if os.environ.get('MANAGED_PROCESS_STOP_FILE') and Path(os.environ['MANAGED_PROCESS_STOP_FILE']).exists():
        sys.exit(2)
def sha(path):
    with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def report(*msg):
    print(*msg,flush=True)
    with (here/'fetch.log').open('a',encoding='utf-8') as f:print(*msg,file=f)
assert git('remote','get-url','origin')=='https://github.com/myoungsunk/sionna-resimulation.git'
c='data/b_c2_r13_20261211/'
b='research/rf_lp_selected_7_datasets_20261002/'
targets={
    'sweep':('ec42188d424127f4aaba88cd75d3b4ea25891983',['CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip','CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip.sha256','README_KO.md']),
    'bench':('78435de39951859d050f906fa7b4bd0ebbf65355',[b]),
    'c2':('b2438d92d12e396defb014817c4ec099623e49ab',[c+x for x in ['C2/','README.md','WITHHELD.txt','station_sweep/DATA_FUSION_20261206/','ekf_export/rf_txn_C2.csv','ekf_export/rfb5.py','ekf_export/bagread.py','ekf_export/rf_txn_export.py','ekf_export/rf_txn_export.txt']])
}
manifest={}
for ref,(commit,paths) in targets.items():
    check_stop()
    assert git('rev-parse','refs/heads/'+ref)==commit
    report('Fetching',ref,commit)
    files=git('ls-tree','-r',commit,'--',*paths).splitlines()
    selected={}
    for line in files:
        meta,p=line.split('\t')
        if p.endswith('.gitattributes'):continue
        assert meta.startswith('100644 blob ') or meta.startswith('100755 blob ')
        selected[p]=meta.split()[-1]
    assert selected
    wants=('\n'.join(selected.values())+'\n').encode()
    outline=sp.check_output(['git','--no-lazy-fetch','cat-file','--batch-check'],input=wants)
    missing=[line.split()[0] for line in outline.splitlines() if line.endswith(b' missing')]
    if missing:
        sp.run(['git','-c','fetch.negotiationAlgorithm=noop','fetch','--quiet','--no-tags','--no-write-fetch-head','--no-recurse-submodules','--no-auto-maintenance','--no-filter','origin',*[oid.decode() for oid in missing]],check=True)
    for p,oid in selected.items():
        path=Path(p)
        path.parent.mkdir(exist_ok=True,parents=True)
        data=sp.check_output(['git','--no-lazy-fetch','cat-file','blob',oid])
        assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==oid
        path.write_bytes(data)
        entry=dict(ref=ref,commit=commit,blob=oid,size=len(data),sha256=hashlib.sha256(data).hexdigest())
        if data.startswith(b'version https://git-lfs.github.com/spec/v1'):
            digest=re.search(rb'oid sha256:([a-f0-9]{64})',data)[1].decode()
            size=int(re.search(rb'size (\d+)',data)[1])
            entry.update(sha256=digest,size=size,lfs=True)
            report('LFS',p,size,digest)
        manifest[p]=entry
    report('Files',ref,len(selected))
(here/'source.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
for p,entry in sorted(manifest.items(), key=lambda kv: kv[1]['size']):
    if not entry.get('lfs'):continue
    check_stop()
    path=Path(p)
    data=path.read_bytes()
    report('Downloading',p)
    tmp=path.with_suffix(path.suffix+'.part')
    with tmp.open('wb') as output:
        sp.run(['git','lfs','smudge','--',p],input=data,stdout=output,env={**os.environ,'GIT_LFS_SKIP_SMUDGE':'0'},check=True)
    assert tmp.stat().st_size==entry['size'] and sha(tmp)==entry['sha256'],p
    tmp.replace(path)
    report('Verified',p,path.stat().st_size)
report('ALL VERIFIED',len(manifest),sum(e['size'] for e in manifest.values()))
