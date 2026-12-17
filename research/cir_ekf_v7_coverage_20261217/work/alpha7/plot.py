from results import *
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.colors import to_rgb
from matplotlib.patches import Rectangle
mpl.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'font.size':12,'figure.facecolor':'white','axes.edgecolor':'#bac9d3','axes.labelcolor':'#394f61','xtick.color':'#394f61','ytick.color':'#394f61','text.color':'#122e43','axes.titleweight':'bold','axes.titlesize':14})
navy='#122e43';sub='#486274';blue='#315BAA';teal='#00816D';rose='#B84522';gray='#65798B';gridc='#DBE5ED';gold='#B15A00'
r5=csv(dest/'R5_summary.csv').set_index('method')
cl=csv(dest/'delay.csv').query("run=='R5'").sort_values('alpha')
q=csv(dest/'EKF_summary.csv').query("group=='All8'").set_index(['regime','method'])
df=csv(dest/'EKF_by_run.csv').set_index(['regime','method','run'])
labs=['R13   B Loop','R13   C2','R30   B Loop3','R30   B Seam055','R30   C2A','R30   C2orig','R30   C2S','R30   C2T']
x=np.arange(5);xt=['0','0.25','0.50','0.75','1']
def savefig(fig,what):
 fig.savefig(dest/(what+'.png'),dpi=147,facecolor='white')
 fig.savefig(p/(what+'.png'),dpi=80,facecolor='white')
 plt.close(fig)
def headline(f,tag,h,subt):
 f.text(.036,.957,tag,color=teal,fontsize=11,weight='bold')
 f.text(.036,.899,h,fontsize=21,weight='bold')
 f.text(.036,.854,subt,fontsize=12,color=sub)
def frame(ax,title,yl,ticks,zero=False):
 ax.set_title(title,loc='left',pad=14)
 for s in ax.spines.values():s.set_visible(False)
 ax.set_ylim(*yl);ax.set_yticks(ticks)
 ax.set_xlim(-.24,4.24);ax.set_xticks(x,xt)
 ax.grid(axis='y',color=gridc,lw=.9,zorder=0)
 if zero:ax.axhline(0,color=navy,lw=1.15,zorder=1)
 ax.tick_params(axis='both',length=0,pad=7,labelsize=11)
def line(ax,y,c,marker='o',dashed=False):
 ax.plot(x,y,marker=marker,markersize=7,color=c,lw=2.35,ls='--' if dashed else '-',zorder=3,markeredgecolor='white',markeredgewidth=.7)
def mark(ax,i,y,label,c,dy=10,dx=0):
 ax.annotate(label,(i,y),xytext=(dx,dy),textcoords='offset points',va='center',ha='center',fontsize=11,weight='bold',color=c,zorder=5,bbox=dict(pad=.15,fc='white',ec='none',alpha=.87))
def pct(z):return ('%+.2f'%z)+'%'
fig,axes=plt.subplots(2,2,figsize=(13.3,9.15))
fig.subplots_adjust(top=.75,bottom=.12,left=.086,right=.95,wspace=.22,hspace=.52)
headline(fig,'CIR   /   α 보정 실험      01','포트 간 지연 차이는 α = 0.5에서, 8개 주행 평균 오차는 α = 0에서 최소','가로축은 시차 보정 계수 α입니다. α = 0은 시차 보정을 끈 조건이고 α = 1은 기존 v7 설정입니다.')
ax=axes[0,0];frame(ax,'R5  |  포트 간 지연 차이 RMS  (탭)',(.312,.47),[.32,.36,.40,.44])
y=cl.tauDiff_rms_after_clock_taps.values;line(ax,y,teal)
for i,b in enumerate(y):mark(ax,i,b,'%.4f'%b,teal,17 if i==1 else 13)
ax.text(.03,.93,'전력 차이 2 dB 미만 등 조건을 충족한 4,733건',transform=ax.transAxes,fontsize=10.3,color=sub)
ax=axes[0,1];frame(ax,'R5  |  스테이션별 교차 검증 잔차 RMS',(.238,.272),[.24,.25,.26,.27])
ax.axhline(r5.at['PRIMARY','all'],ls=':',lw=1.65,c=gray)
ax.text(.06,.09,'PRIMARY   0.2457',color=gray,transform=ax.transAxes,fontsize=11,weight='bold')
for j,(cc,mk) in enumerate([(teal,'o'),(blue,'s')]):
 y=[r5.at[names(u)[j],'all'] for u in seq];line(ax,y,cc,mk,j==1)
 mn=int(np.argmin(y));mark(ax,mn,y[mn],'%.4f'%y[mn],cc,14 if j==0 else -13)
