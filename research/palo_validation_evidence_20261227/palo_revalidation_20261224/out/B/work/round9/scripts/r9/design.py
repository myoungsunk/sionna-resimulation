import os,sys
CODE='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
exec(open('D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/round9/scripts/r9/sub.py').read())
P22=positions(True); dxs=[ST.set_index('station').loc[m,'dx'].mean() for m in P22]
print('P22 dx',np.round(dxs,2))
def pick(vals): return [P22[int(np.argmin(np.abs(np.array(dxs)-v)))] for v in vals]
DES={'S26':positions(False),'P22':P22,
 'T2':subsets()['T2'],'T3':subsets()['T3'],
 'Z13 (N5 M4 F4)':pick([-3.0,-2.41,-1.82,-1.2,-0.6,-0.29,0,0.3,0.62,1.23,1.81,2.43,3.05]),
 'Z11 (N5 M4 F2)':pick([-3.0,-1.82,-1.2,-0.6,-0.29,0,0.3,0.62,1.23,1.81,3.05]),
 'Z11b (N3 M4 F4)':pick([-3.0,-2.41,-1.82,-1.2,-0.6,0,0.62,1.23,1.81,2.43,3.05]),
 'Z9 (N3 M4 F2)':pick([-3.0,-1.82,-1.2,-0.6,0,0.62,1.23,1.81,3.05]),
 'Z9b (N5 M2 F2)':pick([-3.0,-1.51,-0.6,-0.29,0,0.3,0.62,1.52,3.05]),
}
allm=positions(False)
for k,m in DES.items():
    STs=make_ST(m); used=set(sum(m,[])); out=[]
    for kind in ('M4',):
        Mk=Model(STs,kind)
        for n in ST.station:
            if n in used: continue
            g=S[S.station==n]; e=g.s_meas.values-Mk.hs(g.dx_m.values+AXd,np.deg2rad(g.psi_deg.values))[0]
            out+=[(g.dx_m.values.mean(),v) for v in e]
    z4,_=loso_sub(STs,'M4')
    L=pd.DataFrame(out,columns=['dx','e'])
    if len(L): L['z']=zidx(L.dx); ho=L.groupby('z').e.apply(lambda e: np.sqrt(np.mean(e**2))).reindex([0,1,2]).round(3).tolist(); nh=L.groupby('z').size().reindex([0,1,2]).fillna(0).astype(int).tolist()
    else: ho=nh='-'
    zc=pd.Series(zidx(STs.dx)).value_counts().reindex([0,1,2]).fillna(0).astype(int).tolist()
    print(f'{k:18s} n={len(STs):2d} per zone {zc} dx={np.round(STs.dx.values,2).tolist()}')
    print(f'   held-out station s RMS by zone {ho} (pose rows {nh}); within-set LOSO sqrt(Rss) M4 {np.sqrt(z4).round(3).tolist()}')
