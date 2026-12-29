"""Collect F6 manuscript positions and element channels into three aligned datasets."""
import csv
import json
from pathlib import Path
import numpy as np
from gate import cir, first

d=Path('P1_R5')
d.mkdir(exist_ok=True)
rows=list(csv.DictReader(open('reference_poses.csv')))
ids=np.array([int(r['pose_id']) for r in rows])
x,y,yaw=[np.array([float(r[k]) for r in rows]) for k in ('x_m','y_m','psi_deg')]
scene=json.load(open('scene_f6/SCENE.json'))
ax,ay,az=[scene['anchor'][k+'_m'] for k in 'xyz']
obj={i+1:m['object'] for i,m in enumerate(scene['material_bindings'])}
labels={1:'reflection',2:'diffuse',4:'refraction',8:'diffraction'}
idx={pid:i for i,pid in enumerate(ids)}
n=len(rows)
assert n==len(idx)==864
with np.load('fit_000.npz') as z:
    f=z['freq']
delay=np.arange(4*len(f))/(4*len(f)*np.diff(f)[0])
def paths(target,j,port,z,value):
    for u,t in enumerate(z['tau']):
        ev=z['event'][u]
        seq=['%s:%s'%(labels[e],obj[int(o)]) for e,o in zip(ev,z['ob'][u]) if e]
        a=value[:,u]
        target.append((j,port,u,t*1e9,a.real,a.imag,int((ev==1).sum()),'>'.join(seq) or 'LoS'))
def emit(c,h,l,xx,yy,table,ports):
    assert h.shape==l.shape==(n,257,2)
    assert np.isfinite(h).all() and np.isfinite(l).all()
    fp,amp=first(h)
    fl=cir(l)[np.arange(n),fp]
    np.savez_compressed(d/(c+'_P1.npz'),H_full=h,H_los=l,CIR=cir(h),fp_index=fp,fp_amp=amp,
          frequencies_hz=f,delay_s=delay,dx_m=x-ax,dy_m=y-ay,psi_deg=yaw,element=ports,
          element_x_m=xx,element_y_m=yy,pose_id=ids,nominal_dx_m=np.rint(np.array([float(r['dx']) for r in rows])/.3)*.3)
    with open(d/(c+'.csv'),'w',newline='') as out:
        w=csv.writer(out)
        w.writerow('config set dx_m dy_m psi_deg element P_los P_mp_total P_mp_fp fp_power fp_phase_rad pose_id attempt element_x_m element_y_m'.split())
        for i,r in enumerate(rows):
            for p in range(2):
                w.writerow([c,'P1_R5',x[i]-ax,y[i]-ay,yaw[i],ports[p],np.mean(abs(l[i,:,p])**2),np.mean(abs(h[i,:,p]-l[i,:,p])**2),abs(amp[i,p]-fl[i,p])**2,abs(amp[i,p])**2,np.angle(amp[i,p]),ids[i],r['attempt'],xx[i,p],yy[i,p]])
    table.sort(key=lambda item:item[:3])
    keys='pose_index element_id path_id delay_ns amp_re amp_im n_bounce interaction'.split()
    data=dict(zip(keys,map(np.asarray,zip(*table))))
    data['pose_id']=ids[data['pose_index']]
    if c=='A':
        del data['element_id']
    else:
        for key in ['amp_re','amp_im']:data[key]=data[key].ravel()
    np.savez_compressed(d/(c+'_P1_paths.npz'),**data)
    print(c,len(table),len(fp),flush=True)
def make_a():
    h=np.empty((n,len(f),2),complex)
    l=np.empty_like(h)
    table=[]
    used=np.zeros(n,int)
    for j in range(25):
        with np.load('fit_%03d.npz'%j) as file:z=dict(file)
        for a,pid in enumerate(z['idx']):
            i=idx[pid]
            assert z['yaw'][a]==yaw[i]
            h[i]=z['h'][a]
            l[i]=z['l'][a]
            used[i]+=1
            paths(table,i,-1,z,z['v'][a])
    assert (used==1).all()
    emit('A',h,l,np.repeat(x[:,None],2,1),np.repeat(y[:,None],2,1),table,['+','-'])
def make_bc():
    h=np.empty((n,len(f),2,3),complex)
    l=np.empty_like(h)
    xx=np.empty((n,2))
    yy=np.empty_like(xx)
    tables=[[],[],[]]
    direct=[]
    for i in range(n*2):
        j,p=divmod(i,2)
        with np.load('bc/el_%04d.npz'%i) as file:z=dict(file)
        assert z['i']==i and z['psi']==yaw[j]
        with np.load('co/el_%04d.npz'%i) as file:extra=dict(file)
        assert extra['i']==i
        h[j,:,p,2]=extra['h']
        l[j,:,p,2]=extra['l']
        paths(tables[2],j,p,z,extra['v'][None,:])
        h[j,:,p,:2]=z['h']
        l[j,:,p,:2]=z['l']
        xx[j,p]=z['x']
        yy[j,p]=z['y']
        if z['direct']:direct.append(i)
        for k in range(2):paths(tables[k],j,p,z,z['v'][k:k+1])
    for k,c in enumerate(['B','C','B_co']):
        emit(c,h[:,:,:,k],l[:,:,:,k],xx,yy,tables[k],['front','rear'])
    json.dump(direct,open(d/'direct_elements.json','w'))
if __name__=='__main__':
    import sys
    if 'A' in sys.argv:make_a()
    if 'BC' in sys.argv:make_bc()
