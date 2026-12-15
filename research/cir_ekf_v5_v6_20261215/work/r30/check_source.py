from ekf import *
import zlib
sys.path.insert(0,str(root/'work/recal'))
import drive_recal as old
sys.path.insert(0,str(a.parent/'v5'))
import cir_purification_v5 as v5
oldm=json.loads((a.parent/'v5/manifest.json').read_bytes())
ck(Path(v5.__file__),oldm['executed'])
x=e.load_pair(root/'work/gemini_full/absorber_03.npz')
d=e.align_diag_by_frame_id(x,e.load_diag('absorber_03',len(x['frame_id']),[root/'work/diag']))
ref=json.loads((a/'frozen/01_v5_bench_r5_ekf_report.json').read_bytes())
new=e.build_frozen_absorber_templates(x,d,ref)
prev=v5.build_continuous_absorber_templates(x,d)
print('v5 keys',list(prev))
for k in ['tpl_bins','edges','rx_centers','pb_idx','G_bins_pb']:
 np.testing.assert_array_equal(prev[k],new[k])
audit=dict(template_exact=True,complex_template_sha256=hashlib.sha256(new['tpl_bins'].tobytes()).hexdigest(),passband_points=len(new['pb_idx']),raw_checks={},check_code=sha(Path(__file__)))
for r in e.DEFAULT_R30_RUNS:
 i=lock['runs'][r]
 records={}; frames=0; all_crc=0; valid_crc=0; no_rx=0; pos_rx_fallback=0
 for n,b in e._read_rfb5_bytes(zpath,i['rfb5']):
  assert hashlib.sha256(b).hexdigest()==lock['inputs'][n]
  for ev,rawdata in e._iter_rfb5_events_with_raw(b):
   frames+=1
   for rx in ev.get('rx',[]):
    if rx.get('received') and rx['type'][0] in 'AB':
     j=rx['cir_slot']*3968
     assert 0<=j<=len(rawdata)-3968
     assert zlib.crc32(rawdata[j:j+3968])==int(rx['cir_crc'])&0xffffffff
     all_crc+=1
     if rx.get('rx_dbm_uncorrected') is None:
      no_rx+=1
      pos_rx_fallback+=int((rx.get('cir_pwr') or 0)>0)
   records[ev['txn']]=ev
 csv=pd.read_csv(extraction(r)/('rf_txn_'+r+'_v5.csv'))
 base=pd.read_csv(raw/'ekf_export'/('rf_txn_'+i['stage_run']+'.csv'))
 pd.testing.assert_frame_equal(csv.iloc[:,:34],base,rtol=1e-12,atol=1e-12)
 assert len(records)==len(csv.dropna(subset=['begin_us']))
 current=[];prim=[];count=0;missing=0
 for row in csv.itertuples(index=False):
  if pd.isna(row.begin_us):
   assert row.txn not in records and not row.s_common_valid
   continue
  ev=records[row.txn]
  assert ev['begin_us']==row.begin_us and ev.get('ok')==row.ok
  ports=old.probe_ports(ev)
  if ports and np.isfinite(row.s):current.append(abs(row.s-old.mw_s(ports,'CURRENT')))
  valid=bool(row.ok and ports and all(rx.get('rx_dbm_uncorrected') is not None for g in ports.values() for rx in g))
  assert valid==row.s_common_valid
  if not valid:
   if row.ok:missing+=1
   continue
  count+=1
  valid_crc+=sum(len(g) for g in ports.values())
  prim.append(abs(row.s_PRIMARY-old.mw_s(ports,'PRIMARY')))
 assert max(current)<1e-6 and max(prim)<1e-6 and count+missing==i['ok']
 assert i['outside']==0 and valid_crc==3*count
 info=dict(tag_results_all_pieces=frames,tag_distinct_txns=len(records),received_ab_crc32_checked=all_crc,ab_crc32_mismatch=0,probes_missing_rx_uncorrected=no_rx,positive_pwr_fallbacks=pos_rx_fallback,common_valid_probes=valid_crc,tag_ok_excluded_s=missing,paired_s=count,primary_vs_upstream_max_abs=max(prim),current_vs_export_max_abs=max(current),timing_key_mismatch=0)
 audit['raw_checks'][r]=info
 print(r,info,flush=True)
(a/'raw_checks.json').write_text(json.dumps(audit,indent=2))
