from metrics import *
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import to_rgb
from matplotlib.patches import Rectangle
mpl.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'pdf.fonttype':42})
place,preview=(a,73) if 'preview' in sys.argv else (out,118)
exec((a/'basefig.inc').read_text(encoding='utf-8-sig'))
r5=csv(out/'R5_LOSO.csv').set_index(['method','zone','pol_regime'])
ek=csv(out/'EKF_summary.csv').query("cohort=='All8'").set_index(['regime','method'])
dd=csv(out/'EKF_by_drive.csv').set_index(['regime','method','run'])
ns=['PRIMARY','ContTpl  (RX 미적용)','v6  ContTpl + RX','v7  CFAR 단독','v7  StrongGuide','v7  StrongGuide + RX']
def number(x,y,s,sz=13,c=navy,b=False):
 ct(x,y,s,sz,c,b,font='DejaVu Sans')
def heading(x,y,s):ct(x,y,s,12.2,sub,True)
def mh(i,y,x=29):
 tx(x,y,ns[i],13,gaincol if i==3 else navy,i==3)
def sweep():
 start(660,1,'R5    /    LOSO   ·   M5','R5에서 CFAR 단독은 v6보다 전체 잔차를 3.27%, 원거리 편파 널에서 12.73% 줄였다',
       '스테이션 26곳을 한 곳씩 제외해 계산한 관측 잔차 RMS  ·  895개 자세, 26,090개 거래  ·  RMS가 작을수록 우수')
 tx(28,155,'추출 기법',13,sub,True)
 xx=[270,375,480,585,700,839,968]
 for x,h in zip(xx[:5],['근거리','중거리','원거리','원거리 널','전체 RMS']):heading(x,145,h)
 for x,h in zip(xx[:5],['215','288','392','103','895']):ct(x,168,h+'개 자세',11.5,muted)
 ct(904,143,'전체 RMS 감소율',13,navy,True)
 for x,h in zip(xx[5:],['vs PRIMARY','vs v6 + RX']):heading(x,168,h)
 for i,m in enumerate(ms):
  y=203+36*i+(7 if i>=3 else 0)
  if i==3:rect(28,y-16,730,32,'#E7F5F2')
  mh(i,y)
  for j,(z,pol) in enumerate([('near','all_pol'),('mid','all_pol'),('far','all_pol'),('far','xpol_null'),('all','all_pol')]):
   rr=r5.loc[(m,z,pol)]
   number(xx[j],y,f'{rr.loso_rms:.4f}',13,navy,j==4)
  for x,n,f in zip(xx[5:],[p0,rx],['gain_pct_vs_PRIMARY','gain_pct_vs_V6RX']):
   if m==n:rect(x-62,y-16,124,32,pale);ct(x,y,'기준',12.5,muted)
   else:tile(x,y,124,32,rr[f],14,12.9,i==3)
 line(28,417,1032,417,navy,.8)
 tx(28,441,'CFAR 단독의 구간별 RMS 감소율',15,navy,True)
 for i,lab in enumerate(['근거리','중거리','원거리','원거리 널','전체']):heading(319+i*158,468,lab)
 for j,(k,lab) in enumerate([('PRIMARY','PRIMARY 대비'),('V6RX','v6 ContTpl + RX 대비'),('ContTpl','RX 미적용 ContTpl 대비')]):
  y=498+j*33;tx(28,y,lab,12.6,navy,j==1)
  for i,(z,pol) in enumerate([('near','all_pol'),('mid','all_pol'),('far','all_pol'),('far','xpol_null'),('all','all_pol')]):
   tile(319+i*158,y,154,30,r5.loc[(cf,z,pol),'gain_pct_vs_'+k],23,13,j==1)
 line(28,590,1032,590)
 tx(28,610,'근거리 |dx| < 0.8 m   ·   중거리 0.8 m ≤ |dx| < 2 m   ·   원거리 |dx| ≥ 2 m   ·   원거리 널은 원거리 중 |s_PRIMARY| > 0.70인 자세입니다.',11.9,sub)
 tx(28,635,'위 표는 전체 RMS를, 아래 표는 같은 거리 구간의 RMS를 기준으로 비교했습니다. StrongGuide에는 CFAR가 포함됩니다.',11.9,sub)
 finish('01_R5')
