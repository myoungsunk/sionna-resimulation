"""Offline diagnostic for a second projection across a natural rotation.
No estimated projection is used as an extra independent filter measurement.
"""
from pathlib import Path
import csv
import numpy as np
root=Path(__file__).parent
def save(name,rows):
    with open(root/name,'w',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)
def calc(d):
    with np.load(root/'c6_snapshot/inputs'/f'{d}.npz',allow_pickle=False) as f:
        U,X,Tr,(t0,t1)=f['U'],f['X'],f['Tr'],f['win']
    U=U[(U[:,0]>=t0)&(U[:,0]<=t1)]
    X=X[(X[:,0]>=t0)&(X[:,0]<=U[-1,0])&np.isfinite(X[:,1])]
    t,Q=X[:,:2].T
    # Only measurements completed at each RF timestamp
    k=np.searchsorted(U[:,0],t,'right')-1
    D=np.cumsum(abs(U[:,1]))[np.maximum(k,0)]
    yaw=np.r_[0,np.cumsum((U[1:,2]+U[:-1,2])*.5*np.diff(U[:,0]))]
    phi=yaw[np.maximum(k,0)]+U[np.maximum(k,0),2]*np.maximum(0,t-U[np.maximum(k,0),0])
    x,y,ref=[np.interp(t,Tr[:,0],Tr[:,i]) for i in (1,2,3)]
    rows=[]; out=[]
    for i,ti in enumerate(t):
        js=np.arange(np.searchsorted(t,ti-10.),i)
        elig=js[(np.hypot(x[js]-x[i],y[js]-y[i])<=.05)&(abs(np.sin(2*(ref[js]-ref[i])))>=np.sqrt(.75))]
        cand=js[(D[i]-D[js]<=.05)&(k[js]>=0)&(abs(np.sin(2*(phi[js]-phi[i])))>=np.sqrt(.75))]
        row=dict(drive=d,t_s=ti,ref_pair=int(bool(len(elig))),odom_pair=int(bool(len(cand))))
        rows.append(row)
        if not len(cand): continue
        j=cand[np.argmax(abs(np.sin(2*(phi[cand]-phi[i]))))]
        delta=2*(phi[j]-phi[i])
        # Most recent two well-conditioned power observations, no extra fitted offsets.
        Ueff=(Q[j]-Q[i]*np.cos(delta))/np.sin(delta)
        future=np.arange(i+1,np.searchsorted(t,ti+10.,'right'))
        test=future[(D[future]-D[i]<=.05)&(abs(np.sin(2*(phi[future]-phi[i])))>=np.sqrt(.75))]
        if not len(test):continue
        h=test[0]
        angle=2*(phi[h]-phi[i])
        pred=Q[i]*np.cos(angle)+Ueff*np.sin(angle)
        out.append(dict(drive=d,previous=t[j],now=ti,check=t[h],Qprev=Q[j],Q=Q[i],Ueff=Ueff,Qtest=Q[h],Qonly=Q[i]*np.cos(angle),pred=pred))
    total=len(rows)
    summary=dict(drive=d,n=total,ref_n=sum(r['ref_pair'] for r in rows),odom_n=sum(r['odom_pair'] for r in rows),triples=len(out))
    for m in ['Q','Qonly','pred']:
        e=np.array([r[m]-r['Qtest'] for r in out])
        summary['rmse_'+m]=np.sqrt(np.mean(e*e)) if len(e) else ''
    print(summary)
    return summary,out
if __name__=='__main__':
    allpaths=[calc(d) for d in ['Loop','Zigzag','B']]
    save('rotation.csv',[s for s,r in allpaths])
    save('triples.csv',[row for s,r in allpaths for row in r])
