import json,glob,statistics as st
B='D:/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/run3_fafb_20261128/fusion_fafb13_20261206/'
fs=[f.replace('\\','/') for f in glob.glob(B+'R49[GH]_FIELD_20261222/x/*/**/runtime_diagnostics*.jsonl',recursive=True) if 'validation' not in f and '/run_' in f.replace('\\','/')]
print(len(fs))
for f in sorted(fs):
    rows=[json.loads(l) for l in open(f,encoding='utf8') if l.strip().startswith('{') and l.strip().endswith('}')]
    R=[d for d in rows if 'lt_cpu' in d]
    if not R: continue
    tk=next(k for k in('mono','t') if k in R[0]); s=rows[0].get(tk) or R[0][tk]
    print('\n',f.replace(B,'')[:70],'rows',len(rows),'CMD',len(R),'span',round(R[-1][tk]-s),'median cpu',round(st.median(d['lt_cpu'] for d in R),4))
    segs=('odom','read','apply','observer','clear','check','sleep')
    R=[d for d in R if d['lt_wall']<.5]; med=st.median(d['lt_cpu'] for d in R); big=[d for d in R if d['lt_cpu']>med+.025]
    print(' big-cpu passes',len(big))
    for d in big[-40:]:
        c={k:d.get('lt_'+k+'_cpu',0) for k in segs}; m=max(c,key=c.get)
        rest=d['lt_cpu']-sum(c[k] for k in('odom','clear','check','sleep'))
        print('  t %7.1f cpu %.3f wall %.3f cmd %.3f pre %.3f | top seg %s %.3f rest %.3f'%(d[tk]-s,d['lt_cpu'],d['lt_wall'],d.get('lt_cmd',0),d.get('lt_pre',0),m,c[m],rest))
