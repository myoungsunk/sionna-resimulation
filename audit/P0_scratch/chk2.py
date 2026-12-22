import csv, math, collections
R='/mnt/d/SLAM_bot/'
f=R+'meas_ffd_ekf_results/phase1_inputs/bc2/station_sweep/DATA_FUSION_20261206/rf_probes_r5.csv'
acc=collections.defaultdict(lambda: collections.defaultdict(lambda: {'A':[], 'B':[]}))
n=0
for r in csv.DictReader(open(f,encoding='utf-8-sig')):
    n+=1
    if r['probe']=='POLL' or r['route'] not in 'AB' or not r['fp_dbm']: continue
    acc[(r['new_name'],r['rf_dir'])][r['txn']][r['route']].append(10**(float(r['fp_dbm'])/10))
print('rows',n,'poses',len(acc))
D=R+'artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/research/awpl_station_sweep_eq5_20261209/data/'
pts={(r['station'],r['rf_dir']):float(r['s_meas']) for r in csv.DictReader(open(D+'station_sweep_points.csv'))}
errs=[];sgn=0
for k,v in pts.items():
    ss=[]
    for t,ab in acc[k].items():
        if ab['A'] and ab['B']:
            a=sum(ab['A'])/len(ab['A']); b=sum(ab['B'])/len(ab['B']); ss.append((a-b)/(a+b))
    if ss: errs.append(abs(sum(ss)/len(ss)-v))
errs.sort(); print('n',len(errs),'median err',errs[len(errs)//2],'p90',errs[int(.9*len(errs))],'max',errs[-1])
