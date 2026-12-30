from pathlib import Path
import pymupdf as f, re, io, json
from matplotlib import mathtext, rcParams
from matplotlib.font_manager import FontProperties
rcParams.update({'mathtext.fontset':'stix','pdf.fonttype':42})
out=Path(__file__).resolve().parent/'render'
if Path(__file__).resolve().parent.name=='lane30':out=Path(__file__).resolve().parents[2]/'outputs'
base=Path(__file__).resolve().parent
D=f.open()
F={k:f.Font(fontfile='C:/Windows/Fonts/'+v+'.ttf') for k,v in {'t':'times','b':'timesbd','s':'arial','h':'arialbd','k':'malgun','j':'malgunbd'}.items()}
def rgb(s):return tuple(v/255 for v in bytes.fromhex(s))
navy=rgb('132E45');ink=rgb('1D3549'); muted=rgb('476277'); teal=rgb('007163');blue=rgb('195894');rust=rgb('A94617');bg=rgb('EBF5F2');grey=rgb('F2F5F8');rule=rgb('C8D7DE');white=(1,1,1)
W=511;L=42;R=553
def line(y,x=L,r=R,c=rule,l=.65):p.draw_line((x,y),(r,y),color=c,width=l)
def box(x,t,w,h,c): p.draw_rect(f.Rect(x,t,x+w,t+h),fill=c,color=None)
def width(s,sz,ft):return F[ft].text_length(str(s),fontsize=sz)
def T(x,y,s,sz=10,ft='k',c=ink,align='l'):
 s=str(s);ww=width(s,sz,ft)
 x=x-ww*(1 if align=='r' else .5 if align=='c' else 0)
 if x+ww>558 or x<35:print('page edge',len(D),x,ww,s)
 if any(not F[ft].has_glyph(ord(z)) for z in s):print('glyph',ft,' '.join({z for z in s if not F[ft].has_glyph(ord(z))}))
 p.insert_text((x,y),s,fontsize=sz,fontname='M'+ft,color=c)
def wrap(s,w,sz,ft):
 res=[];cur=''
 for word in s.split():
  nxt=(cur+' '+word).strip()
  if width(nxt,sz,ft)>w and cur:res.append(cur);cur=word
  else:cur=nxt
 if cur:res.append(cur)
 return res
def P(y,s,w=W,x=L,sz=10.1,ld=16.8,ft='k',c=ink,limit=812):
 v=wrap(s,w,sz,ft)
 for tmp in v:T(x,y,tmp,sz,ft,c);y+=ld
 if y-ld>limit: print('OVERFLOW',len(D),round(y-ld,1),limit,s[:22])
 return y
def page(section,title):
 global p
 p=D.new_page(width=595,height=842)
 for key,z in F.items():p.insert_font(fontname='M'+key,fontbuffer=z.buffer)
 T(42,34,'PALO    /    UWB HEADING    /    WCL ANALYSIS',8.3,'h',blue)
 T(R,34,section,8.3,'h',muted,'r');line(46,c=navy,l=1)
 T(42,86,title,20,'j',navy)
 line(802);T(42,820,'PALO   ·   중심선 밖 정지 회전 측정     /     2026. 12. 30.',8,'k',muted);T(R,820,f'{len(D):02}    /    04',8.4,'h',muted,'r')
def H(y,s):T(L,y,s,12.2,'j',teal)
def call(y,h,title,text,sz=10):
 box(L,y,W,h,bg);box(L,y,3,h,teal);T(56,y+20,title,10.8,'j',teal);P(y+39,text,W-29,56,sz,15.5,'k',ink,y+h-6)
def table(t,ww,heads,rows,hh=34,fs=9.4,hi=(),num=(),left=42):
 assert sum(ww)<=512
 x=left;box(x,t,sum(ww),24,navy)
 for i,a in enumerate(heads):
  T(x+ww[i]-7 if i in num else x+7,t+16,a,8.9,'j',white,'r' if i in num else 'l')
  x+=ww[i]
 t+=24
 for j,row in enumerate(rows):
  hei=hh[j] if isinstance(hh,list) else hh
  if j in hi:box(left,t,sum(ww),hei,bg)
  elif j%2==1:box(left,t,sum(ww),hei,grey)
  x=left
  for i,a in enumerate(row):
   ft='j' if i==0 or j in hi else 'k'; col=teal if j in hi else ink
   vv=wrap(a,ww[i]-13,fs,ft)
   if len(vv)*13.3>hei:print('tall',len(D),a)
   for k,s in enumerate(vv):
    if width(s,fs,ft)>ww[i]-10:print('wide cell',len(D),a)
    T(x+ww[i]-7 if i in num else x+7,t+hei*.5+3.4+(k-.5*(len(vv)-1))*13.3,s,fs,ft,col,'r' if i in num else 'l')
   x+=ww[i]
  t+=hei;line(t,left,left+sum(ww),l=.35)
 return t
