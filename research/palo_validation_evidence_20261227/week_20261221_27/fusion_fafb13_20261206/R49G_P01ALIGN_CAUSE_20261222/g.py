import numpy as np,sys
for p in sys.argv[1:]:
    z=np.load(p); print(p.split('/')[-1])
    for i in range(0,10,3):
        n=int(z['lengths'][i]); r=z['ranges'][i][:n].astype(float)
        a=np.degrees(z['angle_min'][i]+z['angle_inc'][i]*np.arange(n)); a=(a+180)%360-180
        m=(r>8)&(r<50)
        print('  scan',i,' '.join('%.1f:%.2f(x%.2f)'%(x,y,y*np.cos(np.radians(x))) for x,y in zip(a[m],r[m])))
