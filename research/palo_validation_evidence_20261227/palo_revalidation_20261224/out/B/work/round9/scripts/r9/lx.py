import os,sys; CODE='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(src)
exec(open('D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/round9/scripts/r9/sub.py').read())
grid=np.arange(0,360,10)
for kind in ['M4','M5']:
    E={}
    for i,r in ST.iterrows():
        Mi=Model(ST.drop(i).reset_index(drop=True),kind); g=S[S.station==r.station]
        p=np.deg2rad(g.psi_deg.values); e=g.s_meas.values-Mi.hs(g.dx_m.values+AXd,p)[0]
        o=np.argsort(g.psi_deg.values%360); pp=g.psi_deg.values[o]%360; ee=e[o]
        E[r.station]=np.interp(grid,np.r_[pp-360,pp,pp+360],np.r_[ee,ee,ee])
    pos=positions(True); V=[]
    for m in pos: V.append((ST.set_index('station').loc[m,'dx'].mean(),np.mean([E[s] for s in m],0)))
    V=sorted(V,key=lambda t:t[0])
    tot=[];dev=[]
    for (x1,a),(x2,b) in zip(V[:-1],V[1:]):
        tot.append((a,b)); dev.append((a-a.mean(),b-b.mean()))
    def c(L): A=np.concatenate([u for u,_ in L]); B_=np.concatenate([v for _,v in L]); return np.corrcoef(A,B_)[0,1]
    sp=np.mean(np.diff([v[0] for v in V]))
    for nm,L in [('total (1)+(2)',tot),('psi-dependent (2)',dev)]:
        r1=c(L); print(kind,nm,'adjacent corr at same heading %.3f, spacing %.3f m, L=%s'%(r1,sp,'%.3f m'%(-sp/np.log(r1)) if r1>0 else 'nan'))
