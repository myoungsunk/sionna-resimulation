import sys; CALN=sys.argv[1]
import os,sys; CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(src)
exec(open('/home/user/work/r30w/r9/sub.py').read())
sc=open('/home/user/work/r30w/rc/sweep_cal.py').read(); exec(sc[sc.index('RC='):sc.index('def build')])
import pickle
CAL=pickle.load(open('/home/user/work/r30w/rc/sweep_cal.pkl','rb'))[CALN]
ST=CAL['ST'].copy(); SIG_SP=float(CAL['sigp'])
if CALN!='CURRENT':
    S=S.copy(); S['s_meas']=PTS['s_'+CALN].values; S=S[np.isfinite(S.s_meas)].reset_index(drop=True)
    tq=txn_s(CALN); T=T.drop(columns=['s']).merge(tq,on=['new_name','rf_dir','txn'],how='left')
# packet noise per pose
w=T[np.isfinite(T.s)].groupby(['new_name','rf_dir']).agg(v=('s','var'),n=('s','size'),dx=('dx','first')).reset_index(); w['z']=zidx(w.dx)
for kind in ['M4','M5']:
    rows=[]
    for i,r in ST.iterrows():
        Mi=Model(ST.drop(i).reset_index(drop=True),kind); g=S[S.station==r.station]
        p=np.deg2rad(g.psi_deg.values); e=g.s_meas.values-Mi.hs(g.dx_m.values+AXd,p)[0]; d=e-e.mean()
        def ex(cols):
            A=np.c_[cols]; c=np.linalg.lstsq(A,d,rcond=None)[0]; return d-A@c
        r2=ex(np.c_[np.cos(2*p),np.sin(2*p)]); r12=ex(np.c_[np.cos(2*p),np.sin(2*p),np.cos(p),np.sin(p)]); r124=ex(np.c_[np.cos(2*p),np.sin(2*p),np.cos(p),np.sin(p),np.cos(4*p),np.sin(4*p)])
        wp=w[w.new_name==r.station]; pk=np.mean(wp.v/wp.n)   # packet var of the pose mean
        rows.append(dict(dx=r.dx,b=e.mean()**2,vh=np.mean(d**2),h2=np.mean(d**2)-np.mean(r2**2),h1=np.mean(r2**2)-np.mean(r12**2),h4=np.mean(r12**2)-np.mean(r124**2),rest=np.mean(r124**2),pkmean=pk,pktxn=wp.v.mean()))
    R=pd.DataFrame(rows); R['z']=zidx(R.dx)
    G=R.groupby('z').mean(numeric_only=True); G['n']=R.groupby('z').size(); G['pkt_txn_std']=np.sqrt(w.groupby('z').v.mean())
    print(kind); print(G[['n','b','vh','h2','h1','h4','rest','pkmean','pktxn','pkt_txn_std']].round(4).to_string())
    a=R.mean(numeric_only=True); fr=a.vh/(a.b+a.vh); print('  frac vh/(b+vh) %.4f  zone'%fr, (G.vh/(G.b+G.vh)).round(4).tolist(), ' with pkt per txn %.4f'%(a.vh/(a.b+a.vh+a.pktxn)), 'sigp',SIG_SP)
    print('  all: b %.4f vh %.4f (2psi %.4f, 1psi %.4f, 4psi %.4f, rest %.4f) pkt-of-mean %.5f pkt per txn %.4f'%(a.b,a.vh,a.h2,a.h1,a.h4,a.rest,a.pkmean,a.pktxn))
