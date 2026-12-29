import numpy as np
from pathlib import Path
import json, hashlib
root=Path.cwd()
reference=np.load('/previous/A_P1.npz',allow_pickle=False)
f=np.linspace(6e9,7e9,513)
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def checks(z,base):
    assert z['h'].shape==z['l'].shape==base+(513,2)
    assert np.isfinite(z['h']).all() and np.isfinite(z['l']).all()
    assert np.isfinite(z['tau']).all() and (z['tau']>=0).all()
    assert z['event'].shape==z['ob'].shape==(len(z['tau']),3)
    d,=np.flatnonzero((z['event']==0).all(axis=1))
    geom=np.linalg.norm([float(z['x'])-5.3564,float(z['y']),1.568])
    assert abs(z['tau'][d]*299792458-geom)<1e-5
    np.testing.assert_allclose(z['v'].sum(-1),z['h'][...,256,:],atol=1e-16,rtol=1e-11)
    np.testing.assert_allclose(z['v'][...,d],z['l'][...,256,:],atol=1e-16,rtol=1e-11)
assert len(list(root.glob('fit_*.npz')))==21
assert len(list((root/'bc').glob('el_*.npz')))==1512
records=[]; ac=bc=0; center_diff=[]
for j in range(21):
    dx=round((j-10)*.3,3); x=5.3564+dx
    fn='fit_%03d.npz'%j
    with np.load(fn) as z:
        assert z['x']==x and z['y']==0. and np.array_equal(z['freq'],f) and np.array_equal(z['yaw'],np.arange(0,360,10))
        checks(z,(36,));ac+=int(z['direct'])
        center_diff.append(float(abs(z['h'][:,256]-reference['H_full'][j*36:j*36+36,128]).max()))
    records.append(sha(fn)+'  '+fn)
    for i in range(72*j,72*j+72):
        fn='bc/el_%04d.npz'%i; a=i//2%36*10; delta=(1-2*(i%2))*.01155
        with np.load(fn) as z:
            assert z['i']==i and z['psi']==a
            assert abs(z['x']-x-delta*np.cos(np.deg2rad(a)))<1e-12 and abs(z['y']-delta*np.sin(np.deg2rad(a)))<1e-12
            checks(z,());bc+=int(z['direct'])
        records.append(sha(fn)+'  '+fn)
Path('wide_raw.sha256').write_text('\n'.join(records)+'\n')
inputs=['grid.py','grid_pair.py','grid_west.py','wide_apply.py','project.py','rebuild_513.py','build_ffd_bank_257.py','noflip.py','frozen.json','scene_f6/SCENE.json','M7_RT_CONFIG.json','WIDE_RT_CONFIG.json','run.sh','validate_wide.py','noflip/BANK_MANIFEST.json']+sorted(str(p) for p in Path('noflip').glob('*.npz'))
info=dict(scope='F6 baseline comparison 8.2 P1 ideal 1 GHz',poses=756,frequencies_hz=[6e9,7e9,513],anchor_xyz_m=[5.3564,0.,1.8],tag_z_m=.232,station_count=21,orientation_count=36,baseline_m=.0231,unique_combined_endpoint_geometries=756,endpoint_projections=1512,fully_traced_A_count=ac,fully_traced_BC_projections=bc,center_A_vs_500MHz_reference_H_abs_max=max(center_diff),source_sha256={s:sha(s) for s in inputs},raw_hash_list_sha256=sha('wide_raw.sha256'),checks='finite H, exact frequency and grid, element direction, single LOS and length, coherent and direct center reconstruction',status='PASS')
Path('wide_status.json').write_text(json.dumps(info,indent=2)+'\n')
print(info)
