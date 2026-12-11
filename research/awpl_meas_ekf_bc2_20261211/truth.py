import os
import sys; from load import *
def truth(run):
    D=pd.read_pickle(os.path.join(os.environ.get('WORK','.'),f'mapicp_{run}.pkl')).dropna(subset=['mx']).sort_values('t')
    L=lidar(run); L=L[L.ok]
    fy=np.interp(D.t,L.t,np.unwrap(L.fyaw)); my=np.unwrap(D.myaw.values)
    early=np.interp(D.t,L.t,L.fx)<1.0
    if os.environ.get('TRUTH_DELTA')=='full': early=np.ones(len(D),bool)  # whole-drive median instead of the early x<1 m part
    delta=np.median((my-fy)[early]); delta=np.angle(np.exp(1j*delta))
    D=D.assign(yaw=np.unwrap(D.myaw.values)-delta)
    return D[['t','mx','my','yaw','Hxx','rms']].rename(columns={'mx':'x','my':'y'}), delta
if __name__=='__main__':
    for r in ['B','C2']:
        D,d=truth(r); print(r,'delta deg',np.rad2deg(d).round(2),len(D))
