import csv, statistics as st, math
A='/mnt/d/SLAM_bot/artifacts/'
c=list(csv.DictReader(open(A+'EKF3_M1_FOLLOWUP_20261013/RF_FULL/RF_COMPONENT_METRICS.csv')))
def g(ch,m): return {(x['case'],x['seed']):float(x['heading_rmse_deg']) for x in c if x['channel']==ch and x['range_model']=='B_OLD' and x['arm']=='C' and x['model']==m}
for ch in ('full','los'):
    a,b=g(ch,'M0'),g(ch,'RF_HUBER_ONLY'); print(ch,'huber better',sum(b[k]<a[k] for k in a),'worse',sum(b[k]>a[k] for k in a),'max |diff|',max(abs(a[k]-b[k]) for k in a))
D='/mnt/d/SLAM_bot/artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/research/awpl_station_sweep_eq5_20261209/data/'
p=list(csv.DictReader(open(D+'station_sweep_points.csv')))
print('sign(meas_A-meas_B)!=sign(s_meas):',sum(((float(r['meas_A_dbm'])-float(r['meas_B_dbm']))>0)!=(float(r['s_meas'])>0) for r in p),'of',len(p))
print('sign(meas_B-meas_A) tanh err max', max(abs(math.tanh((float(r['meas_B_dbm'])-float(r['meas_A_dbm']))*math.log(10)/20)-float(r['s_meas'])) for r in p))
