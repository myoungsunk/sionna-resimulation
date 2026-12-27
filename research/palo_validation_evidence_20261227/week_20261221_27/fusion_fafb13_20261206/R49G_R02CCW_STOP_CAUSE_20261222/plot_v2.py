import json,glob,math,sys,numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
fm.fontManager.addfont('/mnt/c/Windows/Fonts/malgun.ttf'); plt.rcParams['font.family']='Malgun Gothic'; plt.rcParams['axes.unicode_minus']=False
B=sys.argv[1]; SCALE=0.96756   # robot.odom_scale as recorded in the runs' capture.json
steps=json.load(open(B+'/steps.json'))
def plan(st):
    x=y=0.;h=0.;P=[(0,0)]
    for s in st:
        if 'turn_deg' in s: h+=math.radians(s['turn_deg'])
        else:
            d=s.get('line_m',s.get('drive_m')); x+=d*math.cos(h); y+=d*math.sin(h); P.append((x,y))
    return np.array(P)
def actual(tag):
    base=glob.glob(B+'/'+tag+'/*/F6_execute_E1/collection/capture/')[0]
    o=[json.loads(l) for l in open(base+'rf_odom.jsonl')]
    t0=[json.loads(l) for l in open(base+'route_progress.jsonl')]
    t0=[r['phase_started_mono'] for r in t0 if r['phase']=='MOTION'][0]
    o=[r for r in o if r['source_mono']>=t0-0.05]
    x0,y0,h0=o[0]['corrected_odom']   # route origin = pose at departure (as odom_delta(origin, .) in the kit)
    c,s_=math.cos(h0),math.sin(h0)
    p=np.array([r['corrected_odom'][:2] for r in o])-[x0,y0]
    a=np.c_[c*p[:,0]+s_*p[:,1],-s_*p[:,0]+c*p[:,1]]*SCALE
    hd=np.degrees([(r['corrected_odom'][2]-h0+math.pi)%(2*math.pi)-math.pi for r in o])
    d=np.r_[0,np.cumsum(np.hypot(*np.diff(a,axis=0).T))]
    print(tag,'origin heading deg %.2f'%math.degrees(h0),'end rel [%.3f %.3f %.1f]'%(a[-1,0],a[-1,1],hd[-1]))
    return a,d
def xtrack(a,P):
    out=[]
    for p in a:
        best=None
        for u,v in zip(P[:-1],P[1:]):
            w=v-u;L=np.dot(w,w)
            if L<1e-9: continue
            t=min(1,max(0,np.dot(p-u,w)/L)); q=u+t*w; e=p-q; dist=np.hypot(*e)
            sgn=np.sign(w[0]*e[1]-w[1]*e[0]) or 1
            if best is None or dist<abs(best): best=sgn*dist
        out.append(best*100)
    return np.array(out)
INK='#191919';SUB='#666666';C1='#257de0';C2='#f47230';GR='#b8b8b8'
fig,ax=plt.subplots(2,2,figsize=(13,8.2),gridspec_kw=dict(height_ratios=[1,1.15]))
res={}
for j,(name,tt,rt,note) in enumerate([('02번 시계 방향','ct','c','반복 주행 완주'),('02번 반시계 방향','t','r','반복 주행 도중 정지')]):
    P=plan(steps[tt]); a=ax[0,j]; b=ax[1,j]
    a.plot(P[:,0],P[:,1],color=GR,lw=5,solid_capstyle='round',label='희망 (계획 경로)',zorder=1)
    for tag,c,lab in [(tt,C1,'현실: 기준 주행'),(rt,C2,'현실: 반복 주행')]:
        xy,d=actual(tag); e=xtrack(xy[::3],P); res[tag]=(np.abs(e).max(),)
        a.plot(xy[:,0],xy[:,1],color=c,lw=1.6,label=lab,zorder=3)
        b.plot(d[::3],e,color=c,lw=2,label=lab)
        if tag=='r':
            a.plot(*xy[-1],marker='X',ms=11,color=C2,mec='white',mew=1.5,zorder=5); a.annotate('정지 지점',xy[-1],xytext=(-62,10),textcoords='offset points',color=INK,fontsize=10)
            b.plot(d[-1],e[-1],marker='X',ms=11,color=C2,mec='white',mew=1.5,zorder=5); b.annotate('정지',(d[-1],e[-1]),xytext=(8,-4),textcoords='offset points',color=INK,fontsize=10)
    a.plot(0,0,marker='o',ms=8,color=INK,zorder=6); a.annotate('출발',(0,0),xytext=(-8,-18),textcoords='offset points',color=INK,fontsize=10)
    a.set_aspect('equal'); a.set_ylim(-0.75,0.75); a.set_title(f'{name}: 궤적 ({note})',loc='left',color=INK,fontsize=12,fontweight='bold')
    a.set_xlabel('앞쪽 거리 (m)',color=SUB); a.set_ylabel('옆쪽 거리 (m)',color=SUB)
    for y in (5,-5): b.axhline(y,color=SUB,lw=1,ls=(0,(4,3)))
    b.annotate('정지 한계 ±5 cm',(0.2,5),xytext=(0,4),textcoords='offset points',color=SUB,fontsize=9)
    b.axhline(0,color=GR,lw=1); b.set_ylim(-9,9)
    b.set_title(f'{name}: 계획 경로에서 옆으로 벗어난 거리',loc='left',color=INK,fontsize=12,fontweight='bold')
    b.set_xlabel('달린 거리 (m)',color=SUB); b.set_ylabel('벗어난 거리 (cm, +는 왼쪽)',color=SUB)
    for q in (a,b):
        q.grid(color='#e6e6e6',lw=.8); q.set_axisbelow(True); q.tick_params(colors=SUB)
        for s in q.spines.values(): s.set_color('#d0d0d0')
        for s in ('top','right'): q.spines[s].set_visible(False)
    a.legend(loc='upper right',frameon=False,fontsize=9,ncol=3); b.legend(loc='lower left',frameon=False,fontsize=9,ncol=2)
fig.suptitle('12-22 주행: 희망(계획) 대 현실(LiDAR로 보정한 위치)',x=0.01,ha='left',color=INK,fontsize=14,fontweight='bold')
fig.text(0.01,0.005,'위 그림은 실제 비율이라 cm 단위 차이가 거의 안 보입니다. 아래 그림이 그 차이를 확대한 것입니다. 현실 = 주행 기록의 보정 위치(rf_odom corrected_odom × 0.96756). 좌표는 각 주행의 출발 자세 기준(출발 방향 = 0°).',color=SUB,fontsize=9)
fig.tight_layout(rect=(0,0.025,1,0.96)); fig.savefig(sys.argv[2],dpi=130,facecolor='white')
for k,v in res.items(): print(k,'max |xtrack| cm %.1f'%v[0])
