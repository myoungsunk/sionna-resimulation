import csv, collections, statistics as st, json, glob
A='/mnt/d/SLAM_bot/artifacts/'
r=list(csv.DictReader(open(A+'EKF3_H3_OFFLINE_20261014_01a1380d/STAGE2_01/REVIEW_02/CASE_SEED_METRICS.csv')))
print('H3 rows',len(r),collections.Counter((x['condition'],x['level']) for x in r), set(x['subset'] for x in r), set(x['method'] for x in r))
for ch in ('los','full'):
    for m in sorted(set(x['method'] for x in r)):
        v=[(x['case'],x['seed'],float(x['heading_RMSE_deg'])) for x in r if x['condition']=='noise_pair' and x['level']=='1' and x['channel']==ch and x['subset']=='ALL_FRAMES' and x['method']==m]
        if v: print(' ',ch,m,len(v),len({a for a,_,_ in v}),'mean RMSE',st.mean(c for _,_,c in v))
def cells(ch,m): return {(x['case'],x['seed']):float(x['heading_RMSE_deg']) for x in r if x['condition']=='noise_pair' and x['level']=='1' and x['channel']==ch and x['subset']=='ALL_FRAMES' and x['method']==m}
for ch in ('los','full'):
    d=cells(ch,'DR_PRIOR')
    for m in set(x['method'] for x in r):
        if 'MAP' in m:
            mm=cells(ch,m); print(' ',ch,m,'improved',sum(mm[k]<d[k] for k in mm),'worse',sum(mm[k]>d[k] for k in mm))
d=list(csv.DictReader(open(A+'EKF3_D6_D9_PARITY_FIX/D9_7CASE/D9_RECURSIVE_FUSION_METRICS.csv')))
print('D9 rows',len(d),collections.Counter(x['method'] for x in d),collections.Counter(x['arm'] for x in d),set((x['condition'],x['level'],x['seed'],x['range_model']) for x in d))
for x in d:
    if x['case']=='R2_aA_m0' and x['channel']=='full': print('  ',x['method'],x['arm'],x['range_model'],x['heading_rmse_deg'])
for meth in ('F0_ORIGINAL','F2_BIAS4'):
    for arm in sorted(set(x['arm'] for x in d)):
        v=sorted((float(x['heading_rmse_deg']),x['case'],x['range_model']) for x in d if x['method']==meth and x['channel']=='full' and x['arm']==arm)
        print(' max full',meth,arm,v[-1], 'n',len(v))
p=list(csv.DictReader(open(A+'EKF3_M1_FOLLOWUP_20261013/RF_FULL/POOLED_METRICS.csv')))
print('Huber pooled rows',len(p),set(x['model'] for x in p),set(x['arm'] for x in p),set(x['range_model'] for x in p))
c=list(csv.DictReader(open(A+'EKF3_M1_FOLLOWUP_20261013/RF_FULL/RF_COMPONENT_METRICS.csv')))
print('component rows',len(c))
for ch in ('los','full'):
  for rm in sorted(set(x['range_model'] for x in c)):
    for arm in sorted(set(x['arm'] for x in c)):
      out=[]
      for m in sorted(set(x['model'] for x in c)):
        v={(x['case'],x['seed']):float(x['heading_rmse_deg']) for x in c if x['channel']==ch and x['range_model']==rm and x['arm']==arm and x['model']==m}
        if v: out.append((m,len(v),round(st.mean(v.values()),4)))
      if out: print(' ',ch,rm,arm,out)
for x in p:
    if x['model'] in ('M0','RF_HUBER_ONLY','HUBER_ONLY') or 'HUBER' in x['model'].upper(): pass
print([ (x['model'],x['channel'],x['range_model'],x['arm'],x['heading_rmse_deg']) for x in p if x['arm']=='C' or 'C' in x['arm']][:40])
