import json,glob,statistics as st,os
B='D:/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/run3_fafb_20261128/fusion_fafb13_20261206/'
fs=sorted({f.replace('\\','/') for d in glob.glob(B+'*FIELD*')+glob.glob(B+'*STALE*')+glob.glob(B+'*STALL*') for f in glob.glob(d+'/**/capture/runtime_diagnostics.jsonl',recursive=True) if 'validation' not in f})
print(len(fs)); seen=set()
for f in fs:
    rows=[]
    for l in open(f,encoding='utf8',errors='replace'):
        try: rows.append(json.loads(l))
        except Exception: pass
    if not rows or 'mono' not in rows[0]: continue
    key=(rows[0]['mono'],len(rows))
    if key in seen: continue
    seen.add(key)
    s=rows[0]['mono']; C=[d for d in rows if 'lt_cpu' in d]
    end=max([d['mono'] for d in rows if d.get('event')=='CMD' and (d.get('v') or d.get('w'))] or [s])
    first=min([d['mono'] for d in rows if d.get('event')=='CMD' and (d.get('v') or d.get('w'))] or [s])
    n=[(round(b['mono']-a['mono'],3),round(a['mono']-s,1),a.get('event'),b.get('event')) for a,b in zip(rows,rows[1:]) if first<a['mono']<end and b['mono']-a['mono']>.095]
    reas=[d.get('reason') for d in rows if d.get('event')=='LATCH'][:1]
    print(f.replace(B,'').replace('/F6_execute_E1/collection/capture/runtime_diagnostics.jsonl','')[-70:],'len',round(end-s),'CMD',len(C),'stalls>95ms',n,reas)
    if len(n) and ('r04b' in f or 'R49H' in f):
        t0=s+n[0][1]; S=[d for d in rows if 'lt_threads' in d and abs(d['mono']-t0)<6]
        for a,b in zip(S,S[1:]):
            dl={k:round(v-a['lt_threads'].get(k,0),2) for k,v in b['lt_threads'].items() if v-a['lt_threads'].get(k,0)>.02}
            print('   ',round(a['mono']-s,1),round(b['mono']-a['mono'],2),dl)
        for d in rows:
            if abs(d['mono']-t0)<.35: print('   >',round(d['mono']-s,3),{k:v for k,v in d.items() if k not in('mono','stamp_ns','lt_threads','snapshot')} if d['event']!='SCAN_OBSERVATION' else 'SCAN')
