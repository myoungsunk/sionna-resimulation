from pathlib import Path
source=Path('bc.py').read_text()
source=source[:source.index('length,width=')]+'''from office import OfficeSetup
setup=OfficeSetup(anchor_standoff_m=2.7-1.8,robot_antenna_z_m=.232)
assert np.allclose(setup.anchor_position,[5.,2.2,1.8])
'''+source[source.index('scene=load_scene'):]
source=source.replace('len(rows)==864','len(rows)==756')
source=source[:source.index('jobs=sorted')]+'''from project import project
n,w=map(int,sys.argv[1:])
assert 0<=w<n<=20
for i in range(w,21+2*len(rows),n):
    t=time.time()
    station=i<21
    if station:
        r=rows[36*i]
        x=float(r['x_m'])
        y=float(r['y_m'])
        tag='A_%03d'%i
        out=root/('fit_%03d.npz'%i)
    else:
        i-=21
        r=rows[i//2]
        psi=float(r['psi_deg'])
        dx=(1-2*(i%2))*.01155
        x=float(r['x_m'])+dx*np.cos(np.deg2rad(psi))
        y=float(r['y_m'])+dx*np.sin(np.deg2rad(psi))
        tag='el_%04d'%i
        out=root/'bc'/(tag+'.npz')
    if out.exists():continue
    assert setup.position_allowed(x,y) and setup.los_status(x,y)['clear']
'''+source[source.index("    path=root/'rays'"):]
source=source.replace('    with np.load(path) as z:raw=dict(z)','''    if station:
        yaw=np.arange(0,360,10)
        h,l,(tau,event,ob,v)=project(path,yaw)
        idx=np.arange(36*i,36*i+36)
        np.savez_compressed(out,h=h,l=l,idx=idx,yaw=yaw,tau=tau,event=event,ob=ob,v=v,freq=f)
        print('A_DONE',i,x,y,len(tau),round(time.time()-t,2),flush=True)
        continue
    with np.load(path) as z:raw=dict(z)''')
Path('office_rt.py').write_text(source)
