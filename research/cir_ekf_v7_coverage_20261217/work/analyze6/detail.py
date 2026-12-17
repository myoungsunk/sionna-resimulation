from plots import *
def details():
 t=csv(out/'EKF_by_drive.csv').query("basis=='R2' and model=='M5' and segment=='full'").set_index(['run','method','regime'])
 start(1112,4,'R13 + R30   /   EKF     ·     R2    M5','기법과 관측 분산 조건에 따른 8개 주행의 방위·위치 RMSE 감소율',
       '각 칸은 C6 PRIMARY 대비 감소율(%)  ·  같은 주행에서 초기화 시드 20개의 중앙값 비교  ·  색의 기준은 두 표에서 동일')
 xs=[260+i*96 for i in range(8)]
 for k,(field,title) in enumerate([('head_gain_pct','방위 RMSE'),('xy_gain_pct','위치 RMSE')]):
  by=140+k*460
  tx(28,by,title,15,navy,True)
  for cx,rr in [(308,'R13'),(692,'R30')]:ct(cx,by,rr,12.6,sub,True)
  tx(29,by+26,'기법',12,sub,True);ct(176,by+26,'분산',12,sub,True)
  for i,x in enumerate(xs):
   ct(x,by+26,labels[i],11.5,sub,True)
   line(x-46,by+12,x+46,by+12,rule)
  for i,j in enumerate(order):
   cy=by+72+i*67
   label=names[i].replace('AdaptW','AW').replace('v6  ','v6 ').replace('v5  ','v5 ')
   tx(28,cy,label,10.3,gaincol if j==4 else navy,True)
   for ko,(cond,name) in enumerate(zip(reg,['기법별','고정','비율'])):
    y=cy+21*(ko-1)
    ct(176,y,name,10.2,sub,ko==1)
    for x,r in zip(xs,runs):
     val=t.loc[(r,ms[j],cond),field]
     tile(x,y,93,19.5,val,36,10.65,False)
   line(28,cy+33.5,1028,cy+33.5,rule,.55)
  line(404,by+12,404,by+441,navy,.65)
 tx(28,1056,'기법별 = C6_matched     ·     고정 = C7_fixed (PRIMARY 분산)     ·     비율 = C6_kratio (기법별 분산과 R5의 κs 비율)',12,sub)
 tx(28,1083,'AW = AdaptW     ·     RX = RXBackoff     ·     SNR = SNRBackoff     ·     감소율의 절댓값이 36% 이상이면 가장 진한 색으로 표시했습니다.',11.8,sub)
 finish('04_EKF_all_drives')
if __name__=='__main__':details()
