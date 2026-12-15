from common6 import *
import cir_purification_v6 as v, pickle
out,log=launchmeta()
part=sys.argv[1]
diag=root/'work/diag'
cir=root/'work/gemini_full'
binput=root/'outputs/cir_v4_B/inputs'
if part=='cal':
 m=read(a/'manifest.json')
 ck(v5/'manifest.json',m['prior_stage']);ck(old/'lock.json',m['prior_lock'])
 for k,h in read(v5/'manifest.json')['inputs'].items():ck(root/k,h)
 for k,h in lock['inputs'].items():
  if k.startswith('r30/'):ck(raw/k[4:],h)
  if k==zpath.name:ck(zpath,h)
 for r in routes[2:]:ck(old/(nick[r]+'_map.csv'),lock['runs'][r]['ref_sha256'])
 x=v.load_pair(cir/'absorber_03.npz')
 d=v.align_diag_by_frame_id(x,v.load_diag('absorber_03',len(x['frame_id']),[diag]))
 tpl=v.build_continuous_absorber_templates(x,d)
 knots=tpl['rx_centers'];assert np.all(np.diff(knots)>0)
 np.testing.assert_allclose(v.interp_continuous_G_pb(knots,tpl),tpl['G_bins_pb'],atol=1e-12,rtol=0)
 e=np.zeros((4,64),complex);e[:,17]=1
 tm=dict(tpl,tpl_bins=e,G_bins_pb=np.fft.fftshift(np.fft.fft(e,axis=1),axes=1)[:,tpl['pb_idx']])
 for ad in [True,False]:
  u,b,di=v.batched_joint_mp_v6(2j*e,knots,np.array([10,50,500,1000]),tm,np.ones(4,bool),adaptive_wiener=ad)
  np.testing.assert_allclose([u,b],4.,atol=1e-10,rtol=0)
  assert di['in_los_window_pct']==100 and di['fallback_exception']==0
  log['single_path_'+str(ad)]=di
 d0=np.full((3,992),2.,complex);d0[:,601:604]=20
 _,sn=v.extract_aligned_64_and_snr_batch(d0,np.ones(3)*600,np.array([True,True,False]))
 assert np.allclose(sn[:2],100.) and np.isnan(sn[2])
 os.environ['CAL_ONLY']='1'
 sys.argv=['cir_purification_v6.py','--cir-dir',str(cir),'--diag-dir',str(diag),'--stage',str(stage),'--eq5-archive',str(stage/'eq5/eq5_code.zip'),'--skip-ekf','--out-dir',str(out)]
 log.update(launch=sys.argv,checked_inputs=True);save(out/'receipt.json',log)
 v.main()
else:
 assert part in routes
 cal=a/sys.argv[2]
 for n,h in read(cal/'receipt.json')['sha256'].items():ck(cal/n,h)
 with (cal/'frozen.pkl').open('rb') as fh: tpl,sc,params,frozen=pickle.load(fh)
 assert frozen==1.008314
 if part in mapping:
  pieces=v.discover_r30_rfb5_pieces(zpath)[part]
  blobs=v._read_rfb5_bytes(zpath,pieces)
  x,d=v.load_drive_from_rfb5(part,blobs,params)
  base=Path(mapping[part]['base_csv'])
 else:
  x=v.load_pair(v.find_file(part+'.npz',[cir,binput,diag]))
  d=v.align_diag_by_frame_id(x,v.load_diag(part,len(x['frame_id']),[diag,binput,cir]))
  base=v.find_base_txn_csv(part,part,stage,None,None)
 assert base.is_file()
 rep=v.export_drive_v6_csv(part,x,d,tpl,sc,params,frozen,base,out)
 save(out/'report.json',rep)
 t=csv(Path(rep['out_csv']));o=csv(oldtx(part))
 for c in ['txn','begin_us','t_begin_mono_ns','s_common_valid','s_PRIMARY']:
  np.testing.assert_array_equal(t[c].to_numpy(),o[c].to_numpy())
 log['old_ContTpl_max_diff']=float(np.nanmax(abs(t.s_V5_ContTpl_MP-o.s_V5_ContTpl_MP_selfcal)))
 log['old']=sha(oldtx(part));log['frozen']=sha(cal/'frozen.pkl')
 print(log['old_ContTpl_max_diff'])
end(out,log)
