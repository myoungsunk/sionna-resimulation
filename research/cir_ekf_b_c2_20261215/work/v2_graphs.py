from pathlib import Path
import os, sys, csv
w=Path(__file__).resolve().parent
os.environ['MPLCONFIGDIR']=str(w/'mpl')
import matplotlib as mpl
mpl.use('Agg')
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.font_manager import FontProperties
from matplotlib import pyplot as plt
from matplotlib.colors import to_rgb
from matplotlib.ticker import PercentFormatter, FormatStrFormatter
from matplotlib.patches import Rectangle
from matplotlib.lines import Line2D
import numpy as np
o=w.parent/'outputs/CIR_v2_analysis'
def rows(n):
    with (o/n).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
sim=rows('simulation.csv');me=rows('measured.csv')
mpl.rcParams.update({'font.family':'Malgun Gothic','font.size':12,'text.color':'#1d3048','axes.unicode_minus':False,'pdf.fonttype':42,'xtick.color':'#506377','ytick.color':'#506377','axes.labelcolor':'#506377','axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,'xtick.major.size':0,'ytick.major.size':0,'figure.facecolor':'white','axes.facecolor':'white'})
ink='#152c45';slate='#4d6379';teal='#00786E';orange='#B84724';gray='#D9E3EB';mid='#8496AC';blue='#335CBB';light='#ECF3F6'
def text(fig,x,y,s,size=12,c=ink,b=False,ha='left',va='center',**kw):
    return fig.text(x,y,s,fontsize=size,ha=ha,va=va,color=c,fontweight='bold' if b else 'normal',**kw)
def rec(fig,x,y,width,h,fc):
    fig.add_artist(Rectangle((x,y),width,h,color=fc,ec='none',transform=fig.transFigure,zorder=0))
def rule(f,y,x=.045,end=.96,c=gray):
    f.add_artist(Line2D([x,end],[y,y],lw=1,color=c,transform=f.transFigure))
def page(no,tag,title,sub):
    f=plt.figure(figsize=(14.8,8.55),dpi=100)
    text(f,.043,.951,'CIR    /    v2      +      '+tag,11,teal,True)
    text(f,.958,.951,'%02d    /    04'%no,11,slate,True,'right')
    text(f,.041,.879,title,23,ink,True)
    text(f,.043,.817,sub,13,slate)
    return f
def finish(f,slug,note1,note2):
    rule(f,.116)
    text(f,.044,.079,note1,11.3,ink,True)
    text(f,.044,.037,note2,10.1,slate)
    f.savefig(o/(slug+'.png'),dpi=143,facecolor='white')
    f.savefig(w/(slug+'-preview.png'),dpi=72,facecolor='white')
    pdf.savefig(f,facecolor='white')
    plt.close(f)
def chart_one():
    f=page(1,'SIMULATION','평균 절대오차가 가장 작은 문턱은 LoS 기준에 따라 달라집니다','R2  979프레임   +   R5  1,415프레임      /      같은 2,394프레임에서 비교한 s의 평균 절대오차(MAE)      /      작을수록 좋음')
    labs=['기존 30% 문턱','15% 문턱','10% 문턱','FP 한 탭 전','FP 두 탭 전','VarPro  1경로 상승부','VarPro  1경로 주엽','VarPro  2경로 공동','FB-MP  M30','FB-MP  M25','FB-MP  M30  Hann']
    for j,ref in enumerate(['vs_s_los','vs_s_los_band']):
        pos=[.234,.621][j]
        values=np.array([float(row['mae']) for row in sim if row['reference']==ref and row['case']=='pooled'])
        a=f.add_axes([pos,.189,.331,.492])
        text(f,pos,.745,['단일 탭 LoS','대역 평균 LoS'][j],14.5,ink,True)
        text(f,pos+.33,.745,['10% 문턱  ·  26.8% 감소','15% 문턱  ·  8.2% 감소'][j],12,teal,True,'right')
        ii=np.arange(len(labs));a.set_xlim(0,.335);a.set_ylim(10.55,-.55)
        a.set_xticks([0,.1,.2,.3]);a.xaxis.set_major_formatter(FormatStrFormatter('%.1f'));a.tick_params(axis='x',pad=6,labelsize=10.5)
        a.set_axisbelow(True);a.grid(axis='x',color='#E3EBF1',lw=.9)
        a.axvline(values[0],ls=(0,(3,3)),c=slate,lw=1.15,zorder=1)
        for i,v in enumerate(values):
            ct=teal if i==np.argmin(values) else (ink if i==0 else (blue if i in [1,2] else '#B8C9D9'))
            a.barh(i,v,height=.58,color=ct,zorder=2)
            a.text(v+.005,i,f'{v:.4f}',va='center',fontsize=11,weight='bold' if i<3 else 'normal',color=ct if i<3 else slate,bbox=dict(facecolor='white',edgecolor='none',pad=.25))
            if not j:a.text(-.012,i,labs[i],va='center',ha='right',fontsize=12,weight='bold' if i<3 else 'normal',clip_on=False)
        a.set_yticks([])
    finish(f,'01_simulation','점선은 각 기준에서 30% 문턱의 MAE입니다. 대역 평균 기준에서 10% 문턱은 R2의 MAE를 2.4% 늘리고 R5의 MAE를 11.6% 줄였습니다.','자료  /  Track 1 v2와 시뮬레이션 NPZ     ·     FB-MP는 Forward-Backward Matrix Pencil입니다. 대역 평균에는 219개 주파수를 썼습니다.')
def chart_two():
    f=page(2,'ERROR DISTRIBUTION','10% 문턱은 큰 오차를 줄였습니다','단일 탭 LoS 기준   /   R2와 R5를 합친 2,394프레임   /   가로축의 오차보다 절대오차가 큰 프레임의 비율')
    ax=f.add_axes([.088,.23,.525,.461]);ax.set_xlim(0,.6);ax.set_ylim(0,1.006);ax.set_axisbelow(True);ax.grid(axis='y',color=gray,lw=.9)
    ax.set_xticks(np.arange(0,.61,.1));ax.set_yticks(np.arange(0,1.01,.2));ax.yaxis.set_major_formatter(PercentFormatter(1,0));ax.tick_params(pad=7,labelsize=11)
    ax.set_xlabel('절대오차   | s - s_LoS |',labelpad=9,fontsize=11.5)
    x=np.load(w/'v2_plot.npz')
    ax.axvline(.3,color=slate,lw=1.2,ls=(0,(4,3)))
    for t,col in zip([30,15,10],[ink,blue,teal]):
        e=x['e'+str(t)];q=np.sort(e);y=1-np.arange(1,len(q)+1)/len(q)
        ax.step(q,y,where='post',color=col,lw=2.4,label=str(t)+'% 문턱')
        ax.scatter([.3],[np.mean(e>.3)],s=40,zorder=3,c=col,edgecolors='white',lw=.9)
    ax.text(.311,.73,'절대오차 0.3',fontsize=11,color=slate)
    ax.legend(frameon=False,ncol=3,loc='lower left',bbox_to_anchor=(-.028,1.025),fontsize=11.5,handlelength=1.7,columnspacing=1.6)
    text(f,.66,.742,'문턱별 절대오차 분포',14.2,ink,True)
    xs=[.66,.802,.88,.95]
    for i,label in enumerate(['문턱','중앙값','95백분위','0.3 초과']):text(f,xs[i],.645,label,10.4,slate,True,'right' if i else 'left')
    rule(f,.61,.66,.95)
    for j,t in enumerate([30,15,10]):
        e=x['e'+str(t)]
        for i,lab in enumerate([str(t)+'%',f'{np.median(e):.4f}',f'{np.percentile(e,95):.4f}',f'{sum(e>.3)}개']):
            text(f,xs[i],.565-j*.085,lab,12.3,[ink,blue,teal][j],True,'right' if i else 'left')
    rule(f,.349,.66,.95)
    text(f,.66,.28,'30%에서 10%로 낮췄을 때',12.5,ink,True)
    text(f,.66,.222,'오차 감소  1,208개      증가  1,186개',12,slate)
    finish(f,'02_tail','평균 절대오차는 26.8% 줄었고 95백분위수는 44.6% 줄었습니다. 중앙값은 두 문턱에서 모두 약 0.061입니다.','자료  /  시뮬레이션 NPZ에서 프레임별 계산     ·     0.3은 큰 오차의 빈도를 비교하기 위해 고른 값입니다. 그래프는 0.6까지, 통계는 전체 범위입니다.')
def cell_color(x):
    d=np.array(to_rgb(teal if x>0 else orange));s=np.array(to_rgb('#F4F7FA'))
    amt=min(1,abs(x)/14)**.72
    return amt*d+(1-amt)*s,('white' if amt>.66 else ink)
def chart_three():
    f=page(3,'R5 SWEEP    +    C2 DRIVE','3탭은 C2 전체 잔차를 0.37% 줄였고 R5에서는 0.08% 늘렸습니다','PRIMARY 대비 감소율(%)      /      진한 색일수록 차이가 큼      /      R5는 스테이션을 하나씩 제외한 예측, C2는 각 기법의 R5 모델을 사용')
    labs=['3탭','저전력 고정','저전력 시프트','전력 적응 고정','전력 적응 시프트','전력 적응 5탭','전력 적응 2경로']
    left=.211;ww=.0716
    def pos(i):return left+i*ww+(.021 if i>=5 else 0)
    for ix,s in [(0,'R5 정차   /   895개 위치·각도'),(5,'C2 주행   /   1,407개 거래')]:
        text(f,pos(ix)+2.5*ww,.742,s,14,ink,True,'center')
        rule(f,.709,pos(ix),pos(ix)+5*ww)
    text(f,.044,.745,'+ 감소',12.5,teal,True)
    text(f,.118,.745,'- 증가',12.5,orange,True)
    keys=['r5_loso','r5_near','r5_mid','r5_far','r5_packet_sigma_rms','c2_matched','c2_near','c2_mid','c2_far','c2_jitter']
    headers=['전체','근거리','중거리','원거리','거래 변동','전체','근거리','중거리','원거리','연속 변동']
    text(f,.044,.602,'PRIMARY 원값',11.6,ink,True)
    for i,k in enumerate(keys):
        xx=pos(i);mx=xx+ww/2
        text(f,mx,.669,headers[i],11.6,ink if i%5==0 else slate,True,'center')
        b=float(me[0][k]);text(f,mx,.602,f'{b:.5f}',10.9,slate,True,'center')
        for rr,row in enumerate(me[1:]):
            y=.537-.0597*rr
            if i==0:text(f,.044,y,labs[rr],11.8,ink,rr==0)
            g=100*(1-float(row[k])/b);fc,tc=cell_color(g)
            rec(f,xx+.0008,y-.028,ww-.0016,.056,fc)
            fr='{:+.2f}' if abs(g)<1 else '{:+.1f}'
            text(f,mx,y,fr.format(g).replace('-','-'),11.8,tc,True,'center')
    finish(f,'03_measured','전체와 거리별 열은 잔차 RMS입니다. 거래 변동은 위치·각도별 표준편차의 RMS, 연속 변동은 이웃한 거래의 s 차이에 대한 RMS를 √2로 나눈 값입니다.','자료  /  Track 3·4 v2     ·     앵커와의 x좌표 차이의 절댓값 기준으로 근거리 < 0.8 m, 중거리 0.8~2 m 미만, 원거리 ≥ 2 m입니다. 색 농도는 ±14%에서 포화됩니다.')
def chart_four():
    f=page(4,'3-TAP    /    PAIRED COMPARISON','3탭의 개선 폭은 위치와 주행 구간에 따라 달랐습니다','PRIMARY 대비 잔차 RMS 감소율(%)      /      같은 위치 또는 같은 거래를 짝지어 비교')
    text(f,.044,.729,'R5   ·   22개 스테이션 중 13곳에서 감소',14.3,ink,True)
    text(f,.557,.729,'C2   ·   연속 10구간 중 5곳에서 감소',14.3,ink,True)
    for j,fn in enumerate(['R5_stations.csv','C2_blocks.csv']):
        data=[r for r in rows(fn) if r['method']==me[1]['method']]
        vals=np.array([float(r['gain_pct']) for r in data])
        ax=f.add_axes([[.08,.594][j],.237,[.403,.36][j],.402])
        ax.set_axisbelow(True);ax.grid(axis='y',color=gray,lw=.8)
        ax.axhline(0,c=ink,lw=.9)
        ix=np.arange(len(vals));ax.set_xlim(-.7,len(vals)-.3)
        ax.set_ylim([(-1.2,1.2),(-2.2,8.1)][j]);ax.set_yticks([[-1,-.5,0,.5,1],[-2,0,2,4,6,8]][j])
        ax.bar(ix,vals,width=.66,color=[teal if v>0 else orange for v in vals])
        ax.tick_params(labelsize=10.5,pad=7)
        if j:
            ax.set_xticks(ix,[str(k+1) for k in ix]);ax.set_xlabel('거래 순서로 나눈 구간  (구간당 140~141개)',fontsize=11,labelpad=12)
        else:
            ax.set_xticks([0,3,6,9,12,15,18,21],[data[i]['station'] for i in [0,3,6,9,12,15,18,21]])
            ax.set_xlabel('스테이션  (앵커 기준 x좌표 순)',fontsize=11,labelpad=12)
        for k in [vals.argmin(),vals.argmax()]:
            val=vals[k];ax.annotate(f'{val:+.2f}',(k,val),xytext=(0,4 if val>0 else -4),textcoords='offset points',ha='center',va='bottom' if val>0 else 'top',color=teal if val>0 else orange,fontweight='bold',fontsize=10.5)
        print(fn,vals.min(),vals.max())
    finish(f,'04_3tap','C2의 6번째 구간(거래 712~852)을 제외하면 전체 개선율이 0.37%에서 0.05%로 줄어듭니다. 어느 한 구간을 제외해도 전체 개선 방향은 같습니다.','자료  /  R5 스테이션별 표와 C2 거래별 표     ·     두 그래프의 세로축 범위가 다릅니다. 구간별 수치는 동일 주행에서 얻은 결과입니다.')
with PdfPages(o/'CIR_v2_figures.pdf',metadata={'Title':'CIR v2 정화 효과와 PRIMARY 비교'}) as pdf:
    chart_one();chart_two();chart_three();chart_four()

