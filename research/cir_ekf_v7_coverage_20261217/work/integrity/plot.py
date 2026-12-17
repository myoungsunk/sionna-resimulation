from pathlib import Path
import csv
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter
out=Path(__file__).resolve().parents[2]/'outputs'
with (out/'integrity_calibration.csv').open(encoding='utf-8-sig') as f:
    rows={(r['run'],r['method']): r for r in csv.DictReader(f)}
q=[50,68.27,80,90,95,99]
navy,grey,teal,blue='#182e43','#51687a','#00766d','#4c5dba'
mpl.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'font.size':11,'text.color':navy,'axes.labelcolor':grey,'xtick.color':grey,'ytick.color':grey})
fig=plt.figure(figsize=(11.7,5.95),dpi=150,facecolor='white')
fig.text(.055,.916,'방위 구간의 신뢰수준과 실제 포함률',fontsize=20,weight='bold')
fig.text(.056,.85,'R13 실측   /   각 주행에서 초기값 20개를 반복한 결과',fontsize=11,color=grey)
v=[Line2D([],[],color=blue,marker='s',lw=2.1,ms=5.5),Line2D([],[],color=teal,marker='o',lw=2.4,ms=6),Line2D([],[],color='#8799a9',linestyle='--',lw=1.6)]
fig.legend(v,['C6 PRIMARY','StrongGuide α=0','목표와 일치'],ncol=3,frameon=False,loc='upper right',bbox_to_anchor=(.965,.911),handlelength=1.9,columnspacing=1.55,fontsize=10.6)
for i,(run,name) in enumerate([('B','B Loop'),('C2','C2 지그재그')]):
    left=.09+.474*i
    ax=fig.add_axes([left,.216,.377,.508])
    ax.set_xlim(48,101)
    ax.set_ylim(15,104)
    ax.set_title(name,loc='left',fontsize=14,weight='bold',pad=13)
    ax.set_axisbelow(True)
    ax.grid(axis='y',color='#e0e7ed',linewidth=.85)
    for sp in ax.spines.values(): sp.set_visible(False)
    ax.tick_params(length=0,pad=5)
    ax.set_xticks([50,60,70,80,90,100]);ax.set_yticks([20,40,60,80,100])
    ax.xaxis.set_major_formatter(PercentFormatter(xmax=100,decimals=0))
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=100,decimals=0))
    ax.plot([48,101],[48,101],c='#8799a9',ls='--',lw=1.6)
    for method,col,marker in [('Real_C6',blue,'s'),('Real_SG0',teal,'o')]:
        a=rows[(run,method)]
        y=[float(a[f'yaw_cov_{t:g}_pct']) for t in q]
        ax.plot(q,y,c=col,marker=marker,lw=2.3,ms=6.2,mec='white',mew=.8)
        if method=='Real_SG0':
            for j,(xoff,yoff) in [(0,(5,11)),(4,(-22,7))]:
                ax.annotate(f'{y[j]:.2f}%',(q[j],y[j]),xytext=(xoff,yoff),textcoords='offset points',color=col,weight='bold',ha='left' if j==0 else 'right',fontsize=10.5,arrowprops=dict(arrowstyle='-',color=col,lw=0.9,shrinkB=4) if j==4 else None,bbox=dict(facecolor='white',edgecolor='none',pad=0.6))
    ax.set_xlabel('명목 신뢰수준',labelpad=7)
    if i==0: ax.set_ylabel('실제 포함률',labelpad=9)
fig.text(.056,.038,'점선 아래에서는 기준 방위가 예상보다 자주 구간을 벗어납니다.    ·    숫자는 StrongGuide의 50%와 95% 구간에서 측정한 포함률입니다.',fontsize=10.2,color=grey)
fig.savefig(out/'integrity_calibration.png')
fig.savefig(Path(__file__).parent/'preview.png',dpi=85)

