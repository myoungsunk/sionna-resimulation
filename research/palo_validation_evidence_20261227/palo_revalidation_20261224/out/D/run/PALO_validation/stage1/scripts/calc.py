"""q 와 u_gamma 직접 계산. 인자: 주파수수 보간차수 태그집합(all|cand|cand5) 조각k/전체m. 결과 cache/q_*.npz"""
from s1 import *
n,o,w=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]; k,m=map(int,sys.argv[4].split('/'))
A=ALL if w in ('all','allq') else np.array([a%360 for a in CAND]); A=A[k::m]
M=model(n,o); d=pd.read_csv(CODE.parent/'results/meas_drive_epochs.csv.gz'); a=(d.x.values,d.y.values,d.psi.values)
u=dict(u=np.stack([u_gamma(M,*a,t) for t in A],1),s=np.stack([S(M,*a,t) for t in A],1)) if w!='allq' else {}   # allq = q 만
np.savez(CACHE/f'q_{w}_f{n}_o{o}_{k}of{m}.npz',tag=A,q=np.stack([q_joint(M,*a,t) for t in A],1),**u)
print('done',sys.argv[1:],len(A))
