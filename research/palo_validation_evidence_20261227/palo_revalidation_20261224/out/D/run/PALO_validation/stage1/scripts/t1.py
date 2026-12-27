"""T1a-c 단위 시험. 인자: 패턴 보간 차수(1=원본 쌍선형, 3=진단용 3차)."""
from s1 import *
o=int(sys.argv[1]); M=model(33,o); d=pd.read_csv(CODE.parent/'results/meas_drive_epochs.csv.gz'); x,y,p=d.x.values,d.y.values,d.psi.values; dx,dy=x-F.AX,y-F.AY
A,B,C,bad=[],[],[],[]
def Q(X,Y,P,a): return M.s(X,Y,P+np.deg2rad(a),return_q=True,chunk=2000)
for a in CAND:
    s,qp,qm=Q(x,y,p,a); s2=-(qm-qp)/(qm+qp)                                   # 포트 순서 교환
    (x1,y1),(x2,y2)=rot(dx,dy,D),rot(dx,dy,-D); u=Q(F.AX+x1,F.AY+y1,p+D,a); v=Q(F.AX+x2,F.AY+y2,p-D,a)
    q=(u[0]-v[0])/(2*D); sw=lambda z:-(z[2]-z[1])/(z[2]+z[1]); qs=(sw(u)-sw(v))/(2*D); J=q**2/d.R.values
    A.append(dict(tag=a,s_rel=np.abs(s2+s).max()/np.abs(s).max(),q_rel=np.abs(qs+q).max()/np.abs(q).max(),q2_rel=np.abs(qs**2-q**2).max()/(q**2).max()))
    for name,f in (('h_psi',h_psi),('q',q_joint)):
        e={h:f(M,x,y,p,a,np.deg2rad(h)) for h in (.25,.5,1)}; ref=(4*e[.25]-e[.5])/3; e1,e5,e25=e[1]-ref,e[.5]-ref,e[.25]-ref
        r1=np.abs(e1)/np.maximum(np.abs(e5),1e-15); st=np.abs(e[1]-e[.5])/np.maximum(np.abs(e[.5]-e[.25]),1e-15); ok=(r1>=3)&(r1<=5); sig=np.abs(e5)>1e-3*rms(e[.5])
        B.append(dict(tag=a,what=name,rms_val=rms(e[.5]),rms_1_05=rms(e[1]-e[.5]),rms_05_025=rms(e[.5]-e[.25]),step_ratio=rms(e[1]-e[.5])/rms(e[.5]-e[.25]),err_ratio=rms(e1)/rms(e5),
            pose_in_3_5_pct=100*ok.mean(),pose_med_ratio=np.median(r1),bad_and_material_pct=100*(~ok&sig).mean(),max_err05_rel=np.abs(e5).max()/rms(e[.5])))
        for k in np.flatnonzero(~ok&sig): bad.append((d.route[k],d.t[k],dx[k],dy[k],np.rad2deg(p[k]),a,name,r1[k],e5[k]))
    yaw=-(S(M,x,y,p,a,.5)-S(M,x,y,p,a,-.5))/(2*D); hp=h_psi(M,x,y,p,a)
    for h in (.005,.01,.02):
        hx=(S(M,x+h,y,p,a)-S(M,x-h,y,p,a))/(2*h); hy=(S(M,x,y+h,p,a)-S(M,x,y-h,p,a))/(2*h); c=-dy*hx+dx*hy+hp
        C.append(dict(tag=a,h_cm=100*h,rel_rms_chain=rms(c-q)/rms(q),max_chain=np.abs(c-q).max(),rel_rms_anchor_yaw=rms(yaw-q)/rms(q),max_anchor_yaw=np.abs(yaw-q).max()))
r0=np.sqrt(dx**2+dy**2+F.HEIGHT**2); dr=max(np.abs(np.sqrt(sum(z**2 for z in rot(dx,dy,np.deg2rad(e)))+F.HEIGHT**2)-r0).max() for e in (.25,.5,1,5,90,180))
A,B,C=map(pd.DataFrame,(A,B,C)); 
for n,T in zip('abc',(A,B,C)): T.to_csv(O1/f't1{n}_order{o}.csv',index=False)
pd.DataFrame(bad,columns=['route','t','dx','dy','psi_deg','tag','what','err_ratio','err05']).to_csv(O1/f't1b_bad_order{o}.csv.gz',index=False,float_format='%.6g')
pd.set_option('display.width',250); print('order',o); print(A.to_string());print(B.round(5).to_string());print(C.to_string()); print('max range change m',dr)
print('T1a',(A.iloc[:,1:].max().max()<=1e-12),'| T1b rms ratio in 3-5 for all',B.err_ratio.between(3,5).all() and B.step_ratio.between(3,5).all(),'| T1c range',dr<=1e-9,'chain<=1e-3',(C.rel_rms_chain<=1e-3).groupby(C.h_cm).all().to_dict())
