import os,sys,json,hashlib,time,runpy
from pathlib import Path
a=Path(__file__).resolve().parent
root=a.parent/'publish/research/cir_ekf_b_c2_20261215'
repo=a.parents[1]
f6=Path(os.environ["CIR_CAMPAIGN_ROOT"])
fus=f6/'fusion_fafb13_20261206'
raw=fus/'R30_RAW_UPLOAD_20261214/stage'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads((a/'manifest.json').read_bytes())
assert m['thread']==os.environ['MANAGED_PROCESS_THREAD_ID'] and m['run']==os.environ['MANAGED_PROCESS_RUN_ID']
assert os.environ['OPENBLAS_NUM_THREADS']=='1'
part,job=sys.argv[1:]
out=a/job
out.mkdir()
log=dict(resource=os.environ["MANAGED_PROCESS_ID"],run=m['run'],started=time.time(),manifest=sha(a/'manifest.json'),part=part,launcher=sha(Path(__file__)),threads=1)
def emit():
 (out/'receipt.json').write_text(json.dumps(log,indent=2))
emit()
if part=='map':
 col=raw/'b_seam055_rf/collection'
 code=fus/'MAP_REFERENCE_R30_20261214/mapref.py'
 checks={code:'8221bf57d1fedacfbf59a8642d61a9f3dd7a43a97da2868460d8e15375f2f907',f6.parent/'REFERENCE_MAP_STATIC_20261203/reference_map_points.npz':'2a741c871d5ceb388857a286ad658943483bd7394fc933bc1f9e9a9b5d704215',col/'rosbag/rosbag_0.db3':'baf33980a813dbd6052a760674447adda2c5627eada7dd509019a25b560df425',col/'capture/scans/P001_lidar_ref.npz':'5dddff2ba20a2002e8928f784dae2867c4996809af9b5fb8029916663c6aa51b',col/'capture/lidar_estimate.jsonl':'f1a5b735f0c8853f22ab89279c5d56dabb1763306a7e0886c3ebe3cec47da40e'}
 for p,h in checks.items():assert sha(p)==h,p
 sys.argv=[str(code),str(col),str(out/'seam.json'),'11.5']
 log.update(argv=sys.argv,inputs={str(p):h for p,h in checks.items()});emit()
 runpy.run_path(str(code),run_name='__main__')
else:
 import replay
 replay.run(part,out,log,emit)
log.update(completed=time.time(),sha256={p.name:sha(p) for p in out.iterdir() if p.is_file() and p.name!='receipt.json'})
emit()
print('Finished',part,flush=True)
