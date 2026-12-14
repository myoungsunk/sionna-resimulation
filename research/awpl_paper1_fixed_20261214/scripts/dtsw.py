import sys,json,glob,numpy as np,pandas as pd
sys.path.insert(0,'/home/user/work/stage/inputs/ekf_export'); import rfb5
TICK=1/(499.2e6*128); WRAP=2**40
runs={'B':'/home/user/work/stage/inputs/B','C2':'/home/user/work/stage/inputs/C2'}
for r in ['b_loop3','b_seam055','c2a','c2s','c2t','c2orig']: runs[r]=f'/home/user/work/r30/{r}_rf'
rows=[]
for run,root in runs.items():
    for p in sorted(glob.glob(root+'/**/tag_raw.rfb5',recursive=True)):
        for o,_ in rfb5.records(p):
            if o.get('event')!='RESULT' or not o.get('ok'): continue
            rx=o.get('rx',[])
            if len(rx)!=4 or not all(x.get('received') for x in rx): continue
            hw=[x['rx_hw'] for x in rx]; es=[x['esp_us'] for x in rx]; sw=[x.get('switch_us') for x in rx]
            d=lambda a,b:((hw[b]-hw[a])%WRAP)*TICK*1e3
            rows.append(dict(run=run,txn=o['txn'],seq=o['probe_sequence'],begin_us=o['begin_us'],
              poll_p1_ms=d(0,1),p1_p2_ms=d(1,2),p2_p3_ms=d(2,3),p1_p3_ms=d(1,3),
              esp_p1_p2_ms=(es[2]-es[1])/1e3,esp_p2_p3_ms=(es[3]-es[2])/1e3,
              sw2_before_rx2_ms=(es[2]-sw[2])/1e3 if sw[2] else np.nan,
              sw3_before_rx3_ms=(es[3]-sw[3])/1e3 if sw[3] else np.nan,
              rf_work_ms=o['rf_work_us']/1e3,gap_cfg=o['config']['probe_gap_us'],sw_cfg=o['config']['switch_us'],
              types='/'.join(x['type'] for x in rx)))
D=pd.DataFrame(rows).sort_values(['run','begin_us'])
D['period_ms']=D.groupby('run').begin_us.diff()/1e3
D.to_csv('/home/user/work/r30w/dtsw_txn.csv',index=False)
print(D.types.value_counts().head(), D.gap_cfg.unique(), D.sw_cfg.unique())
q=lambda s:f"{s.median():.3f} [{s.quantile(.01):.3f}, {s.quantile(.99):.3f}] min {s.min():.3f} max {s.max():.3f}"
for c in ['poll_p1_ms','p1_p2_ms','p2_p3_ms','p1_p3_ms','esp_p1_p2_ms','sw2_before_rx2_ms','rf_work_ms']:
    print(c, q(D[c]))
P=D.period_ms[(D.period_ms>0)&(D.period_ms<1000)]; print('period',q(P), 'frac 300±5', ((P-300).abs()<5).mean())
S=D.groupby('run').agg(n=('txn','size'),p1p2=('p1_p2_ms','median'),p2p3=('p2_p3_ms','median'),period=('period_ms','median'))
print(S.round(3)); S.to_csv('/home/user/work/r30w/dtsw_runs.csv')
