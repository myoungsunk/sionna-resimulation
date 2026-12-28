from rtgen import *
z=np.load('/home/user/w/rt/drives.npz'); D=np.concatenate([z[n][::20] for n in z.files]); xyz=np.c_[D[:,:2],np.full(len(D),.232)]; print(len(D)); sc=build('corridor'); S={}
for nm,kw in (('off',{}),('on',dict(diffraction=True)),('on+edge',dict(diffraction=True,edge_diffraction=True))):
    t=time.time(); a,b,n,d=power(sc,xyz,D[:,2],**kw); S[nm]=(a-b)/(a+b); print(nm,round(time.time()-t,1),'s paths',np.percentile(n,[0,50,100]),'ds rms %.4f max %.3f p99 %.3f'%((lambda e:(np.sqrt(np.mean(e**2)),abs(e).max(),np.quantile(abs(e),.99)))(S[nm]-S['off'])),flush=True)
