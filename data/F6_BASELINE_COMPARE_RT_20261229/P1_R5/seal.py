"""Record the hashes of the aligned package and solver inputs."""
import hashlib,json,sys
from pathlib import Path
from datetime import datetime,timezone
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))
old=read('../run_info.json')
info=read('r5_gate.json')
for k in ['solver','runtime','reference_inputs','pattern_sha256','runtime_modules_sha256','scene_sha256','materials','frequency_hz']:
    info[k]=old[k]
for k,v in info['scene_sha256'].items():
    assert sha(Path('..')/k)==v
for k in ['fig.csv','reference_poses.csv','project.py']:
    assert sha(Path('..')/k)==sha(Path(k)),k
info['geometry']=dict(anchor_m=old['geometry']['anchor_m'],tag_z_m=old['geometry']['tag_z_m'],tx=old['geometry']['tx'],pose_source='reference_poses.csv',center='measured x_m, y_m',psi_deg='actual heading per pose',nominal_dx_origin_m=5.3586, A=old['geometry']['rx'])
info['sampling']=dict(labels=21,locations=25,poses_per_config=864,frequency_count=257,adaptive_positions=18,exact_positions=7)
info['gate_result']='PASS'
info['Fig3']=dict(max_abs_per_curve=[1.2212453270876722e-15,1.1102230246251565e-15,1.1102230246251565e-15],mean_fp_los=0.01323852164445,mean_total_los=0.09610597982375,fp_closer=21,reference='fig.csv',gate_log='gate_A.log')
info['frozen_settings']='../M7_RT_CONFIG.json'
info['utc_packaged']=datetime.now(timezone.utc).isoformat()
info['completed']=['A']
info['checks']=['archive rays array equality','TX0 comparison with original R5','Fig.3 replay','verify.py A']
if 'BC' in sys.argv:
    info['completed']+=['B','C','B_co']
    info['pattern_sha256'].update(old['unsimulated_candidate_sha256'])
    info['geometry'].update(dict(B='LP_plus45 at body yaw',C='RHCP at body yaw',B_co='LP_plus45 at body yaw minus 90 deg (auxiliary)',separation_m=0.0231,front_and_rear_along_body_x_m=[.01155,-.01155],coupling=False))
    info['sampling']['independent_element_traces']=1728
    info['sampling']['exact_elements']=len(read('direct_elements.json'))
    info['sampling']['adaptive_elements']=1728-info['sampling']['exact_elements']
    info['checks']+=['reference synthesis on every element and bin','verify.py B C B_co','B replay via alternate contraction']
    assert all(Path(c+'_P1.npz').is_file() for c in ['B','C','B_co'])
files=sorted(p for p in Path('.').iterdir() if p.is_file() and p.name not in ['run_info.json','SHA256SUMS'])
assert max(p.stat().st_size for p in files)<100000000
info['sha256']={p.name:sha(p) for p in files}
Path('run_info.json').write_bytes((json.dumps(info,indent=2,ensure_ascii=False)+'\n').encode())
Path('SHA256SUMS').write_bytes(''.join(sha(p)+'  '+p.name+'\n' for p in sorted(files+[Path('run_info.json')])).encode())
print(info['completed'],len(files),'files hashed')
