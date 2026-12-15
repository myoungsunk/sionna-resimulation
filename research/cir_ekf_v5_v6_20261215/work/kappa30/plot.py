from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.lines import Line2D

out=Path("outputs/R30_kappa_s")
here=Path(__file__).resolve().parent
mpl.rcParams.update({"font.family":"Malgun Gothic","axes.unicode_minus":False,
                      "figure.facecolor":"white","font.size":12,"axes.spines.top":False,
                      "axes.spines.right":False,"axes.spines.left":False,"axes.spines.bottom":False,
                      "axes.labelpad":9,"xtick.major.size":0,"ytick.major.size":0})
ink="#102941"; sub="#465D71"; gray="#A4B4C4"; rule="#DBE4ED"; pos="#00786D"; neg="#BE4824"; blue="#2461AF"
ct="V5_ContTpl_MP_selfcal"
names=["B Loop3","B Seam055","C2A","C2orig","C2S","C2T"]
runs=['r30_b_loop3','r30_b_seam055','r30_c2a','r30_c2orig','r30_c2s','r30_c2t']
d=pd.read_csv(out/"01_drive_comparisons.csv")
d=d.query("basis=='R2' and model=='M5' and method==@ct").set_index("run").loc[runs]
def text(f,x,y,t,size=12,color=ink,bold=False,ha="left"):
    return f.text(x,y,t,fontsize=size,fontweight="bold" if bold else "normal",color=color,ha=ha,va="center")
def hair(f,y):
    f.add_artist(Line2D([.04,.96],[y,y],transform=f.transFigure,color=rule,lw=1))
def key(f,x,y,c,s):
    f.add_artist(Rectangle((x,y-.006),.018,.012,fc=c,transform=f.transFigure))
    text(f,x+.024,y,s,11.7,sub)
fig=plt.figure(figsize=(13,8.2))
text(fig,.04,.942,"R30  |  기존 C6 PRIMARY 대비 ContTpl의 주행별 개선율",21,ink,True)
text(fig,.04,.885,"0%는 기존 PRIMARY와 동률입니다. 오른쪽으로 갈수록 오차가 작습니다.",13,sub)
key(fig,.04,.821,gray,"기존 ContTpl  ($κ_s$ = 7.309)")
key(fig,.33,.821,pos,"R5 적용 후  ($κ_s$ = 14.022)  ·  개선")
key(fig,.66,.821,neg,"R5 적용 후  ($κ_s$ = 14.022)  ·  악화")
hair(fig,.78)
for j,(metric,unit,title) in enumerate([('head','deg','방위 RMSE 개선율 (%)'),('xy','cm','위치 RMSE 개선율 (%)')]):
    x0=.144+.427*j
    ax=fig.add_axes([x0,.157,.396,.54])
    text(fig,x0+.198,.738,title,14,ink,True,"center")
    old=100*(1-d[f'same_old_{metric}_{unit}']/d[f'old_PRIMARY_{metric}_{unit}'])
    new=d[f'{metric}_gain_pct_vs_old_PRIMARY']
    ax.set_xlim(-27.6,18.7); ax.set_ylim(5.55,-.55)
    ax.set_xticks([-20,-10,0,10],['-20','-10','0','+10'])
    ax.tick_params(axis="x",labelsize=10.8,pad=6,labelcolor=sub)
    ax.set_yticks([])
    for i in range(6):
        if j==0:
            ax.text(-.042,i,names[i],transform=ax.get_yaxis_transform(),va='center',ha='right',
                    fontsize=12.6,color=ink,fontweight='bold' if i==0 else 'normal')
        ax.axhline(i+.5,lw=.7,color=rule,zorder=-2)
    ax.axhspan(-.5,.5,color="#F1F5FA",zorder=-5)
    for v in [-20,-10,0,10]:
        ax.axvline(v,lw=1.12 if v==0 else .7,color="#6C8296" if v==0 else rule,zorder=-1)
    for i,(a,b) in enumerate(zip(old,new)):
        for y,v,fore,bar,bold in [(i-.164,a,sub,gray,False),(i+.164,b,pos if b>0 else neg,pos if b>0 else neg,True)]:
            ax.barh(y,v,height=.20,color=bar)
            ax.text(v+np.sign(v)*.55,y,f'{v:+.1f}',ha='left' if v>=0 else 'right',va="center",
                    fontsize=11.6 if bold else 10.3,fontweight="bold" if bold else "normal",color=fore)
    print(metric,'old/new mean gains',old.mean(),new.mean())
