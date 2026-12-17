"""Generate the three fixed-format figures directly from the reaggregated CSVs."""
from analyze import out,a,js,csv,reg,runs,labels,zn,save,np,pd
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.colors import to_rgb
mpl.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'pdf.fonttype':42})
ms=js(a/'record.json')['methods']
order=[1,4,2,3,5,6]
names=['v5  ContTpl','v6  ContTpl + RX','v6  BndLoS','v6  BndLoS + AdaptW','v6  BndLoS + RX','v6  BndLoS + SNR']
navy='#102B43';sub='#445D72';muted='#596F81';rule='#D7E2E8';pale='#F2F6F8';green='#008477';red='#CB5324'
gaincol='#00675D';losscol='#9F3916';white='#FFFFFF'
W=1060
def tx(x,y,s,sz=14,c=navy,b=False,ha='left',font=None):
 kw={} if not font else dict(family=font)
 return ax.text(x,y,s,fontsize=sz,color=c,weight='bold' if b else 'normal',ha=ha,va='center',**kw)
def ct(x,y,*args,**kwargs):return tx(x,y,*args,ha='center',**kwargs)
def line(x,y,x1,y1,color=rule,lw=.8):
 ax.plot([x,x1],[y,y1],color=color,lw=lw,solid_capstyle='butt')
def rect(x,y,w,h,c):
 ax.add_patch(Rectangle((x,y),w,h,lw=0,fc=c))
def start(h,k,label,title,subtitle):
 global fig,ax
 fig=plt.figure(figsize=(W/72,h/72),facecolor=white,dpi=114)
 ax=fig.add_axes([0,0,1,1],xlim=(0,W),ylim=(h,0));ax.axis('off')
 rect(28,21,4,14,green);tx(41,27,f'CIR   /   V6      {k:02d}     {label}',12,sub,True)
 tx(28,62,title,23,navy,True);tx(28,96,subtitle,13,sub)
 rect(829,19,10,10,green);tx(846,24,'+  오차 감소',11.8,gaincol,True)
 rect(939,19,10,10,red);tx(956,24,'-  오차 증가',11.8,losscol,True)
 line(28,119,W-28,119,navy,1.1)
def finish(name):
 fig.savefig(out/(name+'.png'),dpi=114,facecolor='white')
 plt.close(fig)
def sgn(v):return gaincol if v>=0 else losscol
def signed(v):return f'{v:+.2f}%'.replace('-','−')
def tile(cx,y,width,ht,v,vlim,sz=14,b=False):
 t=min(1,(abs(v)/vlim)**.73)
 bg=np.array(to_rgb('#F4F7F9'))*(1-t)+np.array(to_rgb('#00645C' if v>=0 else '#AA3813'))*t
 rect(cx-width/2,y-ht/2,width,ht,bg)
 ct(cx,y,signed(v),sz,white if t>.65 else (navy if t>.21 else sgn(v)),b or t>.5,font='DejaVu Sans')
def lab(idx,y):
 tx(29,y,names[idx],13.4,gaincol if idx==1 else navy,idx==1)
def smallbar(cx,y,v,u=4.75,sz=12.2,ht=13):
 w=abs(v)*u; end=cx+v*u
 rect(min(cx,end),y-ht/2,w,ht,green if v>=0 else red)
 line(cx,y-11,cx,y+11,'#627887',.8)
 tx(end+(5 if v>=0 else -5),y,signed(v),sz,sgn(v),True,'left' if v>=0 else 'right',font='DejaVu Sans')
