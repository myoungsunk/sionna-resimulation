from pathlib import Path
import numpy as np,pandas as pd
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.colors import LinearSegmentedColormap
w=Path(__file__).resolve().parent;dest=w.parents[1]/'outputs/CIR_integrity8'
def csv(n):return pd.read_csv(dest/(n+'.csv'),float_precision='round_trip')
df=csv('by_drive');avg=csv('macro');runs=df.run.unique().tolist()
names=['R13   B Loop','R13   C2','R30   B Loop3','R30   B Seam055','R30   C2a','R30   C2orig','R30   C2s','R30   C2t']
methods=['C6_PRIMARY','SG000']
labels=['C6 PRIMARY','StrongGuide α=0']
ink='#152e43';grey='#52697a';line='#dbe4e8';blue='#4e5bb1';green='#00796e';gold='#ac5711';pair=[blue,green]
mpl.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'font.size':11,'text.color':ink,'axes.labelcolor':grey,'xtick.color':grey,'ytick.color':grey,'savefig.facecolor':'white'})
def fig(h,title,sub,legend=True):
 f=plt.figure(figsize=(14,h),dpi=150)
 f.text(.04,1-.56/h,title,weight='bold',fontsize=21)
 f.text(.04,1-.96/h,sub,color=grey,fontsize=12.2)
 if legend:
  elements=[Line2D([],[],c=c,marker=m,ms=7,lw=2) for m,c in zip(['s','o'],pair)]
  f.legend(elements,labels,frameon=False,ncol=2,loc='center right',bbox_to_anchor=(.97,1-.49/h),fontsize=11.6)
 return f
def done(f,n):
 f.savefig(dest/(n+'.png'),dpi=155)
 f.savefig(w/(n+'.png'),dpi=75)
 plt.close(f)
def axis(ax):
 for sp in ax.spines.values():sp.set_visible(False)
 ax.tick_params(length=0,pad=5)
 ax.set_axisbelow(True)
def get(k):
 vals=df.pivot(index='run',columns='method',values=k).loc[runs,methods].values
 return np.vstack([vals,vals.mean(0)])
def cov():
 f=fig(7.15,'95% 구간에 실제로 들어온 비율','R13·R30 실측 8개 주행  /  오른쪽 두 숫자는 C6와 StrongGuide의 포함률(%)입니다. 세로 점선은 목표 95%입니다.')
 for j,(key,label) in enumerate([('yaw','방위'),('xy','평면 위치'),('pose','위치와 방위 결합')]):
  ax=f.add_axes([.16+j*.276,.158,.168,.587]);axis(ax);ax.set_xlim(28,102);ax.set_ylim(8.55,-.62)
  ax.set_xticks([30,50,70,95]);ax.set_yticks([]);ax.grid(axis='x',c=line,lw=.75)
  ax.axvline(95,ls='--',c='#aa7224',lw=1.6)
  ax.axhline(1.5,c=line,lw=.8);ax.axhline(7.5,c='#a7b7c4',lw=1)
  ax.text(28,-1.18,label,weight='bold',fontsize=14.3)
  for x,k,c in [(111,'C6',blue),(128,'SG',green)]:ax.text(x,-1.18,k,c=c,ha='center',weight='bold',fontsize=11.7)
  for i,(a,b) in enumerate(get(key+'_cov95_pct')):
   if j==0:ax.text(24,i,(names+['8개 주행 평균'])[i],ha='right',va='center',fontsize=11.4,weight='bold' if i==8 else 'normal')
   ax.plot([a,b],[i-.075,i+.075],lw=2.5,c='#9daabc',zorder=1)
   for x,n,c,m,y in [(111,a,blue,'s',i-.075),(128,b,green,'o',i+.075)]:
    ax.scatter([n],[y],color=c,s=43,marker=m,edgecolors='white',linewidths=.65,zorder=3)
    ax.text(x,i,f'{n:.1f}',color=c,va='center',ha='center',weight='bold' if i==8 else 'normal',fontsize=11.2)
 f.text(.04,.043,'방위는 1차원 구간, 평면 위치는 2차원 타원, 결합 상태는 3차원 타원체입니다. 각 주행의 초기값 20개를 합산한 뒤 주행별로 같은 가중치를 줬습니다.',fontsize=10.8,color=grey)
 done(f,'01_coverage')
