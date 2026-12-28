import numpy as np, math, sys, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from routes import *
OUT=sys.argv[1]
plt.rcParams.update({'font.family':'NanumGothic','axes.unicode_minus':False,'font.size':10})
INK,MUT,BLUE,RED,GR,TEAL='#0b0b0b','#52514e','#2a78d6','#d03b3b','#a3a29c','#00a07f'
z=np.load('map/pts.npz'); W=z['xy_m']-np.array([2.0477,.0057]); W=W[z['scans']>=2]
def base(ax,title,xl=(-2.25,10.45)):
    ax.plot(W[:,0],W[:,1],'.',ms=1.2,color='#8a8984',zorder=1)
    ax.set_xlim(*xl); ax.set_ylim(-1.32,1.28); ax.set_aspect('equal')
    ax.set_title(title,loc='left',fontsize=11,color=INK,fontweight='bold')
    ax.set_xlabel('x (m), P001 기준',color=MUT,fontsize=9); ax.set_ylabel('y (m)',color=MUT,fontsize=9)
    ax.set_xticks(range(-2,11)); ax.set_yticks([-1,-.4,0,.4,1]); ax.tick_params(colors=MUT,labelsize=8.5,length=2)
    for s in ax.spines.values(): s.set_color('#d9d8d3')
    ax.plot(*ANCHOR,'^',ms=9,color=INK,zorder=6,mec='white'); 
def traps(ax,diag=False,farend=False):
    for i,(n,(x,y)) in enumerate(TURN_BAD.items()):
        ax.add_patch(plt.Circle((x,y),.5,fc=RED,alpha=.10,ec=RED,lw=.8,zorder=2)); ax.plot(x,y,'x',color=RED,ms=8,mew=2.2,zorder=7)
    if farend: ax.plot(5.5,.24,'x',color=RED,ms=8,mew=2.2,zorder=7)
    if diag:
        for n,(x,y) in DIAG.items():
            if n!='d3': ax.plot(x,y,'s',color='white',mec=RED,ms=5.5,mew=1.4,zorder=7)
def path(ax,pts,c,lw,ls='-',arrow=True,z=4):
    p=np.array(pts); ax.plot(p[:,0],p[:,1],ls,color=c,lw=lw,zorder=z,solid_joinstyle='round')
    if arrow:
        for a,b in zip(p,p[1:]):
            d=b-a; m=a+.56*d; u=d/np.hypot(*d)*.02
            ax.annotate('',m+u,m-u,arrowprops=dict(arrowstyle='-|>',color=c,lw=0,mutation_scale=17),zorder=z+1)
def num(ax,x,y,s,dx,dy): ax.text(x+dx,y+dy,s,ha='center',va='center',fontsize=9,color=INK,zorder=9,bbox=dict(boxstyle='round,pad=.18',fc='white',ec='none',alpha=.85))
H=[plt.Line2D([],[],color=BLUE,lw=2.4,label='새 궤적'),plt.Line2D([],[],color=GR,lw=1.6,ls='--',label='기존 궤적'),
   plt.Line2D([],[],marker='x',color=RED,ls='',mew=2.2,ms=8,label='함정 자리 (원: 회전 금지 0.5 m)'),
   plt.Line2D([],[],marker='s',color='white',mec=RED,ls='',ms=6,label='대각선에서 끌린 자리'),
   plt.Line2D([],[],marker='^',color=INK,ls='',ms=8,label='앵커'),plt.Line2D([],[],marker='o',color=INK,ls='',ms=6,label='P001')]
def fin(f,n,h):
    f.legend(handles=h,loc='lower center',ncol=len(h),frameon=False,fontsize=9); f.savefig(f'{OUT}/{n}',dpi=170,facecolor='white'); plt.close(f)
# Loop
def far(a,labels=True):
    a.axvspan(4.4,5.85,ymin=0,ymax=1,color='#eda100',alpha=.13,lw=0,zorder=.5)
    a.axvspan(9.2,10.45,color='#a3a29c',alpha=.25,lw=0,zorder=.5)
    a.plot([0,XR],[-1.22,-1.22],color=MUT,lw=2.2,zorder=3); a.plot([XR,6.96],[-1.22,-1.22],color=MUT,lw=2.2,ls=(0,(1,1)),zorder=3)
    a.text(3.2,-1.13,'C6 보정 station (P001~P022)',ha='center',va='bottom',fontsize=8.5,color=MUT) if 0 else None
    for x,t in ((XR,'P022'),(6.96,'P024')): a.plot(x,0,'|',color=INK,ms=9,mew=1.6,zorder=6); num(a,x,0,t,.33,0)
    a.text(5.12,1.14,'대각선이 자주 걸린 구간',ha='center',va='center',fontsize=8.5,color=INK); a.text(9.8,0,'커튼 앞 1 m',ha='center',va='center',fontsize=8.5,color=MUT,rotation=90)
