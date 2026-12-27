"""Uncalibrated FFD prediction q(dx,dy,psi) on a grid (no measured data). Forward model = run_ffd_los_validation.py functions, unchanged.
usage: ffd_grid.py build|check <variant>   (P04A = out/04alt)
variants: pub = published EQ5/M0 convention (old FFD, tag 0 deg, anchor diag(1,-1,-1), TX LP+45, A=LP-45)
          oldphys / newphys = orientation and ports confirmed on the hardware (PALO_validation/ffd2/REGISTRATION_KO.md, 4th registration): tag Rz(180),
          anchor diag(-1,1,-1), TX LP-45, A=LP+45; old FFD / feed-network FFD (RT_257 bank)"""
import os,sys,time
import numpy as np
from multiprocessing import Pool
P=os.environ['P04A']; sys.path.insert(0,P+'/code')
import ffd_los_validation_copy as F
DX=np.arange(-4.5,4.5001,0.05); DY=np.arange(-1.0,1.0001,0.1); PS=np.arange(0,360,3.0)
_b=None; V=sys.argv[2] if len(sys.argv)>2 else 'pub'; NEW='C:/Users/Myoungsun Kim/Documents/Codex/2026-12-22/ffd/outputs/RT_257/'
if V!='pub': F.ANCHOR_ROT=np.diag([-1.,1.,-1.])
def bank(p):
    z=np.load(NEW+f'LP_{p}_bank.npz'); k=slice(None,None,8)      # 33 of 257 bins (15.6 MHz), cubic in frequency like the 25 MHz raw grid
    return dict(freq_hz=z['freqs_hz'][k].astype(float),theta_rad=np.deg2rad(z['theta_deg'].astype(float)),phi_rad=np.deg2rad(z['phi_deg'].astype(float)),e_theta=z['e_theta'][k],e_phi=z['e_phi'][k])
def q(dx,dy,psi):
    """dx,dy = tag minus anchor [m]; psi = tag yaw [deg]"""
    global _b
    if _b is None: _b=(bank('plus45'),bank('minus45')) if V=='newphys' else (F.load_and_verify_ffd(F.FFD_PLUS_ZIP),F.load_and_verify_ffd(F.FFD_MINUS_ZIP))
    out=[]; ph=V!='pub'
    for i in range(0,len(dx),720):
        s=slice(i,i+720); out.append(F.dw1000_3tap_fp_q(F.synthesize_los_channel_ffd(*_b,dx[s]+F.ANCHOR_POS[0],dy[s]+F.ANCHOR_POS[1],psi[s]+180*ph),tx=int(ph),rx_swapped=not ph))
    return np.concatenate(out)
def row(x):
    Y,A=np.meshgrid(DY,PS,indexing='ij'); return q(np.full(Y.size,x),Y.ravel(),A.ravel()).reshape(Y.shape)
if __name__=='__main__':
    if sys.argv[1]=='build':
        t=time.time()
        with Pool(8) as p: G=np.array(p.map(row,DX,chunksize=2))
        np.savez_compressed(P+f'/ffd_grid_{V}.npz',G=G,DX=DX,DY=DY,PS=PS); print(G.shape,np.isfinite(G).all(),G.min(),G.max(),'%.0f s'%(time.time()-t))
    if sys.argv[1]=='check':
        import pandas as pd; from ffd_model import FFDModel
        D=pd.read_csv('D:/SLAM_bot/research/awpl_ffd_los_transfer_validation_20261210/predictions.csv')
        d=q(D.x_m.values-F.ANCHOR_POS[0],D.y_m.values-F.ANCHOR_POS[1],D.psi_deg.values); print(V,'direct vs stored M0 max',np.abs(d-D.M0).max(),'rms vs measured s %.4f corr %.3f'%(np.sqrt(((d-D.s_meas)**2).mean()),np.corrcoef(d,D.s_meas)[0,1]))
        r=np.random.default_rng(0); n=3000; x,y,a=r.uniform(-3.5,3.5,n),r.uniform(-.7,.7,n),r.uniform(0,360,n)
        M=FFDModel(P+f'/ffd_grid_{V}.npz'); h=M.f(x,y,np.deg2rad(a))[0]; e=np.abs(h-q(x,y,a)); print('grid interp err p50 %.1e p99 %.1e max %.1e'%(*np.percentile(e,[50,99]),e.max()))
