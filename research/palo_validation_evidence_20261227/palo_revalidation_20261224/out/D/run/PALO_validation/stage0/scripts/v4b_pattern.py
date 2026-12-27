"""How far does the closed form (local eta, psi0 from LoS pattern) predict the actual LoS pattern?"""
from lib import *
d,G=load(); th=np.deg2rad(PG); c2=(profile(G['s'],d.dx,d.dy)*np.exp(-2j*th)).mean(1)*2; eta=abs(c2); p0=-np.angle(c2)/2; q=profile(G['Hs_g'],d.dx,d.dy); b=profile(G['ds_dpsi'],d.dx,d.dy); ang=np.arange(0,360,.5); W_=[Wper(PG,np.rad2deg(d.psi)+a) for a in ang]
Jq=np.stack([(w*q).sum(1)**2/d.R for w in W_],1); Jb=np.stack([(w*b).sum(1)**2/d.R for w in W_],1); rows=[]
for r in ROUTES:
    i=(d.route==r).to_numpy(); a=eta[i]**2/d.R[i]; m=np.sum(a*np.exp(4j*(d.psi[i]-p0[i])))/a.sum(); N=i.sum(); pred=2*a.sum()/N*(1-np.real(m*np.exp(4j*np.deg2rad(ang)))); g=(45-np.degrees(np.angle(m))/4)%90
    for n,J in (('q',Jq),('hpsi',Jb)):
        y=J[i].mean(0); loc=[]
        for k in range(4):
            c=(g+90*k); s=np.abs((ang-c+180)%360-180)<=22; loc.append(round(((ang[s][y[s].argmax()]-c+180)%360-180),1))
        rows.append(dict(route=r,J=n,formula=round(g,2),shift_of_4_local_max=loc,peak_pred=pred.max(),peaks=[round(y[int((g+90*k+l)*2)%720],2) for k,l in enumerate(loc)],rms_rel=np.sqrt(np.mean((y-pred)**2))/pred.mean(),**{f'{c:g}':f'{pred[int((c%360)*2)]:.2f}/{y[int((c%360)*2)]:.2f}' for c in (0,22.5,-22.5,45)}))
z=pd.DataFrame(rows); z.to_csv(OUT/'v4b_pattern.csv',index=False); print(z.to_string())