def methods():
 start(618,2,'EKF    /    R13 + R30   ·   R2   M5','8개 주행 평균에서 C6 PRIMARY보다 방위와 위치가 모두 좋아진 v7 기법은 없었다',
 '주행별 20개 시드의 RMSE 중앙값을 비교한 뒤 8개 주행의 감소율을 평균했습니다. 두 기준선과의 비교를 나란히 표시했습니다.')
 tx(28,156,'관측 분산과 기법',13,sub,True)
 for x,grp,measures in [(325,'평균 RMSE',['방위 (°)','위치 (cm)']),(569,'C6 PRIMARY 대비',['방위','위치']),(837,'v6 ContTpl + RX 대비',['방위','위치'])]:
  ct(x,142,grp,13,navy,True);line(x-112,157,x+112,157)
  for j,h in enumerate(measures):heading(x-58+116*j,174,h)
 heading(997,145,'동시');heading(997,168,'개선')
 for i,k in enumerate(reg):
  top=207+i*163;rect(28,top-14,1004,28,pale)
  tx(35,top,['C7_fixed    ·    PRIMARY의 관측 분산 고정','C6_matched    ·    각 기법의 R5 관측 분산 사용'][i],12.4,navy,True)
  b0=ek.loc[(k,p0)];b6=ek.loc[(k,rx)]
  tx(487,top,f'기준 평균     PRIMARY  {b0.head_deg:.3f}° / {b0.xy_cm:.2f} cm      ·      v6 + RX  {b6.head_deg:.3f}° / {b6.xy_cm:.2f} cm',11.5,sub)
  for j,m in enumerate(targets):
   row=ek.loc[(k,m)];y=top+37+j*39;mh(j+3,y)
   number(267,y,f'{row.head_deg:.3f}',13.5);number(383,y,f'{row.xy_cm:.2f}',13.5)
   for x,f in zip([511,627,779,895],['head_gain_P','xy_gain_P','head_gain_V6','xy_gain_V6']):tile(x,y,112,35,row[f],9,13.4,j==0)
   number(997,y,f'{int(row.both_refs)}/8',13.3,navy,True)
 line(28,524,1032,524)
 tx(28,546,'동시 개선은 한 주행에서 방위와 위치 RMSE가 모두 두 기준선보다 작은 경우입니다. v6는 각 행과 같은 분산 조건으로 비교했습니다.',12,sub)
 tx(28,571,'왼쪽의 평균 RMSE는 주행별 중앙값의 산술평균입니다. 오른쪽 감소율은 각 주행의 기준값으로 나누고 나서 평균했습니다.',12,sub)
 tx(28,595,'두 조건은 22개 스테이션과 연속 분산을 사용하며 κr = 6.98, κs = 7.309로 고정했습니다. StrongGuide는 CFAR를 포함합니다.',11.8,sub)
 finish('02_EKF')