def sweep():
 z=csv(out/'R5_LOSO.csv').query("model=='M5'").set_index(['method','zone'])
 s=csv(out/'R5_stations.csv').query("model=='M5'")
 assert len(s)==26*len(ms)
 start(572,1,'R5   /   LOSO     ·     M5','R5 잔차는 v5 ContTpl이 가장 많이 줄였고, v6 ContTpl + RX는 24곳에서 개선됐다',
       'PRIMARY 대비 관측 잔차 RMS 감소율  ·  26개 스테이션, 895개 자세, 26,090건의 공통 거래')
 pos=[285,413,541,653];tx(29,144,'추출 기법',13,sub,True)
 for x,h,n in zip(pos,['근거리','중거리','원거리','전체'],[215,288,392,895]):
  ct(x,144,f'{h}   {n}',13,navy,True)
 ct(828,144,'전체 RMS 감소율',13,navy,True);ct(992,144,'개선 지점',13,navy,True)
 rect(28,165,W-56,36,pale);tx(29,183,'PRIMARY   ·   RMS',13,sub,True)
 for x,k in zip(pos,zn):ct(x,183,f"{z.loc[(ms[0],k),'loso_rms']:.4f}",13.2,sub,True,font='DejaVu Sans')
 ct(834,183,'0%',13,sub,True);ct(992,183,'총 26곳',12.5,sub,True)
 for i,j in enumerate(order):
  y=226+i*43+(7 if i>1 else 0); m=ms[j];lab(i,y)
  for x,k in zip(pos[:3],zn[:3]):tile(x,y,124,39,z.loc[(m,k),'loso_rms_gain_pct'],24,13.4)
  r=z.loc[(m,'all')]
  ct(pos[-1],y,f'{r.loso_rms:.4f}',14,navy,True,font='DejaVu Sans')
  smallbar(834,y,r.loso_rms_gain_pct,u=3.1,sz=12.5)
  ct(992,y,f'{int(r.stations_better)} / 26',13.3,gaincol if i<2 else sub,True)
 line(28,480,1032,480)
 tx(28,502,'근거리 |dx| < 0.8 m     ·     중거리 0.8 m ≤ |dx| < 2 m     ·     원거리 |dx| ≥ 2 m     ·     구간명 옆 숫자는 자세 수입니다.',12.2,sub)
 tx(28,528,'스테이션을 하나씩 제외해 잔차를 구하고, 전체 895개 자세에서 RMS를 계산했습니다. 개선 지점은 스테이션별 RMS가 감소한 곳입니다.',12.2,sub)
 tx(28,552,'RX와 SNR은 각각 수신 전력과 신호 대 잡음비에 따라 PRIMARY를 섞는 방식입니다. 두 BndLoS 혼합 방식은 AdaptW도 적용했습니다.',11.6,muted)
 finish('01_R5_LOSO')
def regimes():
 d=csv(out/'EKF_summary.csv').query("model=='M5' and cohort=='All8' and window=='R2'").set_index(['method','regime'])
 start(557,2,'EKF   /   R13 + R30     ·     R2    M5','v6 ContTpl + RX는 PRIMARY 분산을 고정할 때만 두 지표가 함께 개선됐다',
       'C6 PRIMARY 대비 주행별 RMSE 감소율의 평균  ·  R13 2개와 R30 6개 주행에 동일한 가중치 적용')
 xs=[350,623,896];tx(29,179,'추출 기법',13,sub,True)
 for x,h,k in zip(xs,['기법별 분산','PRIMARY 분산 고정','기법별 분산 + κs 비율 보정'],reg):
  ct(x,143,h,14.4,navy,True);ct(x,166,k,11.8,sub,False,font='DejaVu Sans')
  for xx,s in [(x-65,'방위'),(x+65,'위치')]:ct(xx,193,s,12.5,sub,True)
  line(x-129,178,x+129,178)
 for i,j in enumerate(order):
  y=234+i*43+(7 if i>1 else 0); lab(i,y)
  for x,k in zip(xs,reg):
   r=d.loc[(ms[j],k)]
   for xx,c in [(x-65,'head_mean_pct'),(x+65,'xy_mean_pct')]:tile(xx,y,126,39,r[c],33,13.9,b=i<2)
 line(28,488,1032,488)
 tx(28,510,'각 주행에서 20개 초기화 시드의 RMSE 중앙값을 비교했습니다. 양수는 개선, 음수는 악화이며 색이 진할수록 차이가 큽니다.',12.1,sub)
 tx(28,535,'왼쪽과 가운데는 κs = 7.309를 사용했습니다. 오른쪽은 7.309에 R5에서 구한 기법별 κs와 PRIMARY κs의 비율을 곱했습니다.',12.1,sub)
 finish('02_EKF_regimes')

