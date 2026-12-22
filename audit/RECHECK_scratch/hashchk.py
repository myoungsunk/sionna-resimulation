import json,hashlib,os,glob,time
def h(p): return hashlib.sha256(open(p,'rb').read()).hexdigest()
def mt(p): return time.strftime('%m-%d %H:%M',time.localtime(os.path.getmtime(p)))
# P9 final
j=json.load(open('P9/hashes_final.json',encoding='utf-8'))
for p,v in j['files'].items(): print('final',p,'OK' if h(p)==v else 'MISMATCH',mt(p))
r=json.load(open('P9/run_info.json',encoding='utf-8'))
for sec in ('script','plan','inputs','cited_sources','outputs'):
    bad=[];late=[];miss=[]
    for p,v in r[sec].items():
        if not os.path.exists(p): miss.append(p); continue
        if h(p)!=v: bad.append((p,mt(p)))
        if sec in('inputs',) and os.path.getmtime(p)>time.mktime((2026,12,22,13,8,0,0,0,-1)): late.append((p,mt(p)))
    print('P9',sec,len(r[sec]),'bad',bad,'missing',miss,'mtime>13:08',late)
# inputs newest mtime
print('P9 inputs newest', sorted((mt(p),p) for p in r['inputs'] if os.path.exists(p))[-4:])
# P8
r8=json.load(open('P8/run_info.json',encoding='utf-8'))
print('P8 results bad',[k for k,v in r8['results'].items() if h('P8/results/'+k)!=v], 'figs bad',[k for k,v in r8['figures'].items() if h('P8/figures/'+k)!=v],'code bad',[k for k,v in r8['code'].items() if h('P8/code/'+k)!=v])
for l in open('P8/runs/results_before_rerun.sha'):
    v,k=l.split(); k=k.lstrip('*')
    if h('P8/results/'+k)!=v: print('  differs from before_rerun',k)
fs=sorted(glob.glob('P8/runs/main/**/*',recursive=True)); fs=[f for f in fs if os.path.isfile(f)]
print('P8 main n',len(fs),'expected',r8['main_outputs'],'newest',max(mt(f) for f in fs))
# P8b
rb=json.load(open('P8b/run_info.json',encoding='utf-8'))
bad=[];miss=[]
for k,v in rb['outputs'].items():
    p='P8b/'+k
    if not os.path.exists(p): miss.append(k)
    elif h(p)!=v: bad.append((k,mt(p)))
print('P8b outputs',len(rb['outputs']),'bad',bad,'missing',miss)
onf=[os.path.relpath(f,'P8b').replace('\\','/') for f in glob.glob('P8b/**/*',recursive=True) if os.path.isfile(f)]
print('P8b files not in record',[f for f in onf if f not in rb['outputs']])
bad=[k for k,v in rb['inputs'].items() if not os.path.exists(k) or h(k)!=v]; print('P8b inputs',len(rb['inputs']),'bad',bad)
late=[(f,mt('P8b/'+f)) for f in onf if (f.startswith('results') or f.startswith('runs') or f.startswith('stage')) and os.path.getmtime('P8b/'+f)>time.mktime((2026,12,22,12,46,0,0,0,-1))]
print('P8b results/runs/stage mtime>12:46',late)
