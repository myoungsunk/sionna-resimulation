from pathlib import Path
import sys
import pandas as pd,numpy as np
a=Path(__file__).resolve().parent
sys.path.insert(0,str(a.parent/'analyze5'))
import plots as z
from plots import txt,ln,rect,navy,slate,line,blue,good,bad,muted,mint,coral
out=a.parents[1]/'outputs/CIR_v5_kappa'
z.out=out
s=pd.read_csv(out/'01_C6_R5_kappa_summary.csv').query('model=="M5" and basis=="R2"')
base=s[s.method.str.contains('ContTpl')].set_index('run')
names=z.names
q=s.set_index(['run','method'])
metrics=['head_rmse_deg','xy_rmse_cm']
z.init(940)
z.title('CIR v5     /     R5     ·     C6     ·     M5     ·     R2','ContTpl의 C2 방위 오차는 줄었지만 기존 PRIMARY보다 컸습니다','20개 초기화 시드의 RMSE 중앙값   ·   감소율은 모두 기존 C6 PRIMARY 기준   ·   녹색은 개선, 주황색은 악화')
cx=[465,721,978,1234]
for x,n in [(593,'B    /    Loop'),(1106,'C2    /    Zigzag')]:
 rect(x-250,172,500,43,'#e9f1fc',5);txt(x,192,n,22,blue,True,'center',True)
for x,n in zip(cx,['방위 (°)','위치 (cm)']*2):txt(x,243,n,20,slate,True,'center')
txt(45,243,'관측 기법',20,slate,True)
txt(280,243,'κ_s',22,slate,True,'center',True)
for idx,name in enumerate(['기존 PRIMARY','기존 ContTpl']+names):
 y=292+62*idx+(32 if idx>=2 else 0)
 if idx==0:rect(35,y-28,1330,56,navy,5)
 if idx==1:rect(35,y-28,1330,56,'#f1f4f7',5)
 if idx==2:
  txt(41,403,'R5 스윕에서 기법별로 구한 κ_s 적용',17,blue,True)
  ln(341,403,1360,403,'#a7bdd2')
 if idx==4:rect(35,y-29,1330,58,'#eaf1ff',5)
 col='white' if idx==0 else (blue if idx==4 else navy)
 txt(47,y,name,21,col,True,en=idx>=2)
 ks=7.309 if idx<2 else q.loc[('B',z.methods[idx-2]),'kappa_s']
 txt(280,y,f'{ks:.3f}',21,col,idx==4,'center',True)
 for j,x in enumerate(cx):
  route='B' if j<2 else 'C2'
  k=metrics[j%2]
  ref=base.loc[route,'C6_PRIMARY_'+k]
  val=ref if idx==0 else (base.loc[route,'fixed_same_'+k] if idx==1 else q.loc[(route,z.methods[idx-2]),k])
  gain=100*(1-val/ref)
  if idx==0:
   txt(x,y,f'{val:.3f}',23,col,True,'center',True);continue
  txt(x-6,y-10,f'{val:.3f}',21,col,idx==4,'right',True)
  txt(x+13,y-10,('+' if gain>=0 else '−')+f'{abs(gain):.2f}%',20,z.tc(gain),True,'left',True)
  ln(x-106,y+13,x+106,y+13,'#d2dce1',1.3)
  ln(x,y+5,x,y+21,'#899ca7',1.4)
  rect(x,y+8,4.95*gain,10,mint if gain>0 else coral)
 if idx>=2:ln(40,y+31,1360,y+31)
for x in [340,850]:ln(x,425,x,850,'#d1dce7')
txt(41,879,'기존 두 행은 κ_s = 7.309를 사용했습니다.  그 아래는 각 기법에 R5 추정값을 적용했습니다.  κ_r = 6.98은 모든 조건에서 같습니다.',17,slate)
txt(41,911,'P는 기존 보정, S는 벤치 자가보정입니다.  숫자 0.8과 1.2는 최소 경로 간격(탭)을 뜻합니다.  반올림 전 값으로 감소율을 계산했습니다.',17,slate)
z.end('05_B_C2_comparison.png')
p=pd.read_csv(out/'02_C6_R5_kappa_paired.csv').query('model=="M5" and run=="C2" and basis=="R2" and method.str.contains("ContTpl")').sort_values('seed')
z.init(625)
z.title('C2     /     ContTpl     ·     M5     ·     R2','C2 위치 오차가 줄어든 시드는 비교 기준에 따라 달라집니다','같은 초기값에서 기준 위치 RMSE와 ContTpl(κ_s = 14.022)의 차이를 계산했습니다.  양수일수록 개선 폭이 큽니다.')
z.legend(1169,40)
for i,(key,label) in enumerate([('fixed_same','기존 ContTpl'),('C6_PRIMARY','기존 C6 PRIMARY')]):
 vals=p['drop_vs_'+key+'_xy_rmse_cm']
 x=78+i*666
 rect(x-40,177,648,53,'#eef4f9',4)
 txt(x-25,202,label+' 대비',21,navy,True)
 txt(x+586,202,f'{(vals>0).sum()} / 20개 개선',20,blue,True,'right')
 zero=366;step=62
 assert vals.max()<1.9 and vals.min()>-3
 for tick in [1,0,-1,-2]:
  y=zero-tick*step
  txt(x-6,y,str(tick),17,muted,False,'right',True)
  ln(x+3,y,x+595,y,'#8b9ca9' if tick==0 else line,1.5 if tick==0 else 1)
 for k,(seed,d) in enumerate(zip(p.seed,vals)):
  xp=x+18+k*29.55
  rect(xp-8,zero,16,-d*step,mint if d>0 else coral)
  txt(xp,557,str(seed),15,muted,False,'center',True)
 txt(x+297,596,'초기화 시드 번호  ·  세로축 단위 cm',18,slate,True,'center')
z.end('06_C2_position_by_seed.png')

