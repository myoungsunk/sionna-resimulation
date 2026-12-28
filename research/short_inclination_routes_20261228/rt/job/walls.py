import json,mitsuba as mi,numpy as np; mi.set_variant('llvm_ad_mono_polarized')
from pathlib import Path
S=Path('/home/user/w/rt/ev/research/palo_validation_evidence_20261227/PALO_validation/ffd2/run8_scene/cache/scene_f6')
for f in sorted(S.glob('*.ply')):
    b=mi.load_dict(dict(type='ply',filename=str(f))).bbox(); print(f.name,np.round(np.array(b.min),2),np.round(np.array(b.max),2))
z=np.load('/mnt/project-files/sim_validation_20261228/results/b3_sweep.npz'); print({k:z[k].shape for k in z.files})
