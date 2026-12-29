"""Matched starts for comparing predicted information to actual 30-second gains. No transfer of end states between windows."""
from shared import *
def run(n):
 U,X,T,ids,t,k,u,v,p=splitlog(n)
 out=[]
 for j,ix in blocks(t,U[0,0],U[-1,0],30):
  left=U[0,0]+j*30;right=left+30
  # Include the first motion sample at/after the right boundary to process a pending
  # RF packet. The 1 s scorer still cannot use that state if its clock is later than the grid.
  i=max(0,np.searchsorted(U[:,0],left,side='right')-1)
  b=min(len(U),np.searchsorted(U[:,0],right)+1)
  sub=U[i:b];xx=X[(X[:,0]>=left)&(X[:,0]<right)]
  assert np.isfinite(xx[:,1]).sum()==len(t[ix])
  score={}
  for m in ['B','C','D','E']:
   o=sc.RUN(sub,xx,T,[conf(m)])
   q,N=sc.grid_score(sub,T,o['hist'],left,right)
   assert N==dict(grid=30,no_reference=0,stale=0)
   score[m]=(q['head'][0],q['xy'][0])
  for ii,seed in enumerate(SEEDS):
   out.append([n,j,seed]+[score[m][k][ii] for k in [0,1] for m in 'BCDE'])
 print(n,len(out),flush=True)
 return out
if __name__=='__main__':
 z=pd.DataFrame([q for r in parallel(run) for q in r],columns='drive block seed B C D E xy_B xy_C xy_D xy_E'.split())
 write(z,'s6_reset_seeds')
 print(z.groupby(['drive','block']).median().groupby('drive').mean())
