"""Nine-station check of the RX-level-indexed FP correction. Input: <station>.pkl made by extract_station_records.py
(dict rf_dir -> list of (txn, ok, portA, fp_unc*100, rx_unc*100) per non-POLL received probe). Output: CSV on stdout."""
import pickle, sys, numpy as np
G={"0.02_0.05":[-79.115,8.166,-84.693,5.927,2.734,0.02,0.05],"0.02_0.2":[-79.115,8.166,-87.194,4.721,3.102,0.02,0.2],"0.05_0.05":[-79.678,7.989,-84.693,5.927,2.697,0.05,0.05],"0.05_0.2":[-79.678,7.989,-87.194,4.721,3.065,0.05,0.2],"0.1_0.05":[-80.646,7.672,-84.693,5.927,2.632,0.1,0.05],"0.1_0.2":[-80.646,7.672,-87.194,4.721,3.0,0.1,0.2],"0.2_0.05":[-82.69,6.937,-84.693,5.927,2.481,0.2,0.05],"0.2_0.2":[-82.69,6.937,-87.194,4.721,2.849,0.2,0.2],"0.3_0.05":[-84.875,6.041,-84.693,5.927,2.301,0.3,0.05],"0.3_0.2":[-84.875,6.041,-87.194,4.721,2.67,0.3,0.2]}
# station: (dx_m, yaw of rf_dir P001, yaw of rf_dir P036) from station_sweep_points.csv; yaw of P0kk = linear in kk between the two
ST={"campaign_P009":(-0.898,2.2,351.831),"campaign_P010":(-0.604,1.7,352.245),"campaign_P011":(-0.288,2.8,353.376),"campaign_p012_P001":(0.0,2.7,353.394),"campaign_p012_P002":(0.281,1.8,353.253),"campaign_p013_P001":(0.315,1.0,351.589),"campaign_p013_P002":(0.618,1.8,352.472),"campaign_p013_P003":(0.925,1.6,351.969),"campaign_p013_P004":(1.227,0.7,351.517)}
def fwd(x,x0,w,s): return x-(1-s)*w*np.logaddexp(0,(x-x0)/w)
xg=np.linspace(-140,20,16001)
def mk(q,mode):
    x0r,wr,x0f,wf,k,sr,sf=q; yr=fwd(xg,x0r,wr,sr)
    def f(fp,rx):
        x=np.interp(rx,yr,xg)                      # input level from raw total RX power
        if mode=="rx": return x
        u=x-k; return fp+(u-fwd(u,x0f,wf,sf))      # add the FP compression at that level
    return f
H={"raw_fp":lambda fp,rx:fp,"current":lambda fp,rx:np.where(fp>-88,fp+2.3334*(fp+88),fp)}
for k,q in G.items(): H["rxidx_"+k]=mk(q,"fp")
for k in ("0.05_0.05","0.2_0.05"): H["rxonly_"+k.split("_")[0]]=mk(G[k],"rx")
def fit(s,psi):
    p=np.radians(psi); X=np.c_[np.ones(len(p)),np.cos(2*p),np.sin(2*p)]; c=np.linalg.lstsq(X,s,rcond=None)[0]
    c6=np.linalg.lstsq(np.c_[X,np.cos(6*p),np.sin(6*p)],s,rcond=None)[0]; ph=np.arctan2(c[2],c[1])
    # signed 6psi component: projection of the 6psi term on the phase of the fundamental (ph = 2*psi0)
    return c[0],np.hypot(c[1],c[2]),np.degrees(ph/2),c6[3]*np.cos(3*ph)+c6[4]*np.sin(3*ph),np.hypot(c6[3],c6[4]),np.sqrt(np.mean((s-X@c)**2))
print("station,dx_m,curve,n_pose,c0,eta,psi0_deg,h6_signed,h6_amp,fit_rms")
for st,(dx,p1,p36) in ST.items():
    d=pickle.load(open(st+".pkl","rb"))
    for nm,h in H.items():
        S=[];PS=[]
        for rf,rows in d.items():
            if not rows: continue
            a=np.array(rows,float); a=a[a[:,1]==1]           # successful transactions only
            if len(a)==0: continue
            v=h(a[:,3]/100,a[:,4]/100); ss=[]
            for t in np.unique(a[:,0]):
                m=a[:,0]==t; A=v[m&(a[:,2]==1)]; B=v[m&(a[:,2]==0)]
                if len(A) and len(B): ss.append(np.tanh((A.mean()-B.mean())*np.log(10)/20))   # per txn: dB mean per port, D=A-B
            if len(ss)>=15: S.append(np.mean(ss)); PS.append(p1+(int(rf[1:4])-1)*(p36-p1)/35)
        r=fit(np.array(S),np.array(PS)); print("%s,%.3f,%s,%d,%.4f,%.4f,%.3f,%.4f,%.4f,%.4f"%((st,dx,nm,len(S))+r))