def change():
 f=fig(7.1,'방위와 횡방향의 변화가 달랐습니다','각 칸은 C6 PRIMARY → StrongGuide α=0 순입니다. 아래 다섯 지표는 모두 낮을수록 좋습니다.',False)
 for i,(color,c,text) in enumerate([('#d8f1eb',green,'개선'),('#fce7d8',gold,'악화')]):
  x=.805+i*.082
  f.add_artist(Rectangle((x,.915),.018,.031,transform=f.transFigure,color=color,lw=0))
  f.text(x+.024,.919,text,c=c,weight='bold',fontsize=11.8)
 ax=f.add_axes([.037,.115,.935,.682]);axis(ax);ax.set_xlim(-1.02,5);ax.set_ylim(8.6,-1.82);ax.set_xticks([]);ax.set_yticks([])
 cols=[('yaw_cal6_pp','방위 포함률 편차','6수준 평균 · %p'),('yaw_longest_s','방위 최장 이탈','시간 · 초'),('yaw_winkler_deg','방위 구간 점수','Winkler · °'),('lat_winkler_cm','횡방향 구간 점수','Winkler · cm'),('xy_p99_cm','평면 위치 오차','99백분위 · cm')]
 for j,(key,main,unit) in enumerate(cols):
  x=j+.5
  ax.text(x,-1.40,main,ha='center',va='center',weight='bold',fontsize=12.4)
  ax.text(x,-.90,unit,ha='center',va='center',color=grey,fontsize=10.5)
  for i,(a,b) in enumerate(get(key)):
   if j==0:ax.text(-.99,i,(names+['8개 주행 평균'])[i],va='center',weight='bold' if i==8 else 'normal',fontsize=11.8)
   fc,txt=('#dbf2ed','#005b52') if b<a else ('#fceadd','#91400c')
   ax.add_patch(Rectangle((j+.012,i-.448),.976,.896,facecolor=fc,lw=0))
   ax.text(x,i,f'{a:.2f} → {b:.2f}',fontsize=11.7,weight='bold' if i==8 else 'normal',color=txt,ha='center',va='center')
 ax.axhline(7.5,c='#99afba',lw=1)
 f.text(.04,.071,'최장 이탈은 방위 95% 구간 밖에 연속으로 머문 최장 시간의 시드 중앙값입니다. 관측 공백이 0.45초 안팎을 넘으면 구간을 나눴습니다.',c=grey,fontsize=10.5)
 f.text(.04,.032,'횡방향은 기준 방위와 직각인 차체 좌우 방향입니다. Winkler 점수는 구간 폭과 구간 밖으로 벗어난 오차 크기를 함께 반영합니다.',c=grey,fontsize=10.5)
 done(f,'02_tradeoffs')
def curves():
 f=fig(8.7,'신뢰수준별 포함률과 측정 잔차의 시간 상관','8개 주행 평균  /  위쪽 곡선은 점선에, 아래쪽 곡선은 0에 가까울수록 좋습니다.')
 cal=csv('calibration');acf=csv('acf')
 for j,(k,n) in enumerate([('yaw','방위'),('xy','평면 위치'),('pose','위치와 방위 결합')]):
  ax=f.add_axes([.074+.314*j,.553,.258,.24]);axis(ax)
  a=cal[cal.axis==k].groupby(['nominal_pct','method']).actual_pct.mean().unstack()
  ax.set_title(n,loc='left',fontweight='bold',pad=9,fontsize=14)
  ax.plot([50,100],[50,100],ls='--',c='#a2702c',lw=1.5)
  ax.set_xlim(48,101);ax.set_ylim(0,104);ax.set_xticks([50,60,70,80,90,100]);ax.set_yticks([0,25,50,75,100]);ax.grid(axis='y',c=line)
  for m,c,mark in zip(methods,pair,['s','o']):
   ax.plot(a.index,a[m],marker=mark,ms=6.1,mec='white',mew=.75,c=c,lw=2)
  if j==0:ax.set_ylabel('실제 포함률 (%)')
  ax.set_xlabel('명목 신뢰수준 (%)',labelpad=6)
 for j,(k,n) in enumerate([('r','거리 r   ·   한 시차 약 0.6초'),('s','편파 s   ·   한 시차 약 0.3초')]):
  ax=f.add_axes([.074+.468*j,.135,.414,.232]);axis(ax)
  a=acf[acf.stream==k].groupby(['lag','method']).rho_mean.mean().unstack()
  ax.set_title(n,loc='left',fontweight='bold',pad=10,fontsize=14)
  ax.set_xlim(.7,10.3);ax.set_ylim(0,.92);ax.set_xticks(range(1,11));ax.set_yticks(np.arange(5)/5);ax.grid(axis='y',c=line)
  for i,(m,c,mark) in enumerate(zip(methods,pair,['s','o'])):
   ax.plot(a.index,a[m],marker=mark,ms=6.4,mec='white',mew=.65,c=c,lw=2.35)
  if j==0:ax.set_ylabel('정규화 혁신량 자기상관')
  ax.set_xlabel('시차 (관측 횟수)',labelpad=6)
 f.text(.043,.025,'거리의 두 곡선은 거의 겹칩니다. 편파는 StrongGuide에서 시차 1의 상관이 0.817에서 0.723으로 줄었지만 시차 10에서도 0.49가 남습니다.',fontsize=10.9,c=grey)
 done(f,'03_calibration_acf')
