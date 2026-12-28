from rtgen import *
q=json.load(open('/home/user/w/office/rf_poses.json')); H=np.load('/home/user/w/office/H_full.npy',mmap_mode='r'); print(H.shape); xyz=np.array([[r['x'],r['y'],r['z_m']] for r in q]); yaw=np.array([r['yaw_deg'] for r in q],float)
h=np.asarray(H)[...,0]; W=np.abs(np.fft.ifft(h*np.hanning(257)[None,:,None],n=1028,axis=1))**2; A=np.sqrt(W.sum(-1)); i=np.argmax(A>=.3*A.max(1,keepdims=True),1); p=W[np.arange(len(W)),i]; st=(p[:,1]-p[:,0])/p.sum(1)
sc=build('office'); a,b,n,d=power(sc,xyz,yaw,stored=True); s=(a-b)/(a+b); los=np.linalg.norm(xyz-np.array(MET['anchor']),axis=1)/299792458.
e=s-st; k=np.array([r['station_id'] for r in q]); print('office s vs stored: rms %.4f med %.4f max %.3f corr %.5f'%(np.sqrt(np.mean(e**2)),np.median(abs(e)),abs(e).max(),np.corrcoef(s,st)[0,1])); print({u:round(float(np.sqrt(np.mean(e[k==u]**2))),3) for u in np.unique(k)}); print('paths',np.percentile(n,[0,50,100]),'direct present',np.mean(abs(d-los)<1e-11))
