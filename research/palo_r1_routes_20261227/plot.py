# 경로 기하는 PALO-policy-kit make_routes.py의 build()를 그대로 옮긴 것. dev.csv와 대조함.
import csv,math,numpy as np,matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
fm.fontManager.addfont('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc')
plt.rcParams.update({'font.family':'WenQuanYi Zen Hei','axes.unicode_minus':False})
DT=.05;AX=3.3109063368029705
def spec(i):
    g=np.random.default_rng(11000+i);side=1 if (i//3)%2==0 else -1;hand=1 if i%2==0 else -1
    rho=[.32,1.24,2.24][i%3]+g.uniform(-.14,.14)
    return side,hand,rho,g.uniform(.024,.032),g.uniform(-.055,.055),g.uniform(5.5,6.1),g.uniform(.16,.23)
def build(i,f):
    side,hand,rho,v,y,fast,a=spec(i);x=AX+side*rho;face=-side;yaw=0 if face==1 else 180
    if f in('A','Z'):x=AX+side*(1.73+rho*.22)
    if f in('Z','D'):y-=hand*a;yaw+=face*hand*45
    M=[]
    def pause(s):M.append(np.zeros((round(s/DT),2)))
    def step(d=0,turn=0,w=6):
        t=max(abs(d)/v,abs(turn)/w);m=10;n=max(2*m+1,math.ceil(t/DT)+m);r=np.arange(n)+.5
        p=np.minimum(np.minimum(r,n-r)/m,1.);M.append(np.outer(p/p.sum(),[d,np.deg2rad(turn)]))
    pause(3.)
    if f=='A':step(3.55)
    elif f=='D':step(2*a*2**.5)
    elif f[0]=='P':
        w=fast if f[-1]=='F' else 1.5
        for q in(hand,-hand):
            for j,an in enumerate([45,45,-45,-45]):
                step(turn=an*q,w=w);pause(.5)
                if j==(0 if f.startswith('P45') else 1):pause(12.)
            pause(3.)
    elif f=='S':
        for an in(60,-60,-60,60):step(.255*np.pi/3,an*face*hand,w=fast)
    elif f=='Z':
        for j in range(6):
            step(2*a*2**.5)
            if j<5:step(turn=-90*(-1)**j*face*hand,w=fast)
    pause(3.)
    ds,dp=np.concatenate([np.zeros((1,2))]+M).T;psi=np.deg2rad(yaw)+np.cumsum(dp)
    return np.arange(len(ds))/20,x+np.cumsum(ds*np.cos(psi-dp/2)),y+np.cumsum(ds*np.sin(psi-dp/2)),psi,ds
FA=('A','D','P0F','P45F','P0S','P45S','S','Z');R={(i,f):build(i,f) for i in range(6) for f in FA}
worst=0;n=0
for r in csv.DictReader(open('dev.csv')):
    t,x,y,p,ds=R[int(r['block']),r['family']]
    worst=max(worst,*[abs(u-float(r[k])) for u,k in((t[-1],'seconds'),(ds.sum(),'distance_m'),(x.min(),'xmin'),(x.max(),'xmax'),(abs(y).max(),'max_abs_y'))]);n+=1
print('rows',n,'max diff',worst); assert n==48 and worst<1e-9
INK,SUB='#191919','#666666';C={'A':'#9a9a9a','Z':'#257de0','S':'#f47230','D':'#00b894'}
fig=plt.figure(figsize=(16,10.6),facecolor='white')
gs=fig.add_gridspec(2,2,width_ratios=[1.28,1],left=.05,right=.975,top=.845,bottom=.07,wspace=.13,hspace=.36)
ax=fig.add_subplot(gs[:,0]);H=.86
for i in range(6):
    o=-i*H;ax.axhspan(o-.36,o+.36,color='#f5f5f5',lw=0,zorder=0)
    for f in'AZSD':
        _,x,y,_,_=R[i,f];ax.plot(x-AX,y+o,color=C[f],lw=2.2,zorder=2+'AZSD'.index(f),solid_capstyle='round')
        k=np.flatnonzero(np.hypot(np.diff(x),np.diff(y))>1e-6);e=k[-1];s=max(k[0],e-12)
        ax.annotate('',(x[e+1]-AX,y[e+1]+o),(x[s]-AX,y[s]+o),arrowprops=dict(arrowstyle='-|>',color=C[f],lw=1.5,mutation_scale=15),zorder=7)
    _,x,y,_,_=R[i,'P0F'];ax.plot(x[0]-AX,y[0]+o,'D',ms=9,color=INK,mec='white',mew=1.5,zorder=9)
ax.axvline(0,color=SUB,ls=(0,(4,3)),lw=1.2,zorder=1);ax.text(0,.43,'앵커 x 위치',ha='center',va='bottom',color=SUB,fontsize=12,bbox=dict(fc='white',ec='none',pad=2))
ax.set(xlim=(-2.55,2.55),ylim=(-5*H-.42,.62),yticks=[-i*H for i in range(6)],yticklabels=[f'블록 {i}' for i in range(6)],xlabel='앵커 기준 복도 방향 x (m)');ax.set_aspect('equal')
hd=[plt.Line2D([],[],color=C[f],lw=3,label=l) for f,l in(('A','A 직진'),('Z','Z 지그재그'),('S','S 곡선'),('D','D 대각선 직진'))]+[plt.Line2D([],[],marker='D',ls='',ms=9,color=INK,label='P 4종 (제자리 회전)')]
ax.legend(handles=hd,loc='upper center',bbox_to_anchor=(.5,-.055),ncol=5,frameon=False,fontsize=12,columnspacing=1.3,handlelength=1.5)
ax.set_title('위에서 본 48경로: 6블록 × 8종',loc='left',fontsize=15,color=INK,pad=10)
for k,(sf,tt) in enumerate((('F','빠른 제자리 회전 (P0F, P45F)'),('S','느린 제자리 회전 1.5°/s (P0S, P45S)'))):
    b=fig.add_subplot(gs[k,1])
    for f,c,l in(('P0','#257de0','P0: ±90°에서 12초 정지'),('P45','#f47230','P45: ±45°에서 12초 정지')):
        t,_,_,p,_=R[0,f+sf];b.plot(t,np.rad2deg(p-p[0]),color=c,lw=2.2,label=l)
    b.set(yticks=[-90,-45,0,45,90],ylim=(-105,140),xlabel='시간 (s)',ylabel='시작 방향 대비 heading (°)',xlim=(0,t[-1]))
    b.grid(axis='y',color='#e4e4e4',lw=1);b.set_title(tt,loc='left',fontsize=15,color=INK,pad=10)
    b.legend(loc='upper right',frameon=False,fontsize=12)
for q in fig.axes:
    q.tick_params(colors=SUB,labelsize=12,length=0);q.xaxis.label.set(color=SUB,size=12);q.yaxis.label.set(color=SUB,size=12)
    for s in q.spines.values():s.set_visible(False)
fig.text(.05,.945,'R1 시뮬레이션에 쓴 개발용 48경로',fontsize=21,color=INK)
fig.text(.05,.908,'왼쪽 화살표는 진행 방향. 제자리 회전은 위치가 같아서 오른쪽에 heading으로 표시 (블록 0 예시). PALO-policy-kit의 경로 계획 기준.',fontsize=12.5,color=SUB)
fig.savefig('/mnt/project-files/palo_r1_routes_20261227/R1_48routes.png',dpi=130)
