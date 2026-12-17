"""CIR-v7/port timing. Read-only consistency check against successful recorded transactions."""
import sys,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'v7'))
from common7 import *
base=Path(__file__).resolve().parent
clock=csv(w.parent/'outputs/CIR_v7_analysis/clock_alignment.csv').set_index('run')
group=v.discover_r30_rfb5_pieces(zpath)
def audit(run,blobs):
 if run=='R5':
  with np.load(cir/'R5_sweep.npz',allow_pickle=False) as x,np.load(diag/'full/R5_sweep_diag.npz',allow_pickle=False) as d:
   assert np.array_equal(x['frame_id'],d['frame_id'])
   use=d['primary_used'].astype(bool)
   rx=x['rx_hw'][use].astype('int64');bab=x['repeat_port'][use]==1
   assert (rx==d['rx_hw'][use]).all()
   rx[bab]=rx[bab][:,[1,0,2]]
   wanted=set(map(tuple,rx))
 else:
  df=csv(a/f'{run}-ex-1'/f'rf_txn_{run}_v7.csv')
  wanted=set(map(tuple,df.loc[df.s_common_valid,['txn','begin_us']].to_numpy()))
 assert len(wanted)==clock.at[run,'n']
 rows={}
 for blob in blobs:
  for ev,_ in v._iter_rfb5_events_with_raw(blob):
   key=tuple(ev.get('aba_rx',[])) if run=='R5' else (ev['txn'],ev['begin_us'])
   if key not in wanted:continue
   assert ev['ok'] and ev['aba_valid'] and ev['probe_sequence'] in ('ABA','BAB')
   pr=[j for j in ev['rx'] if j['type'] in ('A1','B','A2','B1','A','B2')]
   assert len(pr)==3 and [j['rx_hw'] for j in pr]==ev['aba_rx'] and [j['tx_planned'] for j in pr]==ev['aba_tx']
   row=(*ev['aba_tx'],*ev['aba_rx'],int(ev['probe_sequence']=='BAB'),ev['delta_b_minus_a_m'],ev['aba_clock_ppm'],sum(not j['settled'] for j in pr),sum(not j['port_match'] for j in pr))
   if key in rows:assert rows[key]==row
   rows[key]=row
 print(run,len(rows),len(wanted),flush=True)
 assert rows.keys()==wanted
 m=np.array(list(rows.values()))
 tx=m[:,:3].astype('int64');rx=m[:,3:6].astype('int64');rep=m[:,6].astype(int)
 dt=lambda x:(x[:,1:]-x[:,0:1])%2**40
 bt,at=dt(tx).T;br,ar=dt(rx).T;k=ar/at
 fw=(1-2*rep)*(br-bt/at*ar)/k*1e12/63897600000.
 logged=m[:,7]*1e12/299702547.
 np.testing.assert_allclose(fw,logged,rtol=0,atol=0.0001)
 np.testing.assert_allclose((k-1)*1e6,m[:,8],rtol=0,atol=1e-6)
 rx[rep==1]=rx[rep==1][:,[1,0,2]]
 mid=v.compute_rx_hw_delta_BA_ns(rx,rep,np.ones(rx.shape,dtype=bool))*1000
 gap=abs(mid-logged)
 return dict(run=run,transactions=len(rows),non_32ms_planned_triplets=int(((bt!=2044723200)|(at-bt!=2044723200)).sum()),unsettled_probes=int(m[:,9].sum()),port_mismatch_probes=int(m[:,10].sum()),median_fw_vs_v7_abs_ps=np.median(gap),p95_fw_vs_v7_abs_ps=np.percentile(gap,95),max_fw_vs_v7_abs_ps=gap.max(),max_formula_vs_log_abs_ps=abs(fw-logged).max(),median_aba_clock_ppm=np.median(m[:,8]))
with zipfile.ZipFile(zpath) as z:
 out=[]
 for run in (['R5'] if sys.argv[1]=='r5' else routes):
  if run in ('B','C2'):
   blobs=(p.read_bytes() for p in sorted((root/'work/src/data/b_c2_r13_20261211'/run).rglob('tag_raw.rfb5')))
  else:
   names=group[run] if run!='R5' else [p for p in z.namelist() if p.startswith('R5_station_sweep/') and p.endswith('tag_raw.rfb5')]
   blobs=(z.read(p) for p in names)
  out.append(audit(run,blobs))
 df=pd.DataFrame(out)
 print(df.to_string(index=False))
 df.to_csv(base/f'{sys.argv[1]}.csv',index=False)