ax.legend(handles=[Line2D([0],[0],color=teal,marker='o',lw=2,label='StrongGuide'),Line2D([0],[0],color=blue,marker='s',lw=2,ls='--',label='StrongGuide + RX')],loc='upper right',frameon=False,fontsize=10.5,ncol=2,handlelength=1.5,columnspacing=1.2,borderaxespad=.2)
for j,k in enumerate(['H','P']):
 ax=axes[1,j]
 frame(ax,['8개 주행  |  방위 RMSE 감소율  (%)','8개 주행  |  위치 RMSE 감소율  (%)'][j],[(-9.3,7.2),(-1.5,2.5)][j],[[-8,-4,0,4],[-1,0,1,2]][j],True)
 for g,cc,mk in [('C6_matched',teal,'o'),('C7_fixed',blue,'s')]:
  y=[q.at[(g,names(u)[0]),k+'_gain_pct_vs_PRIMARY'] for u in seq];line(ax,y,cc,mk,cc==blue)
  for i in ([0,2,4] if cc==teal else [0,4]):
   mark(ax,i,y[i],pct(y[i]),cc,19 if cc==teal and i==4 else (14 if cc==teal else -14))
 if j==0:ax.legend(handles=[Line2D([0],[0],color=teal,marker='o',lw=2,label='기법별 분산'),Line2D([0],[0],color=blue,marker='s',lw=2,ls='--',label='PRIMARY 분산 고정')],loc='lower left',frameon=False,fontsize=10.5,borderaxespad=.35)
fig.text(.04,.025,'아래 두 그래프는 RX 혼합을 끈 StrongGuide 결과입니다. 주행별 20시드 중앙값으로 구한 PRIMARY 대비 감소율을 평균했습니다. 양수면 개선입니다.',fontsize=10.9,color=sub)
savefig(fig,'01_alpha')
def matrix(regime,i,fname):
 family_name=['StrongGuide','StrongGuide + RX'][i]
 cond=['기법별 분산','PRIMARY 분산 고정'][regime=='C7_fixed']
 fig=plt.figure(figsize=(14,8.1))
 headline(fig,'CIR   /   α 보정 실험      02',family_name+'의 주행별 RMSE 감소율  ·  '+cond,'C6 PRIMARY 대비 변화입니다. 색이 짙을수록 변화가 큽니다. 기준 열은 PRIMARY의 RMSE입니다.')
 ax=fig.add_axes([.026,.109,.956,.70]);ax.set_xlim(0,14.85);ax.set_ylim(10.5,0);ax.axis('off')
 def txt(x,y,s,sz=12,c=navy,b=False,ha='center'):
  ax.text(x,y,s,fontsize=sz,ha=ha,va='center',weight='bold' if b else 'normal',color=c)
 for j,k in enumerate(['H','P']):
  start=1.92+6.54*j
  txt(start+.02,.29,['방위   ·   기준 단위 °','위치   ·   기준 단위 cm'][j],14,navy,True,'left')
  txt(start+.43,1.03,'기준',11,gray,True)
  for z,t in enumerate(xt):txt(start+1.52+1.046*z,1.03,'α '+t,11,navy,True)
  for row,run in enumerate(routes+['All8']):
   yc=1.93+row*.937
   if j==0:txt(.08,yc,(labs+['8개 평균'])[row],11.5,navy,True,'left')
   key=['head_rmse_med_deg','xy_rmse_med_cm'][j]
   b=df.at[(regime,'PRIMARY',run),key] if row<8 else q.at[(regime,'PRIMARY'),['heading_deg','position_cm'][j]]
   txt(start+.43,yc,'%.2f'%b,11.4,sub,row==8)
   for z,u in enumerate(seq):
    met=names(u)[i];col=k+'_gain_pct_vs_PRIMARY'
    val=df.at[(regime,met,run),col] if row<8 else q.at[(regime,met),col]
    tone=teal if val>=0 else rose;v=min(abs(val)/19,1)**.7
    bg=np.array(to_rgb('#f4f7fa'))*(1-v)+np.array(to_rgb(tone))*v
    xc=start+1.52+1.046*z
    ax.add_patch(Rectangle((xc-.512,yc-.449),1.024,.898,fc=bg,lw=0))
    txt(xc,yc,('%+.2f'%val),11.1,'white' if v>.7 else navy,row==8 or abs(val)>8)
 for yy in [1.43,3.33,8.95]:ax.axhline(yy,color=navy if yy!=3.33 else '#9fb4c3',lw=1)
 fig.text(.034,.044,'+  오차 감소 (%)',color=teal,weight='bold',fontsize=12)
 fig.text(.21,.044,'-  오차 증가 (%)',color=rose,weight='bold',fontsize=12)
 fig.text(.44,.044,'주행별 20시드 중앙값을 사용했습니다. 마지막 행은 주행별 감소율의 평균입니다.',color=sub,fontsize=11)
 savefig(fig,fname)
for i,j in enumerate([0,1]):
 for l,z in enumerate(['C6_matched','C7_fixed']):matrix(z,j,f'0{2+i*2+l}_{"SG" if i==0 else "RX"}_{z[3:]}')

