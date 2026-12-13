# rf_txn_export.py (B/C2) generalised to the 2026-12-11 short-route runs. Same columns and s definition; x_m,y_m left blank.
import sys, csv, json, math, os, glob, re
from rfb5 import records
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE); S=sys.argv[1]
db = lambda mw: round(10*math.log10(sum(mw)/len(mw)), 3) if mw else ''
for name in sys.argv[2:]:
    rs=f'{ROOT}/{name}/collection/capture/rf_stream'
    session=int(re.search(r'route_(\d+)$',[d for d in glob.glob(rs+'/route_001/route_*') if os.path.isdir(d)][0]).group(1))
    tags=sorted(glob.glob(rs+'/**/tag_raw.rfb5',recursive=True)); binf=glob.glob(f'{S}/{name}/labpc/serial_*.bin')[0]
    tm={int(r['txn']): r for r in csv.DictReader(open(rs+'/route_001/uwb_times.csv'))}
    anc={o['txn']: o for o,_ in records(binf) if o.get('event')=='RESULT' and o.get('session')==session}
    tag={}
    for t in tags:
        for o,_ in records(t):
            if o.get('event')=='RESULT' and o.get('role')=='tag': tag[o['txn']]=o
    cols=('txn ok failure pair_leg probe_sequence begin_us t_begin_mono_ns t_begin_wall_ns n_A n_B fp_A_dbm fp_B_dbm fp_A_dbm_uncorrected fp_B_dbm_uncorrected rx_A_dbm rx_B_dbm '
          's D_db P_dbm poll_fp_dbm range_direct_m range_direct_ci3_m range_a_direct_m range_b_direct_m range_ci_inst_m range_ci3_m anchor_fp_dbm anchor_rx_dbm '
          'anchor_ok anchor_failure anchor_range_direct_m x_m y_m fit_gap_s').split()
    rows=[]
    for txn in sorted(set(tag)|set(anc)):
        o=tag.get(txn,{}); a=anc.get(txn,{}); t=tm.get(txn,{})
        P={k:{'A':[],'B':[]} for k in ('fp_dbm','fp_dbm_uncorrected','rx_dbm')}; poll=''
        for x in o.get('rx',[]):
            ty=x.get('type','')
            if ty=='POLL': poll=x.get('fp_dbm','')
            elif ty[:1] in 'AB' and x.get('received'):
                for k in P:
                    if x.get(k) is not None: P[k][ty[:1]].append(10**(x[k]/10))
        A,B=P['fp_dbm']['A'],P['fp_dbm']['B']; s=D=Pm=''
        if A and B:
            ma,mb=sum(A)/len(A),sum(B)/len(B); s=round((ma-mb)/(ma+mb),5); D=round(10*math.log10(ma/mb),3); Pm=round(10*math.log10((ma+mb)/2),3)
        g=lambda d,k: '' if d.get(k) is None else d.get(k)
        rows.append([txn,g(o,'ok'),g(o,'failure'),g(o,'pair_leg'),g(o,'probe_sequence'),g(o,'begin_us'),t.get('t_begin_mono_ns',''),t.get('t_begin_wall_ns',''),len(A),len(B),
                     db(A),db(B),db(P['fp_dbm_uncorrected']['A']),db(P['fp_dbm_uncorrected']['B']),db(P['rx_dbm']['A']),db(P['rx_dbm']['B']),s,D,Pm,poll,
                     g(o,'range_direct_m'),g(o,'range_direct_ci3_m'),g(o,'range_a_direct_m'),g(o,'range_b_direct_m'),g(o,'range_ci_inst_m'),g(o,'range_ci3_m'),g(o,'anchor_fp_dbm'),g(o,'anchor_rx_dbm'),
                     g(a,'ok'),g(a,'failure'),g(a,'range_direct_m'),'','',''])
    with open(HERE+'/rf_txn_%s.csv'%name,'w',newline='') as f: w=csv.writer(f); w.writerow(cols); w.writerows(rows)
    both=[r for r in rows if r[16]!='']; ss=sorted(r[16] for r in both); rg=[r[20] for r in rows if r[20]!='']; tt=[r for r in rows if r[6]!='']
    print(name,'session',session,'tag files',len(tags),'txn rows',len(rows),'tag',len(tag),'anchor',len(anc),'with time',len(tt),'both ports',len(both),
          's min/med/max',ss[0],ss[len(ss)//2],ss[-1],'range n',len(rg),'min/max',round(min(rg),2),round(max(rg),2))
