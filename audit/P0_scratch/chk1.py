import csv, math, collections, itertools, statistics as st
R='/mnt/d/SLAM_bot/'
D=R+'artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/research/awpl_station_sweep_eq5_20261209/data/'
pts=list(csv.DictReader(open(D+'station_sweep_points.csv')))
print('points',len(pts),'sweeps',len({r['station'] for r in pts}))
print('yaw_source',collections.Counter(r['yaw_source'] for r in pts))
print('max|dx-(x-5.3586)|',max(abs(float(r['dx_m'])-(float(r['x_m'])-5.3586)) for r in pts))
print('dx range',min(float(r['dx_m']) for r in pts),max(float(r['dx_m']) for r in pts))
z=[r['station'] for r in pts if abs(float(r['dx_m']))<1e-9]; print('dx==0 stations',set(z))
print('y range',min(float(r['y_m']) for r in pts),max(float(r['y_m']) for r in pts),'x',min(float(r['x_m']) for r in pts),max(float(r['x_m']) for r in pts))
# s formula check
e=0
for r in pts:
    a,b=float(r['meas_A_dbm']),float(r['meas_B_dbm']); Dd=a-b
    e=max(e,abs(math.tanh(Dd*math.log(10)/20)-float(r['s_meas'])))
print('max |tanh(D ln10/20)-s_meas| using pose-mean dBm:',e)
fits=list(csv.DictReader(open(D+'station_fits.csv')))
print('fits',len(fits),collections.Counter(r['source'] for r in fits))
for r in fits:
    if r['rho_at_bound'] not in ('False','0','','false'): print(' bound',r['station'],r['source'],r['rho_at_bound'],r['rho_plus'],r['rho_minus'])
print('rho>=0.999 by value:',[(r['station'],r['source']) for r in fits if max(float(r['rho_plus']),float(r['rho_minus']))>=0.999-1e-9])
Z=R+'deliverables/AWPL_3ZONE_GITHUB_20261210/payload/'
for f in ('forward_replay_inputs/poses.csv','results/predictions.csv'):
    p=list(csv.DictReader(open(Z+f)))
    print(f,len(p),collections.Counter(r['split'] for r in p))
    sw=collections.defaultdict(set)
    for r in p: sw[r['split']].add(r['station'])
    print({k:len(v) for k,v in sw.items()})
    bl=collections.defaultdict(set); bs=collections.defaultdict(set)
    for r in p: bl[r['physical_block']].add(r['split']); bs[r['physical_block']].add(r['station'])
    print('blocks',len(bl),'cross-split blocks',[k for k,v in bl.items() if len(v)>1], 'blocks per split',collections.Counter(next(iter(v)) for v in bl.values()))
    print('multi-sweep blocks',{k:(sorted(v),bl[k]) for k,v in bs.items() if len(v)>1})
print('train',sorted(sw['train'])); print('val',sorted(sw['val']))
# station centroid distances
c={}
for s in {r['station'] for r in p}:
    xs=[(float(r['x_m']),float(r['y_m'])) for r in p if r['station']==s]; c[s]=(st.mean(a for a,_ in xs),st.mean(b for _,b in xs), max(a for a,_ in xs)-min(a for a,_ in xs))
sp={r['station']:r['split'] for r in p}
prs=sorted((math.hypot(c[a][0]-c[b][0],c[a][1]-c[b][1]),a,b) for a,b in itertools.combinations(c,2))
print('closest pairs:'); [print('  %.4f %s(%s) %s(%s)'%(d,a,sp[a],b,sp[b])) for d,a,b in prs[:8]]
print('closest cross-split:',[('%.3f'%d,a,b) for d,a,b in prs if sp[a]!=sp[b]][:3])
print('max within-station x spread',max(v[2] for v in c.values()))
# q vs s_sim / pose merge
pm={(r['station'],r['rf_dir']):r for r in p}
print('merge ok',all((r['station'],r['rf_dir']) in pm for r in pts), 'epoch_n median',st.median(int(float(r['epoch_n'])) for r in p), min(int(float(r['epoch_n'])) for r in p), max(int(float(r['epoch_n'])) for r in p),'epoch_sd median',st.median(float(r['epoch_sd']) for r in p))
def rms(a,b): return math.sqrt(sum((x-y)**2 for x,y in zip(a,b))/len(a))
q=[float(pm[(r['station'],r['rf_dir'])]['q']) for r in pts]; ss=[float(r['s_sim']) for r in pts]; sm=[float(r['s_meas']) for r in pts]
print('RMS L4-L5',rms(q,ss),'L5-L6',rms(ss,sm),'L4-L6',rms(q,sm))
