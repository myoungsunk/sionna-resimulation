from pathlib import Path
from matplotlib import use
use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Rectangle,Circle,FancyBboxPatch
import matplotlib.colors as cc
import numpy as np,pandas as pd,json
a=Path(__file__).resolve().parent
out=a.parents[1]/'outputs/CIR_v5_analysis'
r=pd.read_csv(out/'r5_summary.csv').query('model=="M5"').set_index('method')
e=pd.read_csv(out/'ekf_summary.csv')
p=pd.read_csv(out/'paired_seeds.csv')
methods=r.index.tolist(); assert methods[0]=="PRIMARY" and methods[-1].startswith('V5_Hyb')
names=['PRIMARY','V4 MP','ContTpl','ResMP 0.8 P','ResMP 0.8 S','ResMP 1.2 S','Hybrid']
navy='#112E43';slate='#496274';muted='#637A88';line='#dce5ea';paper='#ffffff';light='#f4f7fa'
good='#007968';bad='#be4828';gold='#e68850';blue='#2451A3';mint='#078774';coral='#d76542'
W=1400
def init(h):
 global fig,ax,H
 H=h;fig=plt.figure(figsize=(W/100,h/100),dpi=100,facecolor=paper)
 ax=fig.add_axes((0,0,1,1),xlim=(0,W),ylim=(H,0));ax.axis('off')
def txt(x,y,s,size=19,col=navy,bold=False,align='left',en=False):
 if not en:s=s.replace('−','-')
 name=('segoeuib' if bold else 'segoeui') if en else ('malgunbd' if bold else 'malgun')
 fp=FontProperties(fname='C:/Windows/Fonts/'+name+'.ttf',size=size*.72)
 return ax.text(x,y,s,ha=align,va='center',color=col,fontproperties=fp)
def rect(x,y,w,h,c,rad=0):
 if w<0:x+=w;w=-w
 obj=Rectangle((x,y),w,h,facecolor=c,edgecolor='none') if not rad else FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0,rounding_size='+str(rad),facecolor=c,edgecolor='none')
 ax.add_patch(obj)
def ln(x,y,xe,ye,c=line,l=1):
 ax.plot([x,xe],[y,ye],lw=l*.72,color=c,solid_capstyle='butt',zorder=1)
def dot(x,y,c,rad=6):ax.add_patch(Circle((x,y),rad,color=c,zorder=3,lw=0))
def blend(c,n):return (1-n)*np.ones(3)+n*np.array(cc.to_rgb(c))
def tc(g):return good if g>=0 else bad
def pos(g):return ('+' if g>=0 else '−')+f'{abs(g):.1f}%'
def title(label,title,sub):
 rect(40,30,6,22,blue)
 txt(60,39,label,18,blue,True,en=True)
 txt(40,90,title,36,navy,True)
 txt(41,139,sub,20,slate)
def legend(x,y):
 for dx,c,n in [(0,mint,'개선 +'),(111,coral,'악화 −')]:
  dot(x+dx,y,c,6);txt(x+dx+14,y,n,18,slate,True)
def end(name):
 fig.savefig(out/name,dpi=158,facecolor=paper,metadata={'Title':name,'Author':'CIR v5 | Offline analysis'})
 plt.close(fig)
def r5():
 init(756)
 title('01    /    R5      STATION SWEEP     ·     M5','R5에서 ContTpl의 예측 오차가 세 구간 모두 가장 작았습니다','스테이션 26곳을 하나씩 제외한 s 예측 오차의 RMS  ·  895개 자세에 같은 가중치 적용')
 legend(1168,40)
 txt(43,196,'관측 기법',19,slate,True)
 txt(294,196,'전체 RMS',19,slate,True,'center')
 txt(568,196,'전체 오차 감소율',19,slate,True,'center')
 txt(825,196,'개선한 곳',19,slate,True,'center')
 for x,t in zip([968,1127,1285],['근거리','중거리','원거리']):
  txt(x,196,t,19,slate,True,'center')
 rect(36,223,1328,57,navy,6)
 for x,s in zip([54,294,569,825,968,1127,1285],['PRIMARY',f'{r.iloc[0].all_rms:.4f}','기준값','—']+[f'{r.iloc[0][k]:.4f}' for k in ['near','mid','far']]):
  txt(x,250,s,21,'white',True,'left' if x==54 else 'center',x!=569)
 for i in range(1,7):
  row=r.iloc[i];y=316+(i-1)*61;g=row.gain_pct_all_rms
  if i==2:rect(36,y-27,855,54,'#e8f6f2',4)
  txt(53,y,names[i],23,navy,True,en=True)
  txt(294,y,f'{row.all_rms:.4f}',23,navy,i==2,'center',True)
  w=14*g
  ln(530,y-30,530,y+31,'#a3b4bc',1.35)
  rect(530,y-9,w,18,mint if g>0 else coral,2)
  txt(530+w+(10 if g>0 else -10),y,pos(g),21,tc(g),True,'left' if g>0 else 'right',True)
  txt(825,y,str(int(row.wins_26))+' / 26',21,slate,i==2,'center',True)
  for x,k in zip([968,1127,1285],['near','mid','far']):
   v=row['gain_pct_'+k]
   rect(x-74,y-27,148,54,blend(tc(v),.055+abs(v)*.011),4)
   txt(x,y,pos(v),22,tc(v),True,'center',True)
  if i!=6:ln(37,y+30,890,y+30)
 ln(38,664,1362,664)
 txt(42,689,'근거리 |dx| < 0.8 m  (215개)      중거리 0.8 ≤ |dx| < 2.0 m  (288개)      원거리 |dx| ≥ 2.0 m  (392개)',18,slate)
 txt(42,725,'감소율은 PRIMARY 대비 변화입니다.  P는 기존 보정, S는 벤치 자가보정입니다.  ResMP의 숫자는 최소 경로 간격(탭)입니다.',17,muted)
 end('01_R5_LOSO.png')
