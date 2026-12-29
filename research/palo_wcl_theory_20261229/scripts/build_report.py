from pathlib import Path
import pymupdf as f, re, io, json
from matplotlib import mathtext, rcParams
from matplotlib.font_manager import FontProperties
rcParams.update({'mathtext.fontset':'stix','pdf.fonttype':42})
proj=Path(__file__).resolve().parents[1]
out=proj/'rendered'
out.mkdir(exist_ok=True)
base=proj/'figs'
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
 line(802);T(42,820,'PALO   ·   주행 데이터 재실행     /     2026. 12. 29.',8,'k',muted);T(R,820,f'{len(D):02}    /    07',8.4,'h',muted,'r')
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



page('01    /    MAIN RESULT','위치별로 보정할 핵심은 최대 응답 방향이다')
call(108,82,'한 앵커의 거리만으로 구분되지 않는 회전을 편파 전력차로 제약할 수 있다.',
'공통 헤딩 모델에서 최대 응답 방향만 위치별로 바꿔도 헤딩 RMSE가 4.82°에서 3.14°로 줄었다. 세 계수를 모두 보정한 모델은 2.94°였다. 이 차이를 기준으로 본문에 필요한 분석을 추렸다.')
H(222,'연속 주행에서 필터 설정을 고정하고 관측식만 바꾼 결과')
table(236,[62,223,78,74,74],['조건','사용한 정보','헤딩 RMSE','위치 RMSE','E가 우세'],[
['A','바퀴 변위와 자이로를 이용한 추측항법','9.96°','35.47 cm','8 / 8'],
['B','A + 단일 앵커 거리','8.02°','27.57 cm','8 / 8'],
['C','B + 위치별 평균 전력차','9.03°','32.63 cm','8 / 8'],
['D','B + 모든 위치에서 같은 헤딩 응답','4.82°','15.77 cm','7 / 8'],
['E','B + 위치별 헤딩 응답','2.94°','13.03 cm','-']],hh=29,hi=(4,),num=(2,3,4))
note(424,'오른쪽 열은 E의 헤딩 RMSE가 더 작은 기록 수다. 각 기록에서 20개 초기값의 RMSE 중앙값을 구하고, 기록 8개의 중앙값을 동일 가중으로 평균했다. E가 D보다 나빴던 기록은 B_box였다(4.04° 대 3.43°).')
H(478,'WCL 본문에 넣을 우선순위')
table(490,[85,200,226],['우선순위','어떤 의문을 해결하는가','권장 구성'],[
['1  핵심 수식','거리로 볼 수 없는 회전에 전력차가 어떻게 반응하는가','공통 회전 미분과 180° 모호성. 위치 전용 C도 회전에 반응한다는 조건을 명시한다.'],
['2  핵심 그림','위치별로 보정할 물리량은 무엇인가','최대 응답 방향의 위치별 변화와 D, 방향만 보정한 모델, E의 대응 비교를 싣는다.'],
['3  핵심 표','효과가 필터나 거리 발산에 좌우되는가','A~E와 방향만 보정한 조건을 함께 싣고, Loop 계열을 제외한 수치를 한 줄로 덧붙인다.'],
['4  여유 시','다른 회전 후보를 실제로 구분하는가','30초 후보 비교와 잔차 상관을 간략히 제시한다. 전체 정보량 표와 장착각 결과는 보류한다.']],hh=[46,46,46,46],fs=9.2,hi=(1,))
note(726,'동일 경로를 묶고 Loop 계열을 제외한 다섯 경로에서도 B 5.70°, D 5.20°, 방향만 보정 3.15°, E 2.77°였다. Loop와 B_box, Zigzag와 c2orig를 각각 묶었다. 기존 복도 기록의 사후 분석으로 다른 장소의 재현성은 남아 있다.')
link(42,782,'Source  /  GitHub  ·  replay  a548dec0','https://github.com/myoungsunk/sionna-resimulation/tree/a548dec032d959b2004e0b2a95752a7ee2201c7e/research/palo_ae_replay_20261229')
T(553,782,'분석 기준일  2026. 12. 29.',8.6,'k',muted,'r')
page('02    /    STAGES 1 & 3     ·     ROTATION','위치를 고정한 헤딩 변화와 공통 회전의 차이')
P(118,'앵커를 원점으로 두고 복도 종방향과 횡방향 좌표를 u, v로 쓴다. 전력차는 두 첫 경로 전력의 차를 합으로 나눈 값이다. 각도는 미분할 때 라디안으로 두며, χ는 응답이 최대인 방향이다.')
eq(161,r'h(u,\psi)=c_0(u)+a(u)\cos 2\psi+b(u)\sin 2\psi=c_0(u)+\eta(u)\cos 2(\psi-\chi(u))',16)
eq(194,r'\eta=\sqrt{a^2+b^2},\qquad \chi=\frac{1}{2}\operatorname{atan2}(b,a),\qquad h_\psi=-2\eta\sin 2(\psi-\chi)',27)
H(255,'명제  |  단일 앵커에 대한 공통 회전의 국소 식별 조건')
P(278,'궤적 전체를 앵커 주위로 α만큼 돌리고 헤딩에도 α를 더하면 각 시점의 거리와 상대 운동은 유지된다. 이 변환을 미분한 방향은 (-v, u, 1)이다. 편파 관측의 해당 방향 미분은 다음과 같다.')
eq(325,r'g=\left.\frac{\mathrm{d}h(R_\alpha [u,v]^\mathsf{T},\,\psi+\alpha)}{\mathrm{d}\alpha}\right|_0=-v h_u+u h_v+h_\psi',34)
P(387,'거리와 상대 운동으로 이루어진 선형화 행렬의 영공간이 이 회전 한 방향일 때, 추가 관측 중 한 행이라도 g가 0이 아니면 결합 행렬의 영공간은 사라진다. 다른 미관측 방향이 남아 있다면 추가 검토가 필요하다.')
P(435,'이 연구의 1차원 보정에서는 횡방향 미분을 0으로 둔다. C는 직접 헤딩 항이 0이어도 위치 항 -v hᵤ로 공통 회전에 반응한다. D는 헤딩 항만 남고, E에서는 두 항이 더해지거나 상쇄된다.'.replace('hᵤ','h_u'))
H(493,'수치 랭크가 같을 때 구별할 지표')
eq(510,r'W=K^{-1/2}[\,q_\alpha\ \ Q_\xi\,]=[\,w_\alpha\ \ W_\xi\,],\qquad J_{\alpha|\xi}=\Vert(I-W_\xi W_\xi^\dagger)w_\alpha\Vert^2',23)
P(558,'기준 궤적의 상대 형상을 고정하고 공통 회전, 평면 이동 두 축, 자이로 및 거리 바이어스를 선형화했다. 거리와 편파의 오차 상관을 각각 반영한 뒤 나머지 네 변수가 설명할 수 있는 회전 성분을 제거했다.')
table(610,[122,93,101,99,96],['30초 구간 중앙값','B','C','D','E'],[
['수치 랭크','4','5','5','5'],['제거 전 (1/rad²)','0','1.110','74.461','84.685'],['제거 후 (1/rad²)','0','0.0203','17.826','16.730']],hh=26,num=(1,2,3,4),hi=(2,))
note(738,'전체 8개 기록 및 181개 30초 구간에서 같은 랭크를 확인했다. 전체 기록의 상대 특잇값 문턱을 0.0001부터 0.00000001까지 바꿔도 같았다. 정보량은 고정 공분산과 참조 형상을 가정한 국소 진단값이다. 실제 필터의 과정 잡음이나 초기 분포를 포함한 절대 오차 하한으로 해석할 수 없다.')
page('03    /    STAGE 2     ·     CALIBRATION','전력 측정에서 헤딩 민감도까지')
P(119,'정지 측정 26회에서 물리 위치 22곳, 자세 895개를 맞췄다. 원자료가 제외한 1자세를 빼고 시뮬레이션과 공통인 894자세를 비교했다. 경로 시뮬레이션은 보관된 값을 사용했다.')
table(162,[160,99,127,125],['응답 모델','전력차 RMSE','최대 기울기 중앙값','3계수 잔차 중앙값'],[
['이상적인 직교 편파','0.3604','2.000','0.0000'],
['FFD 패턴, 직접파','0.3226','1.918','0.1009'],
['레이 트레이싱, 직접파','0.3205','1.880','0.1252'],
['레이 트레이싱, 전체 경로','0.3244','1.878','0.1225'],
['실측 응답','-','1.706','0.2046']],hh=23,hi=(4,),num=(1,2,3))
note(324,'기울기는 rad당 전력차 변화다. 마지막 열은 위치별 3계수 적합 RMSE의 중앙값이다. 전체 경로 모델의 첫 경로 전력차는 이 비교에서 직접파 모델보다 실측에 더 가까워지지 않았다.')
panel('static',42,364,511)
P(557,'왼쪽은 횡방향 위치를 0으로 두고 계산한 기울기 제곱과 분산의 비다. 오른쪽은 한 위치씩 보정에서 제외하고 그 위치의 실제 전력차가 기준 방향과 ±10° 후보 중 기준 방향을 더 지지한 비율이다.')
H(614,'위치 보간과 측정 잡음의 영향을 분리했다')
P(637,'양끝 위치를 뺀 835자세에서 공통 계수의 전력차 RMSE는 0.3071, 1차원 보간은 0.2468이었다. 상대 기울기 네 구간의 자세 수는 139, 136, 172, 388개다. 종방향 위치 오차 표준편차를 0, 10, 20, 50 cm로 가정하면 주행 중 평균 헤딩 정보량은 각각 28.76, 27.14, 24.14, 17.01로 감소했다.')
note(710,'포트별 원시 첫 경로 전력 26,090건을 선형 전력으로 변환해 공분산을 전파했다. 자세별 표준편차의 중앙값은 전파식 0.0886, 원시값 0.0898, 기존 보정값 0.0701이었다. 동일 표본에서 확인한 전파식의 일관성이다. 전환 순서 ABA와 BAB 간 평균 전력차 차이의 절댓값 중앙값은 0.0195였다.')
note(768,'2차원 FFD에서 1차원 모델이 생략한 횡방향 성분의 RMS는 기록별 0.147~0.235였다. 복도 밖 확장 시 확인할 항이다.')