def link(x,y,s,url,ft='s',size=9.2):
 T(x,y,s,size,ft,blue);w=width(s,size,ft)
 p.insert_link({'kind':f.LINK_URI,'uri':url,'from':f.Rect(x,y-size-2,x+w,y+2)})
def panel(file,x,y,w):
 d=f.open(base/(file+'.pdf'));hh=w*d[0].rect.height/d[0].rect.width
 p.show_pdf_page(f.Rect(x,y,x+w,y+hh),d,0)
def eq(t,s,h=23):
 b=io.BytesIO();mathtext.math_to_image('$'+s+'$',b,prop=FontProperties(size=14),format='pdf',dpi=180)
 f1=f.open(stream=b.getvalue(),filetype='pdf');rect=f1[0].rect;w=h*rect.width/rect.height
 if w>490:h*=490/w;w=490
 x=297.5-w/2
 p.show_pdf_page(f.Rect(x,t,x+w,t+h),f1,0)
def note(y,s,mx=789):return P(y,s,sz=9,ld=14.4,c=muted,limit=mx)



import pandas as pd,numpy as np
out.mkdir(exist_ok=True)
page('01    /    FINDINGS','좌우 차선에서는 유효 편파축이 적게 변한다')
call(106,82,'WCL의 주 모델은 기존 중심선 22점으로 보정한 E로 설정했다.',
'같은 종방향 위치에서 좌우로 이동하면 앵커에서 본 방위각은 크게 바뀐다. 그러나 관측된 전력차의 유효축은 11쌍 모두 방위각 변화보다 0°에 가까웠다. 복도 길이 방향으로는 축이 달라져 종방향 보정을 유지한다.')
panel('pair_axes',L,201,W)
note(411,'왼쪽은 R5 중심선과 새 정차점에서 독립적으로 구한 축이다. 오른쪽은 같은 번호의 좌우 차이를 나타낸다. 실선 W와 점선 R은 비교 기준이며, 유효축은 안테나 설치각과 구분한다.')
H(465,'좌우 차선의 축 변화를 어느 가정이 더 잘 설명하는가')
table(481,[164,52,77,77,70,71],['분석 대상','쌍','W 오차','R 오차','β 추정','W 우세'],[
 ['전체 P001~P011','11','4.60°','34.95°','0.040','11 / 11'],
 ['평균 수평거리 0.5 m 이상','10','4.81°','23.81°','0.071','10 / 10'],
 ['양쪽 모두 전후 차이 5 cm 이내','7','3.58°','15.75°','-0.006','7 / 7']],hh=28,fs=9.1,hi=(0,),num=(1,2,3,4,5))
P(612,'각 정차점에서 s = c + a cos(2ψ) + b sin(2ψ)를 맞추고 χ = atan2(b, a) / 2를 구했다. 각도 차이는 A1에서 A2를 뺀 값이다. W는 Δχ = 0, R은 Δχ = Δφ를 예측한다. 위 오차는 축 차이를 180° 주기로 접어 계산한 각도 RMSE다. 로봇의 헤딩 추적 오차는 4쪽에 따로 제시한다.',sz=9.8)
P(682,'β는 Δφ에 대한 Δχ의 원점 통과 회귀 기울기다. 11쌍을 2만 번 재표집한 95% 백분위 구간은 -0.064~0.154다. 한 쌍씩 빼면 0.003~0.071이다. 위치별 편미분이나 다른 환경의 공통 상수로 해석할 수 없다.',sz=9.8)
note(753,'두 차선이 겹치는 구간은 앵커를 기준으로 u < 0인 한쪽뿐이다. 반경 차이는 최대 6.5 cm이며 P011을 빼면 2.2 cm다. 횡방향 차이가 완전히 없다는 주장이나 전 공간에서의 절대 헤딩 식별은 이 결과의 범위를 벗어난다.')
page('02    /    DATA AUDIT','35곳에서 회전을 마쳤고 24곳에서 전 방향을 수신했다')
panel('station_map',L,106,W)
table(274,[93,59,78,96,94,91],['차선','지점','계획 자세','유효 수신 ≥ 1','주 분석 자세','RF 관측 수'],[
 ['A1 왼쪽','24','864','827','793','22,470'],['A2 오른쪽','11','396','391','382','10,938'],['계','35','1,260','1,218','1,175','33,408']],hh=25,hi=(2,),num=(1,2,3,4,5))
