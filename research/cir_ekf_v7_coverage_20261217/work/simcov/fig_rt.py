from pathlib import Path
import numpy as np,pandas as pd
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
import matplotlib.ticker as mt
here=Path(__file__).resolve().parent
o=here.parents[1]/'outputs/SIM_coverage95'
d=pd.read_csv(o/'by_drive.csv').set_index(['method','run'])
s=pd.read_csv(o/'summary.csv').set_index('method')
g=pd.read_csv(o/'by_quarter.csv')
ink='#102940';mut='#496176';grid='#dbe5ed';green='#007a70';blue='#2263a8';gold='#bc5117';c4='#525785'
mpl.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'font.size':11,'text.color':ink,'axes.labelcolor':mut,'xtick.color':mut,'ytick.color':mut,'savefig.facecolor':'white'})
fig=plt.figure(figsize=(13.7,9.25),dpi=105)
fig.text(.052,.937,'같은 주행에서 RF를 바꾸면 방위 95% 구간은 얼마나 맞을까?',fontsize=22,weight='bold')
fig.text(.052,.893,'실측 StrongGuide의 두 주행 평균은 96.18%였다. F6에서는 C2가 98.43%였지만 B Loop가 78.61%로 낮아졌다.',fontsize=12.7,color=mut)
names=['실측   C6 PRIMARY','실측   StrongGuide','F6   실측 보정표 유지','F6   Full · 정지 스윕 보정','F6   Native LoS','F6   StrongGuide']
ms=['Real_C6','Real_SG0','RT_as_is','RT_Full_C6','RT_LoS_C6','RT_SG0']
a=fig.add_axes([.232,.525,.587,.296])
a.set_xlim(49,104);a.set_ylim(5.6,-.6)
a.axvline(95,ls=(0,(3,3)),lw=1.5,c='#91511e')
a.text(95,-.94,'목표 95%',ha='center',va='center',fontsize=10.3,c='#9a4e0d',weight='bold')
a.text(114.7,-.94,'두 주행 평균',ha='right',va='center',fontsize=11,color=mut)
a.axhline(1.5,lw=1,c=grid,xmin=0,xmax=1)
a.grid(axis='x',lw=.6,color=grid);a.set_axisbelow(True)
for i,m in enumerate(ms):
 b=d.at[(m,'B'),'yaw_pct'];c=d.at[(m,'C2'),'yaw_pct']
 if m in ['RT_SG0','Real_SG0']:a.axhspan(i-.44,i+.44,facecolor='#edf6f6',zorder=-2)
 a.plot([b,c],[i,i],color='#a3b5c4',lw=2.0,zorder=1)
 for val,col,direction,mark in [(b,blue,-1 if b<c else 1,'o'),(c,green,1 if b<c else -1,'D')]:
  a.scatter([val],[i],s=59,color=col,marker=mark,zorder=3,edgecolor='white',lw=.8)
  a.text(val+direction*.85,i,f'{val:.2f}',ha='left' if direction>0 else 'right',va='center',color=col,fontsize=10.4,weight='bold',bbox=dict(facecolor='#edf6f6' if m in ['RT_SG0','Real_SG0'] else 'white',edgecolor='none',pad=.4))
 a.text(114.7,i,f"{s.at[m,'yaw_pct']:.2f}%",va='center',ha='right',weight='bold',fontsize=12.4)
a.set_yticks(range(len(names)),labels=names);a.set_xticks(np.arange(50,101,10));a.xaxis.set_major_formatter(mt.PercentFormatter(decimals=0))
a.tick_params(axis='both',length=0,pad=8);a.tick_params(axis='y',colors=ink)
for x in a.spines.values():x.set_visible(False)
a.legend(handles=[Line2D([],[],ls='',marker='o',color=blue,label='B Loop',ms=8),Line2D([],[],ls='',marker='D',color=green,label='C2',ms=7)],loc='upper left',bbox_to_anchor=(-.02,1.22),ncol=2,frameon=False,handletextpad=.1,columnspacing=1.4)
fig.text(.052,.418,'B Loop 시간대별 방위 포함률',fontsize=16,weight='bold')
fig.text(.948,.418,'마지막 1/4 구간의 평균      실측 93.38%    ·    F6 34.98%',fontsize=11.4,weight='bold',color=ink,ha='right')
a=fig.add_axes([.097,.164,.849,.222])
for i in [1,2,3]:a.axvline(713.406*i/4,c=grid,lw=1)
a.axvspan(713.406*.75,713.406,color='#fff2e5',zorder=-2)
a.axhline(95,color='#795031',ls=(0,(3,3)),lw=1.15)
for m,col,lab in [('Real_SG0',blue,'실측 StrongGuide'),('RT_SG0',gold,'F6 StrongGuide')]:
 f=np.load(here/'B-rt-1'/(m+'.npz'))
 t=f['t']-f['t'][0]
 hits=(np.abs(f['e'][:,:,2])<=1.96*np.sqrt(f['P3'][:,:,2,2]))
 assert hits.sum()==d.at[(m,'B'),'yaw_hits']
 a.plot(t,100*pd.Series(hits.mean(axis=1)).rolling(65,center=True,min_periods=1).mean(),color=col,lw=2.3,label=lab)
a.set(xlim=(0,t[-1]),ylim=(-3,106),xticks=np.arange(0,711,100),yticks=[0,25,50,75,95])
a.yaxis.set_major_formatter(mt.PercentFormatter(decimals=0))
a.tick_params(length=0,pad=7)
a.grid(axis='y',lw=.6,color=grid);a.set_axisbelow(True)
for sp in a.spines.values():sp.set_visible(False)
a.legend(loc='lower left',ncol=2,frameon=False,fontsize=10.5)
a.set_xlabel('평가 시작 후 경과 시간 (초)',labelpad=6)
fig.text(.052,.057,'위 그래프는 주행별 20개 시드의 전체 시점을 집계했다. 아래 곡선은 65개 평가 시점의 이동평균이며, 마지막 구간 수치는 원자료로 계산했다.',fontsize=10.25,color=mut)
fig.text(.052,.027,'F6는 같은 주행에 전파 시뮬레이션을 적용했다. StrongGuide는 두 조건 모두 시각 보정을 끄고 F6에서는 시뮬레이션 펄스를 썼다.',fontsize=10.25,color=mut)
fig.savefig(o/'F6_coverage.png',dpi=179);fig.savefig(here/'preview.png',dpi=87)

