from pathlib import Path
import numpy as np, pandas as pd
import matplotlib as mpl
mpl.use('Agg')
from matplotlib.patches import Rectangle, FancyBboxPatch
import matplotlib.pyplot as plt
mpl.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'savefig.facecolor':'white'})
here=Path(__file__).resolve().parent
o=here.parents[1]/'outputs'/'CIR_coverage95'
d=pd.read_csv(o/'by_drive.csv')
s=pd.read_csv(o/'summary.csv')
dr=['B','C2','r30_b_loop3','r30_b_seam055','r30_c2a','r30_c2orig','r30_c2s','r30_c2t']
df=d.pivot(index='method',columns='run',values='yaw_pct')[dr]
for x in ['R13','R30','All8']:df[x]=s.loc[s.cohort.eq(x)].set_index('method').yaw_macro_pct
rows=[
('C0_PRIMARY','C0   PRIMARY'),
('C5_PRIMARY','C5   PRIMARY'),
('C6_PRIMARY','C6   PRIMARY'),
('v5_V4_Deconv_MP_indep','v4   Deconv MP'),
('V6_ContTpl_MP','v5   ContTpl'),
('V6_ContTpl_RXBackoff','v6   ContTpl + RX'),
('V7_CFAR_Only','v7   CFAR Only'),
('SG100','        StrongGuide   α = 1'),
('SG075','        StrongGuide   α = 0.75'),
('SG050','        StrongGuide   α = 0.5'),
('SG025','        StrongGuide   α = 0.25'),
('SG000','        StrongGuide   α = 0'),
('V6_ContTpl_MP_fixed','v5   ContTpl  /  분산 고정'),
('k5_PRIMARY','        PRIMARY  /  R5 κs'),
('k5_V4_Deconv_MP_indep','v4   Deconv MP  /  R5 κs'),
('k5_V5_ContTpl_MP_selfcal','v5   ContTpl  /  R5 κs')]
labels=['B Loop','C2','B Loop3','B Seam055','C2A','C2orig','C2S','C2T','R13','R30','전체']
W=1610;H=1120
fig=plt.figure(figsize=(W/110,H/110),dpi=110)
ax=fig.add_axes([0,0,1,1]);ax.set(xlim=(0,W),ylim=(H,0));ax.axis('off')
ink='#102841';mut='#486077';teal='#007966';navy='#12466b'
def txt(x,y,text,size=11,c=ink,b=False,ha='left'):
 ax.text(x,y,text,ha=ha,va='center',color=c,fontweight='bold' if b else 'normal',fontsize=size)
def box(x,y,w,h,c,edge='none',lw=0):
 ax.add_patch(Rectangle((x,y),w,h,facecolor=c,edgecolor=edge,linewidth=lw))
txt(40,45,'EKF 방위 95% 구간의 실제 포함률',22,ink,True)
txt(40,91,'StrongGuide α = 0의 포함률은 R13에서 96.18%, R30에서 78.14%였다.',13,mut)
txt(1568,48,'R2 전체 구간     /     주행당 20개 시드     /     단위 %',11,mut,False,'right')
pal=['#f4bd9e','#f9ddbc','#fff2d4','#e6f3f5','#aee4d7','#d4dbf8']
def tint(x):return pal[np.searchsorted([65,80,90,93,97],x,side='right')]
x0=344;dx=106;gap=16
xx=np.array([x0+dx*i+gap*(int(i>=2)+int(i>=8)) for i in range(11)])
for i,(a,b,name) in enumerate([(0,1,'R13   /   2개 주행'),(2,7,'R30   /   6개 주행'),(8,10,'주행별 포함률의 평균')]):
 x1,x2=xx[a],xx[b]+dx-3
 box(x1,130,x2-x1,42,navy if i<2 else '#09675e');txt((x1+x2)/2,150,name,11,'white',True,'center')
for x,t in zip(xx,labels):txt(x+(dx-3)/2,196,t,10 if 'Seam' in t else 11,ink,True,'center')
txt(40,196,'필터 설정과 관측 기법',11,mut,True)
Y=220;dy=43
for j,(m,n) in enumerate(rows):
 if j in [3,7,12]:
  Y+=13
 if j==12:
  txt(40,Y+10,'분산 또는 κs 적용 방식을 바꾼 비교군',10.6,mut,True)
  box(x0,Y+10,xx[-1]+dx-x0-3,1.1,'#b5c7d3')
  Y+=32
 v=df.loc[m].values
 best=(m=='SG000');bold=m in ['SG000','C6_PRIMARY','k5_PRIMARY','k5_V5_ContTpl_MP_selfcal']
 box(38,Y,292,dy-3,'#ddf4ed' if best else '#edf3f6' if bold else '#f5f8fa')
 txt(48,Y+(dy-3)/2,n,10.6,teal if best else ink,bold)
 for i,(x,z) in enumerate(zip(xx,v)):
  box(x,Y,dx-3,dy-3,tint(z))
  txt(x+(dx-3)/2,Y+(dy-3)/2,f'{z:.2f}',10.9,ink,i>=8 or bold,'center')
 if best:box(37,Y-1,xx[-1]+dx-39,dy-1,'none',teal,1.7)
 Y+=dy
Y+=35
txt(40,Y,'포함률 (%)',10.3,mut,True)
for i,t in enumerate(['65 미만','65 ~ 80','80 ~ 90','90 ~ 93','93 ~ 97','97 이상']):
 x=180+i*156;box(x,Y-11,34,22,pal[i]);txt(x+45,Y,t,10.1)
txt(1568,Y,'초록색은 목표 95%에서 ±2%p 이내',10.2,teal,True,'right')
txt(40,Y+44,'기준 방위가 EKF 추정 방위 ±1.96σ에 들어온 시점의 비율이다. 오른쪽 평균은 주행 길이에 관계없이 각 주행에 같은 가중치를 줬다.',10.5,mut)
txt(40,Y+77,'분산 고정은 PRIMARY의 측정 분산을, R5 κs는 정지 스윕에서 구한 기법별 값을 썼다. 색상은 수치를 읽기 위한 구분이다.',10.5,mut)
print('last y',Y+77,'of',H)
assert Y+77<=H-15
fig.savefig(o/'coverage95.png',dpi=180)
fig.savefig(here/'preview.png',dpi=86)

