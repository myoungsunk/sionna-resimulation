import csv, json, hashlib, os
from pathlib import Path
from office import OfficeSetup
from ply import write_ply
d=Path('scene_f6')
setup=OfficeSetup(anchor_standoff_m=2.7-1.8,robot_antenna_z_m=.232)
entries=[]
for obj in setup.objects():
    path=d/(obj['name']+'.ply')
    write_ply(path,obj['quads'])
    entries.append(dict(object=obj['name'],group=obj['group'],itu_type=obj['material'],thickness_m=obj['thickness_m'],ply=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
sp=dict(map=dict(approximate_plan_dimensions_m=[10.,12.],ceiling_height_m=2.7),anchor=dict(x_m=5.,y_m=2.2,z_m=1.8),tag=dict(z_m=.232),material_bindings=entries,original='OFFICE_RT_360_20261118_100030/source',setup=setup.snapshot())
(d/'SCENE.json').write_text(json.dumps(sp,indent=2)+'\n')
with open('reference_poses.csv','w',newline='') as out:
    w=csv.writer(out)
    w.writerow(['pose_id','attempt','x_m','y_m','psi_deg','dx'])
    for i in range(21):
        x=round(2.+.3*i,3)
        assert setup.position_allowed(x,2.2) and setup.los_status(x,2.2)['clear']
        for j in range(36):
            w.writerow([i*36+j,'Office_%02d'%i,x,2.2,j*10,round(x-5.,3)])
print(len(entries),'meshes',setup.anchor_position,'allowed')
