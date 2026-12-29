from pathlib import Path
import shutil
old=Path('../measured_P1')
s=(old/'project.py').read_text()
s=s[:s.index('def proj(')].replace("banks=load_banks(Path('/ref'))","banks=[P.Bank(dict(np.load(name+'_bank.npz'))) for name in ('LP_plus45','LP_minus45')]").replace('ids==128','ids==256')
s+="""
assert np.array_equal(f,np.linspace(6.e9,7.e9,513))
assert np.array_equal(f,banks[1].freqs_hz)
"""
Path('project.py').write_text(s)
q=Path('../ext_f6/trace_sets.py').read_text()
p=q[:q.index('banks=load_banks(')]
p=p[:p.index('core,_,versions=load_runtime(')]+"from project import P,ANCHOR_ROTATION,rot_z,banks,f,groups,project\n"
p+="""
ax,ay=5.3564,0.
positions=[('P1',round(k*.3,3),0.) for k in range(-10,11)]
rows=[(tag,ax+dx,ay+dy,psi) for tag,dx,dy in positions for psi in range(0,360,10)]
assert len(rows)==756
def trace(i,x,y):
    if i<21: return root/'wide_rays'/('A_%03d.npz'%i)
    return root/'wide_rays'/('el_%04d.npz'%(i-21))
"""
p+=q[q.index("if sys.argv[1]=='A':"):].replace("jobs=[j*72+p for j in list(range(62,104))+list(range(0,62)) for p in range(36)]","jobs=[j*72+p for j in range(20,-1,-1) for p in range(36)]").replace("trace(104+job,","trace(21+job,").replace("if 128 in ids","if 256 in ids").replace("index(128)","index(256)").replace("from project import groups","").replace("        print('DONE',i,a,dx,dy,time.time()-start,flush=True)","        print('DONE',i,a,dx,dy,time.time()-start,flush=True)")
p=p.replace("        yaw=np.arange", "        if not path.exists():continue\n        yaw=np.arange")
p=p.replace("    for i in (job,mate):","    if not path.exists():continue\n    for i in (job,mate):")
Path('wide_apply.py').write_text(p)
