import json,sys,time
from pathlib import Path
import numpy as np
from run_f6_rt import load_runtime,capture_trace,load_scene
root=Path('/work')
core,_,versions=load_runtime(Path('/ref'))
from qclean_uwb.drivesim.rf_store import load_banks
from qclean_uwb.scenarios.corridor import ANCHOR_ROTATION,rot_z
P=core.P
sp=json.loads((root/'scene_f6/SCENE.json').read_text())
cfg=json.loads((root/'M7_RT_CONFIG.json').read_text())['solver']
ax,ay,az=[sp["anchor"][k+"_m"] for k in "xyz"]
length,width=sp["map"]["approximate_plan_dimensions_m"]
height=sp["map"]["ceiling_height_m"]
setup=core.CorridorSetup(length_m=length,width_m=width,height_m=height,anchor_x_m=ax,anchor_y_m=ay,anchor_standoff_m=height-az,robot_antenna_z_m=sp["tag"]["z_m"])
scene=load_scene(core,root/'scene_f6',sp,setup)
solver=core.rt.PathSolver()
banks=load_banks(Path('/ref'))
f=banks[0].freqs_hz
bins=core.node_bins(len(f),"17")
objects={int(o.object_id):n for n,o in scene.objects.items()}
print(versions,objects, f[[0,128,-1]],setup.anchor_position,flush=True)
import csv
rows=list(csv.DictReader(open("reference_poses.csv")))
locations=list(dict.fromkeys((float(r["x_m"]),float(r["y_m"])) for r in rows))
assert len(locations)==25 and len(rows)==864
for i in map(int,sys.argv[1:]):
    x,y=locations[i]
    t=time.time()
    tag='A_%03d'%i
    raw,nodes=capture_trace(core,scene,solver,cfg,f,bins,dict(tag=tag,x=x,y=y),setup)
    np.savez_compressed(root/(tag+'.npz'),**raw,nodes=nodes,x=x,y=y)
    print(i,x,y,len(raw['tau']),len(nodes),time.time()-t,flush=True)