colors=['#4D6073','#386AB2','#007A68'];marks=['o','s','D'];short=['C6 PRIMARY','v6 + RX','v7 CFAR']
def drives():
 start(652,3,'EKF    /    C7_fixed   ·   R2   M5','CFAR 단독이 두 기준선을 모두 앞선 주행은 B Loop와 B Seam055였다',
       'PRIMARY의 관측 분산을 고정한 조건  ·  각 점은 20개 시드의 RMSE 중앙값  ·  왼쪽에 있는 점일수록 오차가 작습니다.')
 rect(817,12,229,28,white);tx(890,25,'v6 + RX = ContTpl + RX',11.6,sub,True,'center')
 tx(28,164,'주행',13,sub,True)
 for x,field,txt,lo,hi,ticks in [(170,'head','방위 RMSE  (°)',1.5,6.3,[2,3,4,5,6]),(612,'xy','위치 RMSE  (cm)',11,21,[12,14,16,18,20])]:
  ct(x+207,145,txt,15,navy,True)
  def mapx(n):return x+(n-lo)/(hi-lo)*192
  for n in ticks:number(mapx(n),175,str(n),10.8,muted)
  for k,pos in enumerate([x+242,x+315,x+385]):
   ct(pos,175,short[k],11.0,colors[k],True)
  line(x-7,190,x+415,190)
 for i,run in enumerate(runs):
  row=dd.loc[(reg[0],cf,run)];y=217+i*46+(8 if i>=2 else 0)
  if row.wins_both:rect(27,y-21,1005,42,'#E8F5F2')
  if i in (0,2):tx(29,y,'R13' if i==0 else 'R30',11.5,sub,True)
  if i==2:line(28,y-27,1032,y-27,navy)
  tx(71,y,labels[i],12.9,gaincol if row.wins_both else navy,row.wins_both)
  for x,field,lo,hi,ticks in [(170,'head',1.5,6.3,[2,3,4,5,6]),(612,'xy',11,21,[12,14,16,18,20])]:
   def mapx(n):return x+(n-lo)/(hi-lo)*192
   for n in ticks:line(mapx(n),y-21,mapx(n),y+21,rule,.65)
   vals=[row['P_'+field],row['V6_'+field],row[field+('_deg' if field=='head' else '_cm')]]
   for j,(val,pos) in enumerate(zip(vals,[x+242,x+315,x+385])):
    assert lo<val<hi
    ax.plot(mapx(val),y-9+j*9,marker=marks[j],color=colors[j],ms=7.2,markeredgecolor=white,mew=.6)
    number(pos,y,f'{val:.2f}',12.6,colors[j],j==2)
 line(28,576,1032,576)
 for i,(x,name) in enumerate([(35,'C6 PRIMARY'),(189,'v6 ContTpl + RX'),(362,'v7 CFAR 단독')]):
  ax.plot(x,600,marker=marks[i],ms=7,color=colors[i]);tx(x+12,600,name,12.3,colors[i],True)
 rect(550,592,17,16,'#D7EFE8');tx(577,600,'두 기준선보다 방위와 위치가 모두 개선된 주행',12,sub,True)
 tx(28,630,'R30은 지도 정합 기준입니다. B Loop3는 종료 처리 시간이 초과됐고 C2orig와 C2T는 종료 전까지 기록된 구간을 평가했습니다.',11.9,sub)
 finish('03_drives')
def extra():
 start(1052,4,'EKF    /    R13 + R30   ·   R2   M5','8개 주행에서 기법별 방위·위치 RMSE가 얼마나 달라졌나',
       '주행별 RMSE 중앙값 감소율  ·  각 기법의 왼쪽 두 열은 C6 PRIMARY와, 오른쪽 두 열은 같은 분산 조건의 v6 ContTpl + RX와 비교했습니다.')
 for i,k in enumerate(reg):
  by=143+i*425
  rect(28,by-14,1004,28,pale);tx(37,by,['C7_fixed    ·    PRIMARY의 관측 분산 고정','C6_matched    ·    각 기법의 R5 관측 분산 사용'][i],13,navy,True)
  for j,h in enumerate(['CFAR 단독','StrongGuide','StrongGuide + RX']):
   x=303+j*290;ct(x,by+36,h,14,navy,True)
   for cx,hh in [(x-71,'vs PRIMARY'),(x+71,'vs v6 + RX')]:
    line(cx-68,by+50,cx+68,by+50)
    ct(cx,by+64,hh,11.5,sub,True)
    for u,l in [(cx-35,'방위'),(cx+35,'위치')]:ct(u,by+84,l,11.5,sub,True)
  for row,run in enumerate(runs):
   y=by+113+row*36+(7 if row>=2 else 0)
   if row==2:line(28,y-22,1032,y-22,sub)
   if row in (0,2):tx(28,y,'R13' if row==0 else 'R30',10.5,sub,True)
   tx(64,y,labels[row],12)
   for j,m in enumerate(targets):
    z=dd.loc[(k,m,run)]
    for idx,f in enumerate(['head_gain_P','xy_gain_P','head_gain_V6','xy_gain_V6']):
     xx=303+j*290+[-106,-36,36,106][idx]
     tile(xx,y,68,33,z[f],20,10.6,z.wins_both)
 line(28,977,1032,977)
 tx(28,999,'각 칸은 주행별 20개 시드 중앙값을 사용했습니다. 두 표의 색상 기준은 같으며 감소율 절댓값이 20% 이상이면 가장 진한 색입니다.',12,sub)
 tx(28,1026,'StrongGuide는 CFAR와 강포트 기반 지연 추정을 적용했습니다. RX는 수신 전력이 약해질수록 PRIMARY 비중을 높이는 방식입니다.',12,sub)
 finish('04_all_drives')
if __name__=='__main__':sweep();methods();drives();extra()