page('04    /    STAGES 4 & 5     ·     FINITE ROTATION','실제 전력차가 잘못된 회전 후보를 구분하는가')
P(118,'각 구간의 기준 궤적을 앵커 주위로 일정 각도만큼 회전한 뒤, 실제 관측이 두 후보 중 어느 쪽과 더 잘 맞는지 비교했다. 기준 잔차를 e, 후보와 기준의 예측 차를 d, 편파의 오차 공분산을 K로 쓴다.')
eq(162,r'M=d^{\mathsf{T}}K^{-1}d-2e^{\mathsf{T}}K^{-1}d,\qquad P(M>0)=\Phi\left(\frac{\sqrt{d^{\mathsf{T}}K^{-1}d}}{2}\right)',35)
note(217,'M은 후보의 잔차 제곱합에서 기준의 잔차 제곱합을 뺀 값이다. 오른쪽 식은 d가 0이 아니고 잔차가 영평균 가우스일 때 성립한다. 실측은 두 부호를 각각 비교하고 동률을 0.5로 처리했다.')
panel('information',42,255,511)
table(446,[129,74,74,74,74,86],['30초 기준 선호율','±3°','±5°','±10°','±20°','180°'],[
['C  위치 전용','48.0%','50.3%','50.9%','52.3%','46.9%'],
['D  공통 헤딩','58.7%','63.6%','71.0%','83.8%','50.0%'],
['E  위치별 헤딩','57.2%','63.5%','73.8%','88.1%','81.9%'],
['E  가우스 예측','60.9%','67.4%','79.9%','92.2%','80.4%']],hh=24,hi=(2,),num=(1,2,3,4,5))
note(589,'5, 10, 30, 60초의 완전한 구간 수는 각각 1,105, 550, 181, 88개다. 왼쪽 그림은 전체 구간 중앙값이다. 오른쪽과 표는 각 주행에서 선호율을 구한 뒤 기록별로 같은 가중치를 줬다.')
H(643,'고정 위치에서 180° 모호성은 그대로다')
P(667,'위치를 고정하고 헤딩만 180° 바꾸면 모든 조건에서 예측이 동일하다. 표의 81.9%는 위치까지 반대편으로 옮겼을 때 나온 값이다. 위치에 따른 응답의 비대칭을 활용한 결과이며 전 방향 절대 헤딩을 복원했다는 근거로 쓸 수 없다.')
note(741,'상관 보정 없이 계산한 E의 ±10° 선호율은 73.4%였다. 가우스 예측은 30초에 79.9%, 60초에 86.8%로 실제 73.8%, 76.4%를 웃돌았다. 이 비율은 알려진 두 가설 사이의 비교이며 온라인 추정 성공률과 구분한다.')
page('05    /    MECHANISM     ·     FACTORIAL REPLAY','최대 응답 방향을 바꾸면 무엇이 달라지는가')
P(118,'보정 위치마다 상수항, 진폭, 최대 응답 방향을 공통값 또는 위치별 값으로 설정했다. 총 8개 조합으로 정지 교차검증과 연속 주행을 재실행했다. 아래 그림에서 얇은 선 하나가 한 주행이다.')
panel('mechanism',42,155,511)
table(340,[148,95,91,90,87],['위치별로 바꾼 항','정지 전력차','주행 전력차','헤딩 RMSE','위치 RMSE'],[
['없음  D','0.3071','0.2999','4.82°','15.77 cm'],
['상수항','0.3032','0.2888','4.92°','16.02 cm'],
['진폭','0.2962','0.2745','4.91°','15.58 cm'],
['최대 응답 방향','0.2648','0.2648','3.14°','14.26 cm'],
['상수항 + 진폭','0.2924','0.2740','5.28°','16.47 cm'],
['상수항 + 방향','0.2615','0.2512','3.09°','14.08 cm'],
['진폭 + 방향','0.2502','0.2350','2.76°','13.01 cm'],
['전체  E','0.2468','0.2333','2.94°','13.03 cm']],hh=22,hi=(3,6,7),num=(1,2,3,4))
note(558,'전력차 열은 835자세의 위치별 교차검증 RMSE와 주행 참조 자세에서의 기록별 RMSE 평균이다. 보정점 사이에서 a, b를 선형 보간하면 진폭도 조금 바뀐다. 진폭을 전 구간에서 고정하고 방향만 보간해도 3.142°로 D보다 8개 기록 모두에서 개선됐다. 22개 보정점에서 최대 응답 방향은 -24.98°에서 +15.56°까지 변했다.')
H(623,'각도 변화와 구분하기 어려운 잔차가 줄었다')
eq(638,r'\widehat{\delta\alpha}_{\mathrm{lin}}=\frac{g^{\mathsf{T}}K^{-1}e}{g^{\mathsf{T}}K^{-1}g}',35)
P(698,'다른 변수를 고정한 국소 근사에서 전력차 잔차가 모방하는 회전량의 절댓값 중앙값은 D 12.82°, E 4.02°였다. 181개 중 142개 구간에서 작아졌다. 이 진단은 D와 E의 정보량이 비슷해도 필터 오차가 달라질 수 있는 이유를 보여준다.')
note(756,'진폭과 방향만 바꾼 2.76°는 사후 비교에서 얻은 최솟값이다. 기본 모델의 위치별 방향을 사용한 효과는 상수항과 진폭의 네 설정에서 모두 관찰됐다. 독립 검증 전에는 E를 주 결과로 유지하는 편이 타당하다.')
page('06    /    STAGES 5 & 6     ·     FILTER VALIDATION','정보량은 실제 헤딩 개선을 얼마나 예측하는가')
P(118,'EKF의 편파 갱신 전 공분산을 P, 전력차 관측의 기울기를 H, 혁신 분산을 S라고 하자. 수락한 갱신의 예측 분산 감소량과 기준 헤딩에 대한 실제 제곱오차 감소량을 같은 시점에서 비교했다.')
eq(160,r'\Delta P_{\psi\psi}=\frac{(P_{\psi u}h_u+P_{\psi\psi}h_\psi)^2}{S},\qquad S=HPH^{\mathsf{T}}+R_s',31)
panel('covariance',42,205,511)
P(397,'첫 시차의 실측 잔차 상관은 0.813, 모델은 0.760이었다. E의 30초 회전 정보량을 독립 관측으로 합산하면 상관을 반영한 값의 약 16배였다. 이는 구간별 비율의 중앙값이며 다른 변수를 제거하기 전의 값이다.')
H(457,'연속 주행과 30초 재시작의 결론을 나눴다')
table(470,[164,104,101,142],['B 대비 E의 RMSE 감소','상관 중앙값','양의 상관','해석'],[
['30초마다 초기화','0.348','8 / 8','구간 자체의 기여'],
['전체 주행을 이어서 평가','0.126','5 / 8','이전 상태와 오차도 반영']],hh=27,num=(1,2),hi=(0,))
note(570,'각 주행 안에서 30초 구간의 유효 회전 정보량과 초기값을 맞춘 RMSE 차이 사이의 Spearman 상관을 구했다. 초기화 조건에서 단순 평균 절대 헤딩 기울기의 상관 중앙값은 0.374였다. 정보량이 가장 우수한 예측 변수라고 결론내리기는 어렵다.')
P(632,'재시작 시 E는 181개 구간 중 122개에서 B보다 개선됐다. 구간별 개선폭 중앙값은 0.043°였다. D와 비교하면 E가 개선된 구간은 81개다. 연속 주행 이득을 짧은 구간의 즉각적 이득으로 일반화하기 어렵다.')
note(694,'갱신별 예측과 실현 제곱오차 감소량의 상관은 약 0.13이었다. 예측 상위 20%에서 평균 실현 감소량은 0.0513 deg², 하위 20%에서 0.0012 deg²였다. 정보량만으로 어느 한 번의 관측이 유익할지 확정하기 어렵다.')
note(751,'필터는 기존 거리 및 편파 분산 배율 32.42와 39.97을 유지했다. 별도 정보량 분석에서는 시간 상관을 공분산에 직접 반영할 때 이 배율을 중복 적용하지 않았다.')
page('07    /    STAGE 7     ·     DESIGN LIMITS','관측 선택과 장착각은 어디까지 주장할 수 있나')
H(123,'같은 수의 관측을 사용한 선택 실험')
table(138,[150,73,76,71,72,69],['관측 이용 방식','전체','첫 번째','두 번째','무작위','기울기'],[
['사용한 전력차 수','18,071','9,034','9,034','9,034','9,034'],
['헤딩 RMSE','2.940°','3.125°','3.037°','3.087°','3.086°']],hh=24,num=(1,2,3,4,5))
P(237,'연속된 두 표본 중 첫 시점의 예측 상대 기울기가 1/√2 이상이면 첫 표본을 쓰고, 아니면 두 번째를 썼다. 무작위 선택과의 차이는 0.001°에 그쳤다. 이미 수집한 데이터를 솎았으므로 실제 전력이나 통신량 절감은 측정하지 않았다.')
H(311,'장착각을 가정한 모의시험')
panel('mount',42,324,511)
P(515,'왼쪽은 응답을 2.5°씩 회전한 72개 가정이다. 오른쪽은 8개 각도로 EKF를 재실행했다. 기존 주행의 전력차 잔차를 그대로 둔 경우 135°에서 2.33°가 나왔고, 상관 잡음을 새로 생성한 경우 22.5°에서 2.86°였다.')
P(577,'0°와 22.5°를 비교하면 실측 잔차 재사용 조건은 2.94°에서 2.72°, 합성 잡음 조건은 3.58°에서 2.86°로 줄었다. 같은 각도에서 안테나를 실제 회전했을 때의 다중경로와 포트 응답은 확인이 필요하다.')
call(629,72,'후속 실측은 0°, 22.5°, 45°가 적절하다.','기존 장착각은 대조군, 22.5°는 두 모의시험이 공통으로 지지한 후보, 45°는 이상적인 직하방 최대 기울기 조건이다. 이번 본문에서는 최적각과 적응 선택의 우수성을 주장하지 않는다.',9.6)
note(726,'기존 주행의 유효 전력차 18,071개와 거리 9,018개를 사용했다. 바퀴 변위, 자이로, 보정된 UWB, 기준 궤적을 읽고 1초 간격에서 평가했다. 초기 섭동은 축별 0.10 m와 헤딩 3°이며 시드는 10~29다. 새 장착각 실측, 원시 주행 CIR 재복호화, 독립 기준 장비의 정확도 검증은 수행하지 않았다.')
D.subset_fonts()
D.save(out/'PALO-WCL-theory.pdf',garbage=4,deflate=True)
D.close()
doc=f.open(out/'PALO-WCL-theory.pdf')
for i,pg in enumerate(doc):
 pg.get_pixmap(matrix=f.Matrix(1,1)).save(str(out/f'page{i+1}.png'))