P(395,'각 지점에서 10° 간격으로 36방향을 측정했다. 완료된 경로의 태그 결과 36,000건 중 34,097건이 유효했다. 자세당 10건 이상, ABA와 BAB 모두 수신, RF 상태 COMPLETE 또는 PARTIAL, 기준각 출처 ANCHOR 또는 LIDAR를 요구했다. 17곳은 36방향 모두 이 조건을 충족했다. A1 P024는 16방향만 남았다.',sz=9.6)
H(463,'원본 무결성과 재시도 처리')
P(487,'34개 tar 전체의 외부 SHA-256이 일치했다. 33개 tar의 Pi 목록 66,537개도 누락과 불일치가 없었다. 목록 밖 1,210개와 개별 목록이 없는 P001 단독 tar 2,652개는 tar 단위로 확인했다. 중복 사본 2개를 합치고 고유 시도 40개 중 중단된 5개를 제외했다.',sz=9.6)
P(548,'내부 실행 경로와 종방향 좌표에 따라 p009b를 P009~012, p013을 P013~024로 연결했다. P012와 P013의 간격은 40.5 cm여서 일률적으로 30 cm를 더하지 않았다. A1 P012·P020과 A2 P008·P010은 재시도본을 썼다. A2 P010의 첫 시도는 33방향에서 중단됐고 재개본은 36방향을 마쳤다.',sz=9.6)
H(616,'좌표 검증과 한계')
P(640,'양쪽 평면 벽을 LiDAR로 다시 맞춘 차선 y 중앙값은 A1 +0.295 m, A2 -0.311 m였다. A2 P006~009에서는 벽이 들어간 구간 때문에 원래 횡좌표가 중심선 부근으로 튀었다. A2 P008의 앞뒤 벽 위치 추정치는 89.9 cm 차이가 나 표본이 많은 뒤쪽 벽을 사용했다.',sz=9.6)
P(701,'전후 종방향 차이는 22곳이 5 cm 이내였고, A1 P009가 12.4 cm였다. 나머지 12곳에는 유효한 비교값이 없었다. A1 P009와 A2 P008을 함께 빼면 E의 전력차 RMSE는 0.2698로, 전체 0.2663과 가깝다.',sz=9.6)
note(758,'지도상 앵커 좌표 (5.3586, 0.0156) m와 복도 길이 12.258 m는 기존 R5 기준이다. 캠페인 사이 설치각의 동일성이나 정차점의 절대 위치를 독립적인 측량 장비로 확인하지는 않았다.')
page('03    /    MODEL CHECK','중심선 보정이 새 차선의 전력차를 예측하는가')
panel('two_sweeps',L,108,W)
note(282,'점은 실제 자세별 정규화 전력차, 선은 해당 지점만으로 맞춘 2차 조화항이다. P010은 방위각이 49.6° 달라졌고 축 차이는 10.9°로 가장 컸다. 아래 예측 점수에는 이 지점별 적합값을 쓰지 않았다.')
H(334,'기존 R5 계수 동결 후 평가한 전력차 RMSE')
table(349,[75,181,64,63,61,67],['모델','사용한 정보','전체','A1','A2','범위 내'],[
 ['D','전체에 동일한 계수 한 세트','0.3286','0.3190','0.3476','0.3029'],
 ['D′','축만 종방향으로 보정','0.2765','0.2906','0.2449','0.2643'],
 ['E','세 계수를 종방향으로 보정','0.2663','0.2798','0.2358','0.2581'],
 ['W','같은 반경에서 유효축 유지','0.2865','0.2915','0.2757','0.2732'],
 ['R','W의 축을 방위각만큼 회전','0.4920','0.4810','0.5141','0.5040']],hh=25,fs=9.1,hi=(2,),num=(2,3,4,5))
