from pathlib import Path
import os
v=Path(__file__).resolve().parent;out=v/'run';w=v.parent
os.environ['MPLCONFIGDIR']=str(w/'mpl')
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
import pandas as pd,numpy as np
fm.fontManager.addfont('C:/Windows/Fonts/malgun.ttf')
mpl.rcParams.update({'font.family':['Malgun Gothic','DejaVu Sans'],'axes.unicode_minus':False,'font.size':11})
df=pd.read_csv(out/'07_B_C2_comparison.csv').query("basis=='R2' and variance_regime=='matched_rss'")
seed=pd.concat([pd.read_csv(f) for f in [out/'02_b_ekf_v4_per_seed.csv',w.parent/'outputs/cir_v4_out/02_c2_ekf_v4_per_seed.csv']]).query("basis=='R2' and model=='M5' and arm=='H2' and variance_regime=='matched_rss'")
ms=df[df.run=='B'].method.tolist()
ink='#132B42';blue='#13756F';purple='#6560A8';red='#B35530';muted='#526779'
fig=plt.figure(figsize=(13.5,8.15),facecolor='#FFFFFF')
fig.text(.045,.936,'B Loop와 C2 Zigzag의 EKF 오차',fontsize=21,fontweight='bold',color=ink)
fig.text(.047,.889,'R13 부분 주행   /   R2 · H2 · M5   /   matched_rss   /   20개 초기화 시드',color=muted,fontsize=11)
fig.text(.955,.894,'점과 숫자   중앙값      선   25–75 백분위',ha='right',color=muted,fontsize=10)
for row,run in enumerate(['B','C2']):
 sub=df[df.run==run].set_index('method')
 bottom=.54-.417*row
 fig.text(.047,bottom+.288,('B  ·  Loop' if run=='B' else 'C2  ·  Zigzag'),fontsize=15,color=ink,fontweight='bold')
 for col,(key,unit,skey,places) in enumerate([('head_deg','방위 RMSE (°)','head_rmse_deg',3),('xy_cm','위치 RMSE (cm)','xy_rmse_cm',2)]):
  ax=fig.add_axes([.225+.392*col,bottom,.335,.27])
  base=sub.at['PRIMARY',key];best=sub[key].idxmin()
  vals=np.stack([seed[(seed.run==run)&(seed.method==m)][skey].values for m in ms])
  assert vals.shape==(6,20)
  qs=np.percentile(vals,[25,50,75],axis=1)
  np.testing.assert_allclose(qs[1],sub.loc[ms,key],atol=1e-9)
  lo=min(qs.flatten());hi=max(qs.flatten());rng=max(hi-lo,0.1)
  left=max(0,lo-.12*rng);right=hi+.32*rng
  ax.set(xlim=(left,right),ylim=(5.6,-.6))
  ax.set_title(unit,loc='left',fontsize=12,color=ink,pad=8,fontweight='bold')
  ax.axvline(base,ls='--',color='#8C9DAE',lw=1.1,zorder=1)
  ax.set_axisbelow(True);ax.grid(axis='x',color='#E6ECF0',lw=.8)
  for sp in ax.spines.values():sp.set_visible(False)
  ax.set_yticks(range(6),ms if not col else ['']*6)
  ax.tick_params(axis='y',length=0,labelsize=11,pad=14,colors=ink)
  ax.tick_params(axis='x',length=0,labelsize=9,pad=5,colors=muted)
  ax.xaxis.set_major_locator(mpl.ticker.MaxNLocator(5,steps=[1,2,2.5,5,10]))
  for i,m in enumerate(ms):
   a,y,b=qs[:,i]
   c=ink if m=='PRIMARY' else (blue if y<base else red)
   if m==best:ax.axhspan(i-.44,i+.44,color='#EAF6F3',zorder=-1)
   ax.plot([a,b],[i,i],color=c,alpha=.68,lw=3,solid_capstyle='round')
   ax.plot(y,i,'o',color=c,ms=7,mec='white',mew=.75)
   ax.text(b+.04*rng,i,f'{y:.{places}f}',color=c,ha='left',va='center',fontsize=10.5,fontweight='bold' if m in ('PRIMARY',best) else 'normal')
fig.text(.047,.046,'점선은 각 주행의 PRIMARY 중앙값입니다. 녹색은 오차 감소, 갈색은 증가를 뜻하며 배경색은 각 지표의 최솟값을 표시합니다.',fontsize=10,color=muted)
fig.text(.953,.046,'그래프마다 가로축 범위가 다릅니다.',ha='right',fontsize=10,color=muted)
fig.savefig(out/'B_C2_EKF.png',dpi=160)
fig.savefig(v/'preview.png',dpi=80)

