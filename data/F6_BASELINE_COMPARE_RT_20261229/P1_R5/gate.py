import numpy as np,csv,sys
from pathlib import Path
def harmonic(y,p):
    y=np.deg2rad(y)
    s=(p[:,0]-p[:,1])/p.sum(axis=1)
    u=np.linalg.lstsq(np.column_stack([np.ones(len(y)),np.cos(2*y),np.sin(2*y)]),s,rcond=None)[0]
    return u[1]+1j*u[2]
def eta(y,p):return abs(harmonic(y,p))
def cir(h):
    return np.fft.ifft(h*np.hanning(h.shape[1])[None,:,None],n=4*h.shape[1],axis=1)*h.shape[1]
def first(h):
    z=cir(h)
    m=abs(z)
    row=np.arange(len(h))
    strong=m.max(axis=1).argmax(axis=1)
    v=m[row,:,strong]
    idx=(v>=.3*v.max(axis=1)[:,None]).argmax(axis=1)
    return idx,z[row,idx]
def fit(h,l,y):
    return np.array([eta(y,(abs(l)**2).mean(1)),eta(y,abs(first(h)[1])**2),eta(y,(abs(h)**2).mean(1))])
def audit(label,values):
    ref=np.loadtxt('fig.csv',delimiter=',',skiprows=1)
    diff=np.abs(values[:,1:]-values[:,:1])
    mae=diff.mean(0)
    print(label,'MAE',mae,'projected',np.abs(values[:,0]-ref[:,1]).mean(),'max deviation per curve',abs(values-ref[:,2:]).max(0),'FP closer',sum(diff[:,0]<diff[:,1]))
    np.savetxt(label+'.csv',np.c_[ref,values,diff],delimiter=',',header='nominal_dx,projection,paper_los,paper_fp,paper_total,los,first,total,delta_fp,delta_total',comments='')
