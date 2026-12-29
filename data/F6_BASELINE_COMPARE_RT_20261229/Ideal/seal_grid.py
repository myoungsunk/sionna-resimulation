from pathlib import Path
import json, csv, hashlib, shutil, subprocess, sys
import numpy as np
from datetime import datetime,timezone
root=Path(__file__).resolve().parent
source=root.parent
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
ref=load(source/'P1_R5/run_info.json')
original=load(source/'run_info.json')
def save(p,info):
    p.write_bytes((json.dumps(info,indent=2,ensure_ascii=False)+'\n').encode('utf-8'))
def include_a():
    d=root/'P1'
    d.mkdir(exist_ok=True)
    for filename in ['A_P1.npz','A_P1_paths.npz']:
        p=source/filename
        assert original['sha256'][filename]==digest(p)
        shutil.copyfile(p,d/filename)
    with np.load(d/'A_P1.npz',allow_pickle=False) as z:
        assert len(z['psi_deg'])==756
        rows=[(i,'P1_%03d'%(i//36),float(x)+5.3564,0.,int(psi),float(x)) for i,(x,psi) in enumerate(zip(z['dx_m'],z['psi_deg']))]
    with (source/'A.csv').open() as source_csv,(d/'A.csv').open('w',newline='') as file:
        rd=csv.reader(source_csv)
        wr=csv.writer(file)
        wr.writerow(next(rd)+['pose_id','attempt','element_x_m','element_y_m'])
        for i,line in enumerate(rd):
            wr.writerow(line+list(rows[i//2][:4]))
    with np.load(d/'A_P1.npz') as z:
        out=dict(z)
    out.update(pose_id=np.arange(756),nominal_dx_m=np.round(out['dx_m'],3),element_x_m=np.repeat((out['dx_m']+5.3564)[:,None],2,axis=1),element_y_m=np.zeros((756,2)))
    np.savez_compressed(d/'A_P1.npz',**out)
    with np.load(source/'A_P1.npz') as orig, np.load(d/'A_P1.npz') as test:
        for k in orig.files:np.testing.assert_array_equal(orig[k],test[k])
    with np.load(d/'A_P1_paths.npz') as z:
        tab=dict(z)
    tab['pose_index']=tab['pose_id']
    np.savez_compressed(d/'A_P1_paths.npz',**tab)
    with (d/'poses.csv').open('w',newline='') as out:
        w=csv.writer(out)
        w.writerow(['pose_id','attempt','x_m','y_m','psi_deg','dx'])
        w.writerows(rows)
def seal(name,arms):
    d=root/name
    n={'P1':756,'P2a':1116,'P2b':1116,'P3':1512,'Office':756,'P1_1GHz':756}[name]
    desc={k:ref[k] for k in ['solver','spec','contract','role','runtime','runtime_modules_sha256','pattern_sha256','scene_sha256']}
    desc.update(dict(question='F6_BASELINE_COMPARE_RT_20261229_IDEAL',set_name=name,base_commit=load(root/'context.json')['base_commit'],source_R5_parent=ref['base'].split()[-1],created_utc=datetime.now(timezone.utc).isoformat(),scope=arms,poses_per_config=n,heading_deg=list(range(0,360,10)),tag_z_m=.232,anchor_xyz_m=[5,2.2,1.8] if name=='Office' else [5.3564,0.,1.8],source_of_geometry='ideal anchor-relative grid',separation_m=.0231,coupling=False,solver_nodes=33 if name=='P1_1GHz' else 17))
    desc['inputs']={f:ref['geometry'][f] for f in ['tx','A','B','C','B_co'] if f in ref['geometry']}
    desc['materials']='office_source/scene_f6/SCENE.json#material_bindings' if name=='Office' else '../../scene_f6/SCENE.json#material_bindings'
    if name=='Office':
        desc['scene_sha256']={str(p.relative_to(root)).replace('\\','/'):digest(p) for p in sorted((root/'office_source/scene_f6').glob('*')) if p.is_file()}
        desc['office_provenance']=load(root/'office_source/office_provenance.json')
    elif name=='P1_1GHz':
        desc['pattern_sha256']=load(root/'wide_source/BANK_MANIFEST.json')['npz_sha256']
        assert len(desc['pattern_sha256'])==3
        desc['banks_manifest']='../wide_source/BANK_MANIFEST.json'
    if name=='P1':
        desc['existing_A']='Reused ideal A (all original arrays identical, explicit pose and element metadata added) from ../../A_P1.npz and associated CSV/paths. No R5 measured poses.'
        desc['gate_note']='Original uniform-grid Fig3 mismatch retained. User authorized the ideal comparison after R5 replication. See ../../grid_replay.csv.'
    files=[d/'poses.csv']
    for c in arms:
        files += [d/(c+'.csv'),d/(c+'_'+name+'.npz'),d/(c+'_'+name+'_paths.npz')]
    with np.load(d/(arms[0]+'_'+name+'.npz')) as archive:
        f=archive['frequencies_hz']
        desc['frequency_hz']=[float(f[0]),float(f[-1]),float(f[1]-f[0])]
        desc['bins']=len(f)
    files.extend(p for p in sorted(d.glob('*.json')) if p.name!='run_info.json')
    assert all(0<p.stat().st_size<100000000 for p in files)
    desc['sha256']={p.name:digest(p) for p in files}
    folders=[root,root/'p1_source']
    desc['materials']='office_source/scene_f6/SCENE.json#material_bindings' if name=='Office' else '../../scene_f6/SCENE.json#material_bindings'
    if name=='Office':folders.append(root/'office_source')
    if name=='P1_1GHz':folders.append(root/'wide_source')
    desc['source_sha256']={p.relative_to(root).as_posix():digest(p) for folder in folders for p in sorted(folder.glob('*')) if p.suffix in {'.py','.sh','.json'}}
    save(d/'run_info.json',desc)
    (d/'SHA256SUMS').write_bytes(''.join(digest(p)+'  '+p.name+'\n' for p in sorted(files+[d/'run_info.json'])).encode())
if __name__=='__main__':
    if sys.argv[1]=='copy':include_a()
    else:seal(sys.argv[1],sys.argv[2:])