def ekf():
 init(822)
 title('02    /    EKF      R2     ·     M5     ·     C6','두 경로에서 방위·위치 오차가 모두 줄어든 기법은 Hybrid였습니다','전체 구간 RMSE의 20시드 중앙값  ·  막대는 C6 PRIMARY 대비 감소율  ·  네 열에 같은 척도 적용')
 legend(1168,40)
 centers=[360,643,928,1211]
 for x,t in [(501,'B  /  Loop'),(1070,'C2  /  Zigzag')]:
  rect(x-274,174,548,42,'#eaf1fa',5)
  txt(x,194,t,22,blue,True,'center',True)
 for x,n in zip(centers,['방위 (°)','위치 (cm)']*2):txt(x,242,n,20,navy,True,'center')
 txt(46,242,'관측 기법',19,slate,True)
 q=e.query('regime=="C6_matched" and basis=="R2" and segment=="full" and model=="M5"').set_index(['run','method'])
 rect(36,265,1328,51,navy,6)
 txt(51,290,'PRIMARY',22,'white',True,en=True)
 for i,m in enumerate(methods):
  y=353+(i-1)*65
  if i:
   if i==6:rect(36,y-30,1328,60,'#e9f6f3',6)
   txt(51,y-2,names[i],22,navy,True,en=True)
   if i<6:ln(41,y+32,1356,y+32)
  for col,x in enumerate(centers):
   row=q.loc[('B' if col<2 else 'C2',m)]
   k=['head_rmse_med_deg','xy_rmse_med_cm'][col%2]
   val=row[k];g=row['gain_pct_'+k]
   if i==0:
    txt(x,290,f'{val:.3f}',23,'white',True,'center',True);continue
   txt(x-14,y-11,f'{val:.3f}',22,navy,False,'right',True)
   txt(x+12,y-11,pos(g),21,tc(g),True,'left',True)
   ln(x-111,y+15,x+111,y+15,'#cfdce3',1)
   ln(x,y+6,x,y+24,'#8599a6',1.4)
   rect(x,y+9,g*5.5,12,mint if g>0 else coral,1)
 for x in [215,784]:ln(x,320,x,705,'#ccdbe1',1.2)
 ln(39,727,1361,727)
 txt(42,754,'표시한 수치는 RMSE입니다.  감소율(%) = 100 × (1 − 기법별 중앙값 / PRIMARY 중앙값).  양수일수록 오차가 작습니다.',18,slate)
 txt(42,790,'P는 기존 보정, S는 벤치 자가보정입니다.  B는 2,316건, C2는 1,375건을 평가했습니다.  각 경로에서 초기값만 바꿨습니다.',17,muted)
 end('02_C6_EKF.png')
def tail():
 init(698)
 title('03    /    HYBRID      R2     ·     M5     ·     C6','B에서는 20개 시드 모두 마지막 60초의 방위 오차가 커졌습니다','각 막대는 같은 초기값에서 계산한 방위 RMSE 차이(°)입니다.  PRIMARY에서 Hybrid를 뺀 값이 양수면 개선입니다.')
 for i,run in enumerate(['B','C2']):
  t=p[(p.run==run)&(p.basis=='R2')&(p.model=='M5')&(p.regime=='C6_matched')&(p.method==methods[6])].sort_values('seed')
  x=79+i*666
  rect(x-42,173,644,54,'#edf3f9',5)
  txt(x+10,198,['B  /  Loop','C2  /  Zigzag'][i],24,blue,True,en=True)
  for j,(color,name) in enumerate([(navy,'전체 구간'),('#8170c3','마지막 60초')]):
   x0=x+232+j*176
   rect(x0,192,14,14,color,2)
   txt(x0+23,198,name,18,slate,True)
  zero=385;unit=86
  for tick in [1,0,-1,-2]:
   y=zero-tick*unit
   txt(x-8,y,('+' if tick>0 else '')+str(tick)+'°',17,muted,False,'right',True)
   ln(x+3,y,x+595,y,'#8a9eab' if tick==0 else line,1.5 if tick==0 else 1)
  for idx,g in enumerate(t.itertuples()):
   xp=x+18+idx*29.55
   for j,val in enumerate([g.drop_head_rmse_deg,g.drop_last60_rmse_deg]):
    rect(xp-10+j*11,zero,9,-val*unit,navy if j==0 else '#8170c3',0)
   txt(xp,614,str(g.seed),15,muted,False,'center',True)
  txt(x+299,657,'초기화 시드 번호',18,slate,True,'center')
 end('03_Hybrid_last60.png')
if __name__=='__main__':r5();ekf();tail()

