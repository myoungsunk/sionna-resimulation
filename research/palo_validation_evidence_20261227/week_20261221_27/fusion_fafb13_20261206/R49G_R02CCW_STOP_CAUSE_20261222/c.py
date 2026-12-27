import json,glob,bisect,math
def P(tag,name): return glob.glob(tag+'/*/F6_execute_E1/collection/capture/'+name)[0]
import sys
for tag in sys.argv[1:]:
    pr=[json.loads(l) for l in open(P(tag,'route_progress.jsonl'))]
    o=[json.loads(l) for l in open(P(tag,'rf_odom.jsonl'))]
    ts=[x['source_mono'] for x in o]
    def at(t):
        i=min(bisect.bisect_left(ts,t),len(o)-1); return o[i]
    print('==',tag)
    for a,b in zip(pr,pr[1:]+[{'phase_started_mono':ts[-1],'phase':'END','station_index':-1}]):
        if a['phase']!='MOTION': continue
        s,e=at(a['phase_started_mono']),at(b['phase_started_mono'])
        f=lambda v:'[%+.3f %+.3f %+6.1f]'%(v[0],v[1],math.degrees(v[2]))
        cs=s['correction']; ce=e['correction']
        print('st%2d %5.1fs corr %s -> %s | raw %s -> %s'%(a['station_index'],b['phase_started_mono']-a['phase_started_mono'],f(s['corrected_odom']),f(e['corrected_odom']),f(s['raw_odom']),f(e['raw_odom'])))
