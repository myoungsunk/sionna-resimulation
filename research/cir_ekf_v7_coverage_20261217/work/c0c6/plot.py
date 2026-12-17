from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Patch
import pandas as pd,numpy as np
here=Path(__file__).resolve().parent;out=here.parents[1]/'outputs/CIR_C0_C6'
read=lambda name:pd.read_csv(out/(name+'.csv'),float_precision='round_trip')
S=read('summary');D=read('by_drive'); axes=['yaw','xy','pose'];labels=['방위','평면 위치','위치·방위 결합']
names=['R13  B Loop','R13  C2','R30  B Loop3','R30  B Seam055','R30  C2a','R30  C2orig','R30  C2s','R30  C2t']
navy='#142f45';grey='#516878';teal='#08796e';blue='#4157a5';muted='#d6dff1';rust='#aa4916';rule='#dbe6e9'
mpl.rcParams.update({'font.family':'Malgun Gothic','font.size':11,'text.color':navy,'axes.labelcolor':grey,'axes.unicode_minus':False})
def start(h,title,sub):
 fig=plt.figure(figsize=(13.65,h),facecolor='white')
 fig.text(.04,1-.53/h,title,fontsize=21.5,weight='bold')
 fig.text(.04,1-.93/h,sub,fontsize=12.2,color=grey)
 return fig
def end(fig,name):
 fig.savefig(out/(name+'.png'),dpi=165,facecolor='white')
 fig.savefig(here/(name+'.png'),dpi=80,facecolor='white')
 plt.close(fig)
def summary():
 f=start(6.23,'C6의 95% 포함률 상승에 무엇이 기여했나','R13·R30 8개 주행 평균   /   각 막대는 C0에서 C6로 바꾸며 오른 포함률을 100%로 놓고 나눈 결과입니다.')
 ax=f.add_axes([.04,.24,.92,.455]);ax.set_xlim(-24,139);ax.set_ylim(2.5,-.78);ax.axis('off')
 cols=[teal,blue,muted]
 descriptions=['추정 오차 변화','구간 폭·면적·부피 변화','영역의 모양·방향 변화']
 f.legend(handles=[Patch(color=c,label=n) for c,n in zip(cols,descriptions)],ncol=3,loc='upper left',bbox_to_anchor=(.031,.82),fontsize=11.7,frameon=False,handlelength=1.55,columnspacing=2.8)
 ax.text(138,-.56,'상승 폭',ha='right',weight='bold',color=grey,fontsize=11.5)
 for i,k in enumerate(axes):
  s=S.query("cohort=='All8' and axis==@k").iloc[0]
  ax.text(-24,i-.065,labels[i],va='center',weight='bold',fontsize=13.3)
  ax.text(-24,i+.25,f'{s.e0_P0_pct:.2f} → {s.e6_P6_pct:.2f}%',va='center',fontsize=10.6,color=grey)
  xx=0
  for h,(c,var) in enumerate(zip(cols,['error','size','shape'])):
   val=s[var+'_share_pct'];delta=s[var+'_pp']
   if val<1e-10:continue
   ax.barh(i,val,left=xx,height=.57,color=c,edgecolor='white',lw=.8)
   if h<2:ax.text(xx+.5*val,i,f'{val:.1f}%',ha='center',va='center',color='white',fontsize=13.1,weight='bold')
   else: ax.text(102,i,f'{val:.1f}%',ha='left',va='center',color=blue,fontsize=11.8,weight='bold')
   xx+=val
  assert abs(xx-100)<1e-7
  ax.text(138,i,f'+{s.total_pp:.2f}%p',ha='right',va='center',fontsize=13,weight='bold')
 f.text(.04,.133,'공분산을 C0와 C6로 각각 고정했을 때의 포함률 차이를 평균해 추정 오차의 몫을 구했습니다. 남은 몫은 영역 크기와 모양·방향으로 나눴습니다.',fontsize=11.15,color=grey)
 f.text(.04,.068,'방위는 구간 폭, 평면 위치는 타원 면적, 위치·방위 결합은 타원체 부피를 비교했습니다. 공분산 변화의 몫은 파란색 두 부분의 합입니다.',fontsize=11.15,color=grey)
 end(f,'01_breakdown')
def fixed():
 f=start(7.75,'같은 공분산에서 C6 오차로 바꾸면 포함률이 얼마나 달라지나?','수치는 C6와 C0의 95% 포함률 차이(%p)입니다. 양수는 C6 오차를 적용했을 때 더 많이 포함됐다는 뜻입니다.')
 ax=f.add_axes([.036,.159,.932,.663]);ax.set_xlim(-1.87,9.36);ax.set_ylim(8.62,-1.98);ax.axis('off')
 ax.axhline(1.5,color='#a0b1bc',lw=1);ax.axhline(7.5,color='#6d8393',lw=1)
 for i,n in enumerate(names+['8개 주행 평균']):
  ax.text(-1.82,i,n,fontsize=12.2,weight='bold' if i==8 else 'normal',va='center')
 for j,k in enumerate(axes):
  L=j*3.16
  ax.text(L+1.5,-1.61,labels[j],fontsize=14,ha='center',va='center',weight='bold')
  tt=['C0 고정','C6 고정','두 값 평균']
  tab=pd.concat([D[D.axis==k],S[(S.cohort=='All8')&(S.axis==k)]])
  for c,key in enumerate(['error_P0_pp','error_P6_pp','error_pp']):
   x=L+c
   ax.text(x+.5,-.937,tt[c],va='center',ha='center',weight='bold' if c==2 else 'normal',fontsize=11.35,c=grey)
   for i,val in enumerate(tab[key]):
    positive=val>0
    ink='#015e55' if positive else '#983e0b'
    bg=mpl.colors.to_rgb('#089585' if positive else '#e37023')
    rate=min(1.,abs(val)/20)**.72
    shade=1-(1-np.array(bg))*(.055+.27*rate)
    ax.add_patch(Rectangle((x+.013,i-.447),.974,.894,fc=shade,ec='none'))
    ax.text(x+.5,i,f'{val:+.2f}',va='center',ha='center',fontsize=12,weight='bold' if c==2 or i==8 else 'normal',color=ink)
 f.text(.04,.084,'각 시점과 시드의 공분산을 짝지어 비교했습니다. 고정한 공분산에 따라 부호가 달라지는 주행은 어느 한 조건만 보면 해석이 바뀔 수 있습니다.',c=grey,fontsize=11.1)
 f.text(.04,.037,'양수는 청록색, 음수는 주황색입니다. 포함률이 높아져도 원래 목표인 95%에 더 가까워졌는지는 별도로 확인해야 합니다.',c=grey,fontsize=11.1)
 end(f,'02_fixed')
if __name__=='__main__':summary();fixed()
