from pathlib import Path
import csv,json,sys
import numpy as np
from gate import first
base=Path(sys.argv[1])
setname,mode=sys.argv[2:4]
dest=Path('delivery')/setname
dest.mkdir(parents=True,exist_ok=True)
scene=json.load(open(base/'scene_f6/SCENE.json'))
ax,ay,az=[scene['anchor'][k+'_m'] for k in 'xyz']
assert abs(az-.232-1.568)<1e-12
spec={'P2a':(0,31),'P2b':(31,62),'P3':(62,104),'Office':(0,21),'P1':(0,21),'P1_1GHz':(0,21)}
lo,hi=spec[setname]
count=hi-lo
n=count*36
yaw=np.tile(np.arange(0,360,10),count)
if setname=='P2a':dx=np.arange(-15,16)/50
elif setname=='P2b':dx=np.arange(60,91)/50
else:dx=np.tile(np.round(np.arange(-10,11)*.3,3),count//21)
dy=np.repeat([-.30,.30],21) if setname=='P3' else np.zeros(count)
xx0=np.repeat(ax+dx,36)
yy0=np.repeat(ay+dy,36)
ids=np.arange(n)
rows=[dict(pose_id=i,attempt='%s_%03d'%(setname,i//36),x_m=xx0[i],y_m=yy0[i],psi_deg=yaw[i],dx=dx[i//36]) for i in range(n)]
with (dest/'poses.csv').open('w',newline='') as file:
    writer=csv.DictWriter(file,fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
f=np.linspace(6e9,7e9,513) if setname=='P1_1GHz' else 6.5e9+np.arange(-128,129)*1950000.
delay=np.arange(4*len(f))/(4*len(f)*np.diff(f)[0])
def cir(h):
    return np.fft.ifft(h*np.hanning(h.shape[1])[None,:,None],n=4*h.shape[1],axis=1)*h.shape[1]
def read(file):
    with np.load(file,allow_pickle=False) as z:return dict(z)


d=dest
x,y=xx0,yy0
obj={i+1:m['object'] for i,m in enumerate(scene['material_bindings'])}
labels={1:'reflection',2:'diffuse',4:'refraction',8:'diffraction'}
def paths(target,j,port,z,value):
    for u,t in enumerate(z['tau']):
        ev=z['event'][u]
        seq=['%s:%s'%(labels[e],obj[int(o)]) for e,o in zip(ev,z['ob'][u]) if e]
        a=value[:,u]
        target.append((j,port,u,t*1e9,a.real,a.imag,int((ev==1).sum()),'>'.join(seq) or 'LoS'))
def emit(c,h,l,xx,yy,table,ports):
    assert h.shape==l.shape==(n,len(f),2)
    assert np.isfinite(h).all() and np.isfinite(l).all()
    fp,amp=first(h)
    fl=cir(l)[np.arange(n),fp]
    np.savez_compressed(d/(c+"_"+setname+".npz"),H_full=h,H_los=l,CIR=cir(h),fp_index=fp,fp_amp=amp,
          frequencies_hz=f,delay_s=delay,dx_m=np.repeat(dx,36),dy_m=np.repeat(dy,36),psi_deg=yaw,element=ports,
          element_x_m=xx,element_y_m=yy,pose_id=ids,nominal_dx_m=np.repeat(dx,36))
    with open(d/(c+'.csv'),'w',newline='') as out:
        w=csv.writer(out)
        w.writerow('config set dx_m dy_m psi_deg element P_los P_mp_total P_mp_fp fp_power fp_phase_rad pose_id attempt element_x_m element_y_m'.split())
        for i,r in enumerate(rows):
            for p in range(2):
                w.writerow([c,setname,dx[i//36],dy[i//36],yaw[i],ports[p],np.mean(abs(l[i,:,p])**2),np.mean(abs(h[i,:,p]-l[i,:,p])**2),abs(amp[i,p]-fl[i,p])**2,abs(amp[i,p])**2,np.angle(amp[i,p]),ids[i],r['attempt'],xx[i,p],yy[i,p]])
    table.sort(key=lambda item:item[:3])
    keys='pose_index element_id path_id delay_ns amp_re amp_im n_bounce interaction'.split()
    data=dict(zip(keys,map(np.asarray,zip(*table))))
    data['pose_id']=ids[data['pose_index']]
    if c=='A':
        del data['element_id']
    else:
        for key in ['amp_re','amp_im']:data[key]=data[key].ravel()
    np.savez_compressed(d/(c+'_'+setname+'_paths.npz'),**data)
    print(c,len(table),len(fp),flush=True)
def make_bc():
    h=np.empty((n,len(f),2,2),complex)
    l=np.empty_like(h)
    xx=np.empty((n,2))
    yy=np.empty_like(xx)
    tables=[[],[]]
    direct=[]
    for i in range(n*2):
        j,p=divmod(i,2)
        with np.load(base/('bc/el_%04d.npz'%(i+lo*72))) as file:z=dict(file)
        assert z['i']==i+lo*72 and z['psi']==yaw[j]
        h[j,:,p]=z['h']
        l[j,:,p]=z['l']
        xx[j,p]=z['x']
        yy[j,p]=z['y']
        if z['direct']:direct.append(i)
        for k in range(2):paths(tables[k],j,p,z,z['v'][k:k+1])
    for k,c in enumerate(['B','C']):
        emit(c,h[:,:,:,k],l[:,:,:,k],xx,yy,tables[k],['front','rear'])
    json.dump(direct,open(d/'direct_elements.json','w'))
def build_a():
    h=np.empty((n,len(f),2),complex)
    l=np.empty_like(h)
    table=[]
    direct=[]
    for j in range(lo,hi):
        z=read(base/('fit_%03d.npz'%j))
        start=(j-lo)*36
        if 'direct' in z and z['direct']:direct.append(j)
        np.testing.assert_array_equal(z['freq'],f)
        np.testing.assert_array_equal(z['yaw'],yaw[start:start+36])
        if 'x' in z:
            np.testing.assert_allclose([z['x'],z['y']],[xx0[start],yy0[start]],rtol=0,atol=1e-12)
        h[start:start+36]=z['h']
        l[start:start+36]=z['l']
        for k in range(36):
            paths(table,start+k,-1,z,z['v'][k])
    emit('A',h,l,np.tile(xx0[:,None],(1,2)),np.tile(yy0[:,None],(1,2)),table,['+','-'])
    json.dump(direct,open(d/'exact_A.json','w'))


def build_auxiliary():
    assert setname=='P1' and len(f)==257
    h=np.empty((n,len(f),2),complex)
    l=np.empty_like(h)
    xx=np.empty((n,2))
    yy=np.empty_like(xx)
    table=[]
    for i in range(n*2):
        j,p=divmod(i,2)
        raw=read(base/('bc/el_%04d.npz'%i))
        aux=read(base/('co/el_%04d.npz'%i))
        assert aux['i']==i and raw['i']==i and raw['psi']==yaw[j]
        h[j,:,p]=aux['h']
        l[j,:,p]=aux['l']
        xx[j,p]=raw['x']
        yy[j,p]=raw['y']
        paths(table,j,p,raw,aux['v'][None,:])
    emit('B_co',h,l,xx,yy,table,['front','rear'])

if mode=='CO':build_auxiliary()
elif mode=='A':build_a()
elif mode=='BC':make_bc()
else:raise ValueError(mode)