HX=[plt.Line2D([],[],color=MUT,lw=2.2,label='C6 보정이 있는 범위')]
f,ax=plt.subplots(2,1,figsize=(13,7.0)); f.subplots_adjust(.045,.085,.99,.955,hspace=.22)
for a,k,cw in ((ax[0],'LF',True),(ax[1],'LR',False)):
    base(a,f'{R[k]["name"]}: '+('시계' if cw else '반시계')+f' 방향 {LAPS}바퀴'); traps(a); far(a)
    path(a,LOOP_OLD[1:6],GR,1.6,'--',False,3); path(a,[(0,0),(XL,0)],BLUE,1.4,arrow=False); path(a,R[k]['pts'][1:],BLUE,2.4)
    a.plot(0,0,'o',color=INK,ms=6,zorder=8); num(a,0,0,'P001',-.32,0)
    for i,(x,y) in enumerate(R[k]['pts'][1:-1]): a.plot(x,y,'o',color=BLUE,mec='white',ms=8,zorder=8); num(a,x,y,str(i+1),*((.17,.0) if x<2 and y==0 else (-.17,0) if x<2 else (0,-.17) if y<0 else (-.17,.0) if x<6 else (0,.17) if y>0 else (0,-.17)))
    num(a,3.0,.25,'(3.0, 0.25)',-.42,-.13); num(a,5.3,-.4,'(5.3, -0.4)',0,-.22); num(a,5.8,.4,'(5.8, 0.4)',0,.24)
fin(f,'fig1_loop.png',[H[0],H[1],H[2]]+HX+[H[4],H[5]])
f,ax=plt.subplots(2,1,figsize=(13,7.0)); f.subplots_adjust(.045,.085,.99,.955,hspace=.22)
for a,k in ((ax[0],'ZF'),(ax[1],'ZR')):
    c=CIRC if k=='ZF' else RC; j=7 if k=='ZF' else 6
    base(a,R[k]['name']+f': 지그재그로 나갔다가 옆으로 옮긴 지그재그로 돌아오기, {CIRCS}회'); traps(a,True,False); far(a)
    path(a,ZIG_OLD,GR,1.4,'--',False,3); path(a,[(0,0),(.7,0)],BLUE,1.4,arrow=False)
    path(a,c[:j+1],BLUE,2.4); path(a,c[j:],TEAL,2.4)
    a.plot(0,0,'o',color=INK,ms=6,zorder=8); num(a,0,0,'P001',-.32,0)
    for i,(x,y) in enumerate(c[:-1]): a.plot(x,y,'o',color=BLUE if i<=j else TEAL,mec='white',ms=8,zorder=8); num(a,x,y,str(i+1),*((-.2,.0) if y==0 else (0,.17) if y>0 else (0,-.17)))
HZ=[plt.Line2D([],[],color=BLUE,lw=2.4,label='나가는 길'),plt.Line2D([],[],color=TEAL,lw=2.4,label='돌아오는 길'),H[1],plt.Line2D([],[],marker='x',color=RED,ls='',mew=2.2,ms=8,label='함정 (회전 금지 0.5 m)'),H[3]]+HX+[H[4]]
fin(f,'fig2_zigzag.png',HZ)
# Experiment B
P={'P1 (Near)':(3.97,0),'P2 (Far)':(.97,0)}
f=plt.figure(figsize=(10,6.6)); a=f.add_axes([.07,.47,.915,.47]); base(a,'실험 B 측정 위치: 타일 가운데에서 제자리 회전',(-.6,6.4)); traps(a,True)
for k in range(-1,11): a.axvline(.07+.6*k,color='#c9a46a',lw=.8,zorder=1.5)
for y in (-.83,-.23,.37): a.axhline(y,color='#c9a46a',lw=.8,zorder=1.5)
for n,(x,y) in P.items():
    a.add_patch(plt.Circle((x,y),.188,fc=BLUE,alpha=.25,ec=BLUE,lw=1.4,zorder=5)); a.plot(x,y,'o',color=BLUE,mec='white',ms=8,zorder=8)
    num(a,x,y,f'{n}: 앵커에서 {math.hypot(x-ANCHOR[0],y-ANCHOR[1]):.2f} m',.0,.62)
a.plot(0,0,'o',color=INK,ms=6,zorder=8); num(a,0,0,'P001',-.25,-.02)
T=[('T01',(-45,0,22.5)),('T02',(90,45,22.5)),('T03',(45,0,-22.5)),('T04',(0,45,67.5))]
for i,(n,h) in enumerate(T):
    b=f.add_axes([.075+i*.235,.10,.20,.29]); b.set_aspect('equal'); b.set_xlim(-.62,1.38); b.set_ylim(-1.0,1.25); b.axis('off')
    b.set_title(f'{n}: '+('좌회전' if h[1]>h[0] else '우회전')+' 두 번',fontsize=10,color=INK)
    b.plot([-.3,1.1],[0,0],color='#d9d8d3',lw=1)
    for j,(q,l) in enumerate(zip(h,'ABC')):
        r=math.radians(q); u=np.array([math.cos(r),math.sin(r)])
        b.annotate('',u*.86,(0,0),arrowprops=dict(arrowstyle='-|>',color=BLUE,lw=2 if j<2 else 2.2,ls='-' if j<2 else (0,(3,2)),mutation_scale=13))
        b.text(*(u*1.08),f'{l} {q:g}°',ha='center' if abs(q)>80 else 'left',va='center',fontsize=9,color=INK)
    b.plot(0,0,'o',color=BLUE,ms=7)
f.text(.075,.055,'A, B는 예측에 쓰는 자세(실선), C는 예측 대상(점선). 0°는 복도 +x 방향. 파란 원은 뒤 캐스터가 도는 자리(반경 0.188 m, 표준 모델 값).',fontsize=9,color=MUT)
f.legend(handles=[plt.Line2D([],[],color='#c9a46a',lw=1,label='타일 틈')]+[H[2],H[3],H[4]],loc='lower center',ncol=4,frameon=False,fontsize=9)
f.savefig(f'{OUT}/fig3_expB.png',dpi=170,facecolor='white')