def drives():
 m=ms[4]
 d=csv(out/'EKF_by_drive.csv').query("basis=='R2' and model=='M5' and segment=='full' and regime=='C7_fixed' and method==@m").set_index('run').loc[runs]
 s=csv(out/'S2_by_drive.csv').query("grid=='st22' and model=='M5' and zone=='all' and method==@m").set_index('run').loc[runs]
 assert len(d)==len(s)==8 and (s.rms_gain_pct>0).all() and d.both_improved.sum()==4
 cols=['cohort','n_eval_txn','primary_head_rmse_med_deg','head_rmse_med_deg','head_gain_pct','primary_xy_rmse_med_cm','xy_rmse_med_cm','xy_gain_pct','both_improved','head_wins','xy_wins','joint_wins','primary_n_seeds_last60_gt6','n_seeds_last60_gt6','model','method','regime','basis']
 export=d[cols].copy()
 export.insert(1,'label',labels)
 export=export.join(s[['n_txn','primary_rms','rms','rms_gain_pct']].add_prefix('S2_'))
 save('v6_ContTpl_RX_fixed_8.csv',export.reset_index())
 start(663,3,'R13 + R30   /   v6 ContTpl + RXBackoff     ·     C7_fixed','8개 주행에서 관측 잔차가 줄었지만, 방위와 위치가 함께 개선된 건 4개였다',
       'C6 PRIMARY → v6 ContTpl + RXBackoff  ·  PRIMARY 관측 분산 고정  ·  주행별 20개 시드의 RMSE 중앙값')
 tx(29,155,'주행',14,navy,True)
 ct(234,144,'관측 잔차',13.8,navy,True);ct(234,168,'RMS 감소율',11.5,sub)
 for x,h in [(486,'방위 RMSE  (°)'),(855,'위치 RMSE  (cm)')]:
  ct(x,144,h,14,navy,True);line(x-172,157,x+172,157)
  ct(x-99,174,'기준 → v6',12,sub);ct(x+75,174,'감소율',12,sub)
 for i,r in enumerate(runs):
  y=211+44*i+(10 if i>=2 else 0)
  if i==2:
   line(28,y-27,1032,y-27,navy);rect(28,y-21,1004,42,'#FFF4ED')
  if i in (0,2):tx(29,y,d.loc[r,'cohort'],11.3,sub,True)
  tx(75,y,labels[i],13,navy,True)
  tile(234,y,109,38,s.loc[r,'rms_gain_pct'],12,13.3,True)
  row=d.loc[r]
  for x,f,k in [(486,'head_rmse_med_deg','head_gain_pct'),(855,'xy_rmse_med_cm','xy_gain_pct')]:
   ct(x-99,y,f"{row['primary_'+f]:.2f} → {row[f]:.2f}",13,navy,i==2,font='DejaVu Sans')
   smallbar(x+87,y,row[k],u=4.5,sz=12.3,ht=15)
 line(28,554,1032,554,navy)
 rect(28,555,1004,40,pale);tx(29,575,'8개 주행 평균',12.6,navy,True);ct(234,575,signed(s.rms_gain_pct.mean()),13.3,gaincol,True,font='DejaVu Sans')
 for x,k,f,n in [(486,'head_gain_pct','head_rmse_med_deg',3),(855,'xy_gain_pct','xy_rmse_med_cm',2)]:
  ct(x-99,575,f"{d['primary_'+f].mean():.{n}f} → {d[f].mean():.{n}f}",13,navy,True,font='DejaVu Sans')
  ct(x+75,575,signed(d[k].mean()),13.3,sgn(d[k].mean()),True,font='DejaVu Sans')
 tx(28,615,'관측 잔차는 전체 유효 거래에서, EKF는 R2 전체 평가 구간에서 계산했습니다. 두 지표 모두 M5와 병합한 22개 스테이션을 사용했습니다.',11.8,sub)
 tx(28,639,'하단의 RMSE는 주행별 중앙값의 평균입니다. 감소율은 각 주행에서 먼저 구해 평균하므로, 두 평균 RMSE로 계산한 감소율과 다를 수 있습니다.',11.8,sub)
 finish('03_EKF_drives')
if __name__=='__main__':
 sweep();regimes();drives()