def periods():
 f=fig(7.55,'주행 중 95% 구간을 벗어난 시점','각 줄은 한 주행입니다. 색이 진할수록 같은 시점에 기준값이 예측 구간 밖에 놓인 초기값 시드가 많습니다.',False)
 colors=LinearSegmentedColormap.from_list('risk',['#eff4f6','#b1cbd1','#63a2a3','#147774','#004a4f'])
 for j,(field,met) in enumerate([('yaw',methods[0]),('yaw',methods[1]),('xy',methods[0]),('xy',methods[1])]):
  left=.167+.196*j+(.027 if j>1 else 0)
  ax=f.add_axes([left,.18,.168,.563]);axis(ax);ax.set_xlim(0,100);ax.set_ylim(7.48,-.48)
  ax.set_xticks([0,25,50,75,100]);ax.set_yticks([])
  ax.text(50,-.83,['C6 PRIMARY','StrongGuide α=0'][j%2],ha='center',va='center',fontsize=11.65,c=pair[j%2],weight='bold')
  if j%2==0:ax.text(108,-1.44,'방위' if field=='yaw' else '평면 위치',ha='center',va='center',weight='bold',fontsize=15)
  for i,r in enumerate(runs):
   with np.load(w.parent/'coverage'/(r+'-main-1')/(met+'.npz')) as z:t=z['t'];e=z['e'];P=z['P3']
   if field=='yaw':bad=np.abs(e[:,:,2])>1.96*np.sqrt(P[:,:,2,2])
   else:bad=(np.linalg.solve(np.linalg.cholesky(P[:,:,:2,:2]),e[:,:,:2,None])[:,:,:,0]**2).sum(-1)>5.991464547107979
   assert abs(100*bad.mean()+df[(df.run==r)&(df.method==met)].iloc[0][field+'_cov95_pct']-100)<1e-7
   bins=np.minimum(((t-t[0])*150/(t[-1]-t[0])).astype(int),149)
   values=np.bincount(bins,weights=bad.mean(1),minlength=150)/np.bincount(bins,minlength=150)
   assert np.isfinite(values).all()
   im=ax.imshow(values[None]*100,aspect='auto',interpolation='nearest',extent=[0,100,i+.418,i-.418],vmin=0,vmax=100,cmap=colors)
   if j==0:ax.text(-6,i,names[i],va='center',ha='right',fontsize=11.3)
 f.text(.556,.099,'주행별 경과 시간 (%)',fontsize=11,ha='center',c=grey)
 cb=f.colorbar(im,cax=f.add_axes([.765,.925,.18,.019]),orientation='horizontal',ticks=[0,25,50,75,100])
 cb.ax.tick_params(length=0,labelsize=9);cb.outline.set_visible(False)
 f.text(.755,.93,'이탈 비율 (%)',ha='right',fontsize=10.5,c=grey)
 f.text(.04,.038,'주행마다 평가 시간을 150개 구간으로 나누고 각 구간에서 시드 20개와 평가 시점을 합쳐 이탈 비율을 계산했습니다. 주행별 실제 소요 시간은 다릅니다.',c=grey,fontsize=10.6)
 done(f,'04_timeline')
if __name__=='__main__':cov();change();curves();periods()
