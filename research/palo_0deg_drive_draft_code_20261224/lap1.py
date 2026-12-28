from pol import *
U,X,Tr,w=load('Loop')
c=[w[0],w[0]+496,w[0]+958,w[1]]
rows=[]
def go(n,a,b,r='Loop'):
    R={p:rep(r,p,a,b) for p in('fixed','both','diag','turn')}
    f=R['fixed']; print(n,'%.0f s'%(b-a),{p:round(float(np.median(R[p]['grid'])),2) for p in R},'paired f-both %.2f [%.2f %.2f] f-turn %.2f'%(np.median(f['grid']-R['both']['grid']),*np.percentile(f['grid']-R['both']['grid'],[10,90]),np.median(f['grid']-R['turn']['grid'])),'cells DT',f['cell'].round(0).tolist(),flush=True)
    return R
go('whole',w[0],w[1])
for i in range(3): go(f'lap{i+1}',c[i],c[i+1])
go('lap1+2',c[0],c[2])
# whole run, RMSE split by lap
R={p:rep('Loop',p) for p in('fixed','both','turn')}
t=np.array(R['fixed']['ts'])
for i in range(3):
    m=(t>=c[i])&(t<c[i+1]); print('in-run lap',i+1,{p:round(float(np.median(np.sqrt((R[p]['E'][m]**2).mean(0)))),2) for p in R})
u=U[(U[:,0]>=w[0])&(U[:,0]<=w[1])]