note(517,'전체 1,175자세에 동일 가중치를 줬다. 범위 내는 R5의 종방향 보정 범위 안에 든 30곳 1,051자세다. W와 R은 +r과 -r에서 보간한 계수를 평균해 쓴다. 전력차 s = (P_A - P_B) / (P_A + P_B)는 무차원이다.')
P(566,'D에서 D′로 바꾸면 RMSE가 15.8% 줄고, E까지 적용하면 D 대비 19.0% 줄었다. E는 D보다 35곳 중 28곳에서, D′보다 22곳에서 오차가 작았다. E의 전체 설명력 R²는 0.8115다. RF 상태가 COMPLETE인 981자세로만 평가해도 D, D′, E 순서로 0.3077, 0.2702, 0.2545였다.',sz=9.6)
H(633,'추가 보정이 필요한지 확인한 세 가지 비교')
P(658,'① 각 지점에서 10°씩 교대로 학습과 평가 각도를 바꿨다. 상수항, 2차까지, 4차까지의 오차가 0.6135, 0.2475, 0.2508이어서 2차까지만 유지했다.',sz=9.6)
P(703,'② 종방향 좌표 대신 부호를 붙인 수평거리를 쓴 모델은 0.2658로 E와 비슷했다. 기존 주행 8건에서 기록별 전력차 MSE를 평균한 뒤 제곱근을 취하면 E 0.2363, 부호 거리 0.2414였다.',sz=9.6)
P(748,'③ 새 차선 보정값을 추가한 뒤 같은 번호를 양쪽에서 동시에 뺐다. 양옆 지점이 남는 31곳 1,068자세에서 E는 0.2666, 차선 보정 모델은 0.2776이었다. 보정점을 늘려도 새 위치의 오차는 줄지 않았다.',sz=9.6)
page('04    /    REPLAY AND SETTINGS','주행 재실행과 최종 관측식')
P(119,'기존 8개 주행 기록에서 초기값 20개와 5개 모델을 조합해 800회 재실행했다. 같은 거리 관측, 운동 입력, 분산과 게이트를 적용했다. 1초 간격으로 RMSE를 구하고 기록 안에서 20개 초기값의 중앙값을 취한 뒤 8건을 동일 가중 평균했다.',sz=9.7)
z=pd.read_csv(base/'track_medians.csv')
keys=['B','D','Dprime','E','rails']
m=z.pivot(index='drive',columns='arm',values='head_deg')[keys]
rows=[]
for n,lab in [('Loop','Loop'),('B','Box'),('b_seam055','Seam'),('Zigzag','Zigzag'),('c2orig','C2-orig'),('c2a','C2-a'),('c2s','C2-s'),('c2t','C2-t')]:
 rows.append([lab]+[f'{q:.2f}°' for q in m.loc[n]])
rows+=[['평균 헤딩']+[f'{q:.2f}°' for q in m.mean()],['평균 위치']+[f'{q:.2f} cm' for q in z.groupby('arm').xy_cm.mean().loc[keys]]]
table(172,[100,92,77,76,75,91],['기록','B 거리 추가','D','D′','E','E + 차선'],rows,hh=21.4,fs=9.1,hi=(8,9),num=(1,2,3,4,5))
P(436,'E는 B보다 8건 모두에서, D와 D′보다 각각 7건에서 헤딩 오차가 낮았다. Box에서는 D′가 E보다 좋았다. 차선 추가 모델의 평균은 E보다 0.042° 낮았으나 개선은 3건뿐이었다. 주행 유효 표본의 약 61%가 앵커 기준 횡거리 0.35 m를 넘어 차선 보정의 외삽 효과가 섞인다.',sz=9.7)
H(504,'설정 파일과 예측 함수')
eq(518,r'h_s(u,\psi)=c(u)+a(u)\cos(2\psi)+b(u)\sin(2\psi)',19)
P(564,'앵커 기준 종방향 u와 횡방향 v는 m, 헤딩 ψ는 rad로 입력한다. 22개 기준점의 계수를 각각 선형 보간한다. u가 [-3.3137, 3.0530] m를 벗어나면 끝값을 유지하고 범위 이탈 표시를 반환한다. 이때 종방향 미분은 0이다. v는 관측 분산의 거리 계산에만 사용한다.',sz=9.6)
P(626,'final_model.json에 계수와 EKF 설정을 담았다. predict.py는 s, [u, v, ψ]에 대한 미분, 관측 분산과 범위 표시를 반환한다. 기존 주행 좌표계의 앵커는 (3.310906, 0.009886) m다. 입력 좌표에 따라 해당 앵커를 먼저 빼야 한다. 실제 로봇의 설정은 변경하지 않았다.',sz=9.6)
call(685,94,'논문에서 주장할 수 있는 범위',
'이 복도와 설치 조건에서 좌우 차선의 방위각 차이는 유효축에 작게 반영됐다. 중심선에서 보정한 전력차 관측을 거리와 상대운동에 추가한 결과 초기 정렬 후 헤딩 추적 오차가 감소했다. 전력차는 180° 주기라 한 번의 관측으로 임의의 초기 헤딩을 유일하게 복원할 수 없다.',9.5)
D.subset_fonts()
dest=out/'PALO-A1A2-validation.pdf'
D.save(dest,garbage=4,deflate=True)
D.close()
d=f.open(dest)
for i,page in enumerate(d):
 page.get_pixmap(matrix=f.Matrix(1.05,1.05)).save(base/f'check{i}.png')
 print(i,len(page.get_text()))
