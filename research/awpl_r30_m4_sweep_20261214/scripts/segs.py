import json,sys,numpy as np
def segs(d,nmax=10):
    S={}
    for l in open(f'{d}/events.jsonl'):
        e=json.loads(l)
        if e.get('event')=='ROUTE_PHASE' and e['phase'] in ('DEPARTURE','MOTION'):
            k=e['station_index']; S[k]=min(S.get(k,1e18),e['phase_started_mono'])
    O=[json.loads(l) for l in open(f'{d}/collection/capture/rf_odom.jsonl')]
    t=np.array([o['source_mono'] for o in O]); c=np.array([o['corrected_odom'] for o in O])
    ks=sorted(S); out=[]
    for i,k in enumerate(ks[:nmax]):
        a=S[k]; b=S[ks[i+1]] if i+1<len(ks) else t[-1]
        pa=np.array([np.interp(a,t,c[:,j]) for j in range(2)]); pb=np.array([np.interp(b,t,c[:,j]) for j in range(2)])
        ya=np.interp(a,t,np.unwrap(c[:,2])); yb=np.interp(b,t,np.unwrap(c[:,2]))
        out.append((k,round(a,2),round(b-a,1),round(float(np.hypot(*(pb-pa))),2),round(float(np.rad2deg(yb-ya)),1),tuple(np.round(pb,2)),round(float(np.rad2deg(yb)),1)))
    return out
for d in sys.argv[1:]:
    print('==',d)
    for r in segs(d): print('  step %2d start %.2f dur %5.1f s  dist %.2f m  dyaw %6.1f  end %s yaw %.1f'%r)
