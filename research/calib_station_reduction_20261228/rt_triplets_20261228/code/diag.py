"""Static comparison (after the drive result): held-out s RMSE and station coefficients, measured vs RT, per triplet."""
from rt_triplets import *
M=Data(); D=rtdata(0,0.); a=lambda c:np.hypot(c[1],c[2]); ph=lambda c:np.rad2deg(np.arctan2(c[2],c[1])/2)
cm=calibrate(range(22),M)['mC']; cr=calibrate(range(22),D)['mC']
for i in range(22): print(f'{KNOT[i]:6.2f} amp meas {a(cm[i]):.2f} rt {a(cr[i]):.2f} | c0 {cm[i][0]:+.2f} {cr[i][0]:+.2f} | psi0 {ph(cm[i]):6.1f} {ph(cr[i]):6.1f}')
B0=basis(np.arange(0,180,5.)); R=[]
for s in T:
    x=calibrate(s,M); y=calibrate(s,D); e=[np.array([sum(np.interp(KNOT[j],KNOT[list(s)],np.array(c)[list(s),q])*B0[:,q]-c[j][q]*B0[:,q] for q in range(3)) for j in range(22) if j not in s]) for c in (cm,cr)]
    far=[j for j in range(22) if j not in s]; f=[np.sqrt(np.mean(k**2)) for k in e]
    out=[np.sqrt(np.mean(k[[abs(KNOT[j])>abs(KNOT[s[2]])+.1 for j in far]]**2)) if s[2]<21 else np.nan for k in e]; R.append((round((KNOT[s[2]]-KNOT[s[0]])/2,1),heldout(x,s,M),heldout(y,s,D),*f,*out))
print(pd.DataFrame(R,columns=['d','static_meas','static_rt','interp_meas','interp_rt','outside_meas','outside_rt']).round(3).to_string(index=False))
