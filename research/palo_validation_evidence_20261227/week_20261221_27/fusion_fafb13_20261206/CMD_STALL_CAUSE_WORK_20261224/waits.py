import json,glob,statistics as st,bisect
B='D:/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/run3_fafb_20261128/fusion_fafb13_20261206/'
fs=sorted(f.replace('\\','/') for f in glob.glob(B+'R49[GH]_FIELD_20261222/x/*/run_*/F6_execute_E1/**/runtime_diagnostics*.jsonl',recursive=True))
for f in fs:
    rows=[json.loads(l) for l in open(f,encoding='utf8') if l.strip().endswith('}')]
    tk='mono' if 'mono' in rows[0] else 't'
    if f==fs[0]:
        print({k:v for k,v in next(d for d in rows if d.get('event')=='ODOM').items()}); print(next(d for d in rows if 'lt_threads' in d))
    s=rows[0][tk]; T=[d[tk] for d in rows]
    print('\n##',f.replace(B,'')[:30])
    R=[(i,d) for i,d in enumerate(rows) if d.get('lt_wall',9)<.5]
    w=[(d['lt_wall']-d['lt_cpu']-d.get('lt_sleep',0),d) for i,d in R]
    print(' wait median %.3f'%st.median(x for x,_ in w),'top waits:',[(round(d[tk]-s,1),round(x,3),d['lt_cpu'],'cmd',d['lt_cmd']) for x,d in sorted(w,key=lambda q:-q[0])[:8]])
    # whole-process silence: no row of any kind
    m=[(b-a,a-s,rows[i].get('event'),rows[i+1].get('event')) for i,(a,b) in enumerate(zip(T,T[1:]))]
    print(' longest silences',[(round(a,3),round(b,1),c,e) for a,b,c,e in sorted(m,reverse=True)[:8]])
    g=[d for d in rows if 'graph_age_max_s' in d]
    print(' graph_age top',sorted(((d['graph_age_max_s'],round(d[tk]-s,1)) for d in g if d['graph_age_max_s'] is not None),reverse=True)[:6])