hair(fig,.091)
text(fig,.04,.046,"R2 · M5   |   각 주행의 초기값 20개에서 구한 RMSE 중앙값을 비교했습니다. 기존 C6 PRIMARY의 $κ_s$는 7.309입니다.",11.4,sub)
fig.savefig(out/"07_ContTpl_R30.png",dpi=150)
plt.close(fig)

z=np.load(here/"r30_b_loop3__R2_M5-1/times.npz")
t=z['t']/60
s=pd.read_csv(out/"03_C6_summary.csv").query("basis=='R2' and model=='M5' and run=='r30_b_loop3'").set_index(['method','arm'])
fig=plt.figure(figsize=(13,8.6))
text(fig,.04,.944,"B Loop3  |  주행 중 누적 RMSE",21,ink,True)
text(fig,.04,.89,"각 시점까지 쌓인 오차로 시드별 RMSE를 구한 뒤 20개 시드의 중앙값을 표시했습니다. 낮을수록 좋습니다.",12.5,sub)
curves=[('ContTpl','fixed',neg,'--','기존 ContTpl'),('ContTpl','R5',neg,'-','R5 ContTpl'),('PRIMARY','fixed',blue,'--','기존 PRIMARY'),('PRIMARY','R5',blue,'-','R5 PRIMARY')]
for x,(_,_,c,ls,title) in zip([.06,.295,.53,.767],curves):
    fig.add_artist(Line2D([x,x+.038],[.828,.828],transform=fig.transFigure,color=c,ls=ls,lw=2.6))
    text(fig,x+.048,.828,title,12,c,True)
hair(fig,.793)
for j,(key,label,sm) in enumerate([('heading','방위 RMSE (°)','head_rmse_med_deg'),('xy_cm','위치 RMSE (cm)','xy_rmse_med_cm')]):
    ax=fig.add_axes([.094,.484-.338*j,.745,.268])
    ax.set_xlim(0,t[-1]); ax.set_xticks([0,3,6,9,12,15,18,21,t[-1]],[0,3,6,9,12,15,18,21,23])
    ax.set_ylabel(label,fontsize=12,color=ink,weight='bold')
    ax.tick_params(axis='both',labelsize=11,labelcolor=sub,pad=6)
    ax.grid(visible=True,color=rule,lw=.7)
    if j==1: ax.set_xlabel('R2 출발 후 경과 시간 (분)',color=sub,fontsize=11.5)
    curv=[]
    for m,a,c,ls,title in curves:
        val=np.median(np.sqrt(np.cumsum(z[f'{m}_{a}_{key}']**2,axis=0)/np.arange(1,len(t)+1)[:,None]),axis=1)
        expected=s.loc[(ct if m=='ContTpl' else m,'C6_7.309' if a=='fixed' else 'C6_R5'),sm]
        assert np.isclose(val[-1],expected,rtol=1e-10)
        curv.append((val,c,ls,title))
        ax.plot(t,val,color=c,lw=1.9 if ls=='-' else 1.6,ls=ls)
        ax.scatter(t[-1],val[-1],s=21,fc=c,ec="white",linewidths=.4,clip_on=False,zorder=10)
    ax.set_ylim(0,max(v.max() for v,*_ in curv)*1.06)
    for zpos,(val,c,ls,title) in zip([.815,.615,.415,.215],sorted(curv,key=lambda a:-a[0][-1])):
        lab=f'{val[-1]:.2f}'+('°' if j==0 else ' cm')
        ax.plot([1.002,1.045],[val[-1]/ax.get_ylim()[1],zpos],color=c,ls=ls,lw=1,clip_on=False,transform=ax.transAxes)
        ax.text(1.055,zpos,lab,transform=ax.transAxes,ha='left',va='center',fontsize=12,color=c,
                fontweight='bold' if ls=='-' else 'normal')
hair(fig,.071)
text(fig,.04,.034,"R2 · M5   |   기존 $κ_s$ = 7.309     /     R5 스윕에서 구한 $κ_s$는 ContTpl 14.022, PRIMARY 8.864입니다.",11.3,sub)
fig.savefig(out/"08_B_Loop3_RMSE.png",dpi=150)
plt.close(fig)
