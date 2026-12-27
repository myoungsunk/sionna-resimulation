"""K5: 도구가 틀린 결론을 조용히 내는 입력 탐색. 각 행은 실제 CLI 실행 결과다. -> ../k5_adversarial.csv"""
import math, numpy as np
from common import *
from k3a_lib import table
OUT = []; LOG = []
def tag(f):
    def g(*a,**k): r = f(*a,**k); LOG.append((r, CALLS[-1])); return r
    return g
def rec(tool, no, inp, right, got, grade, note=''):
    d = next((p for r,p in reversed(LOG) if r == got), None); assert d, (no, got)
    name = no if no != '대조' else f'{tool}-ctl{len(OUT):02d}'; dst = CASES/f'SYNTHETIC_{name}'; shutil.copytree(d, dst); note = f'{note} || exit {(dst/"exit.txt").read_text()} || {dst.name}'
    OUT.append(dict(tool=tool,no=no,input=inp,correct=right,got=got,grade=grade,note=note)); print(f'[{tool} {no}] {inp} | 옳은 결론: {right} | 도구: {got} | {grade}')
R='결과를 바꿈'; N='범위를 좁힘'; S='사소'; OK='거절됨(문제 없음)'
@tag
def s4(rows,c,header=F4):
    rc,f,t,e = run4(rows,c,header); return (f['screen']+(' dpol_gain' if f['dpol_gain'] else '')) if rc==0 else 'REJECT: '+e[:70]
n=20; ids=[f'b{i}' for i in range(n)]
# ---- Stage 4
base = table(5,seed=1,gain=.75,dpol=.75,jit=1.5); [r.__setitem__(slice(0,1),[f'b{i}']) for i,r in enumerate(base)]
few = s4(base, cfg4([r[0] for r in base],min_blocks=5)); dup=[]; di=[]
for k in range(8):
    for i,r in enumerate(base): q=list(r); q[0]=f'b{"0"*k}{i}'; dup.append(q); di.append(q[0])
got = s4(dup, cfg4(di,min_blocks=20)); assert few.startswith('UNRESOLVED') and got.startswith('GAIN') or got.startswith('JOINT'),(few,got)
rec('4','4-1','같은 주행 5개를 b0, b00, b000… 표기로 8번 반복(40블록)',few,got,R,'ident()는 대소문자만 접는다. 값까지 똑같은 행도 경고가 없다')
two = table(2,seed=5,gain=1.5); got = s4(two,cfg4(['b0','b1'])); assert got.startswith('JOINT')
rec('4','4-2','독립 블록 2개, min_blocks=2','2블록으로는 판정 불가',got,R,'블록이 적으면 백분위 구간의 끝이 표본 최솟값·최댓값에 머문다. 오류율은 k5_smalln.csv')
cm = table(n,gain=.05,dpol=.05,jit=.1); [r.__setitem__(slice(7,11),[x*10 for x in r[7:11]]) for r in cm]   # 실제 이득 0.05 m(하한 0.1 m 미만)를 dm로 적음
mrow=[[*r[:7],*[x/10 for x in r[7:11]],*r[11:]] for r in cm]; cu=cfg4(ids,loss_unit='m',min_gain=.1,min_dpol=.1); a=s4(mrow,cu); got=s4(cm,cu)
assert a.startswith('UNRESOLVED') and got.startswith('JOINT'),(a,got); rec('4','4-3','loss_unit=m인데 작업점 오차 L을 dm로 입력(10배)',a,got,R,'m 단위에는 크기 점검이 없다(deg만 180 상한)')
w = table(n,gain=-1.5,dpol=-1.5,pos=1.3,fail=8,out=8,outage=2); a=s4(w,cfg4(ids)); sw=[]
for r in w: q=list(r); [q.__setitem__(slice(j,j+2),[r[j+1],r[j]]) for j in (9,11,13,15,17)]; sw.append(q)
got=s4(sw,cfg4(ids)); assert a.startswith('LOSS') and got.startswith('JOINT'),(a,got); rec('4','4-4','헤더는 그대로 두고 H2와 H3 값을 서로 바꿔 채움',a,got,R,'열 이름 순서만 검사한다')
o = table(n,outage=0,jit=.2); [r.__setitem__(slice(17,19),[2.0+.01*i,12.0+.03*i]) for i,r in enumerate(o)]; a=s4(o,cfg4(ids)); mo=[[*r[:17],r[17]/60,r[18]/60] for r in o]; got=s4(mo,cfg4(ids))
assert a.startswith('LOSS') and got.startswith('JOINT'); rec('4','4-5','최장 중단을 초가 아니라 분으로 입력',a,got,R,'절대 상한 10 s를 12 s가 통과한다')
z = table(n); [r.__setitem__(slice(15,19),[0,0,0,0]) for r in z]; got=s4(z,cfg4(ids)); assert got.startswith('UNRESOLVED'); rec('4','4-6','양쪽 모두 실패 0건·중단 0초(완벽한 블록들)','GAIN_WITH_GUARDS',got,N,'변동 0이면 구간을 비워 보조 조건을 못 채운다. README에 적힌 동작이지만 이상적 결과가 절대 통과하지 못한다')
z = table(n); [r.__setitem__(slice(15,17),[0,1]) for r in z]; got=s4(z,cfg4(ids)); assert got.startswith('UNRESOLVED'); rec('4','4-7','H2는 전 블록 성공, H3는 전 블록 실패(fail 0→1)','LOSS_OR_CAP_BREACH',got,R,'실패율 +100 %p가 상수라서 구간이 붕괴하고 손실 판정이 나오지 않는다')
z = table(n); [r.__setitem__(8,r[8]+3) for r in z]; z2=[[*r[:7],r[8],r[7],*r[9:]] for r in table(n,dpol=0)]; a=s4(table(n,dpol=0),cfg4(ids)); got=s4(z2,cfg4(ids)); assert 'dpol' not in a and 'dpol' in got; rec('4','4-8','L_h10과 L_h1g 값을 서로 바꿈',a,got,R,'dpol 부호가 뒤집혀 편파 기여로 표시된다')
rare = table(200,seed=2); rare[7][11:17]=[.2,5.,.5,1.,0.,1.]; got=s4(rare,cfg4([f'b{i}' for i in range(200)])); rec('4','4-9','200블록 중 하나에서 H3 위치 P95 0.2→5 m, 전면 실패','개별 블록 파국 표시',got,N,'절대 상한은 중단 시간에만 있다. 위치는 기하평균이라 한 블록의 25배 악화가 묻힌다')
z = table(n); z[3][9]='0_5'; a=s4(z,cfg4(ids)); rec('4','4-10','숫자에 밑줄(0_5 → 5)','거절',a,S,'파이썬 float 표기 허용. 소수점 오타 하나가 값으로 읽힌다')
for nm,v in (('NaN','nan'),('Infinity','inf'),('음수','-1'),('백분율 30(비율 자리)','30')): z=table(n); z[2][15]=v; got=s4(z,cfg4(ids)); assert got.startswith('REJECT'); rec('4','대조',f'fail_h2에 {nm}','거절',got,OK)
z=table(n); got=s4(z,cfg4(ids),F4[:9]+['L_h3','L_h2']+F4[11:]); assert got.startswith('REJECT'); rec('4','대조','헤더까지 열 순서를 바꿈','거절',got,OK)
got=s4(table(n)[:-1]+[[*table(n)[-1]][:0]+['B0',*table(n)[0][1:]]],cfg4(ids[:-1]+['B0'])); assert got.startswith('REJECT'); rec('4','대조','대소문자만 다른 ID(b0, B0)','거절',got,OK)
# ---- Stage 5
@tag
def s5(s,mode='pose'):
    rc,o,e,d=s.run(mode); return f'{o.split(" ",1)[1]} (종료 {rc})' if rc in (0,3) else f'REJECT: {e[:70]}'
a=s5(S5(36)); got=s5(S5(72,blocks=[f'v{i}' for i in range(1,37)]+[f'v0{i}' for i in range(1,37)])); assert 'UNPROVEN' in a and 'PASS' in got; rec('5','5-1','같은 방문 36개를 v1과 v01로 두 번(72개)',a,got,R,'별칭 검사는 숫자만으로 된 ID에만 작동한다(1과 01은 거절, v1과 v01은 통과)')
got=s5(S5(72,blocks=[str(i) for i in range(1,37)]+[f'{i}.0' for i in range(1,37)])); assert 'PASS' in got; rec('5','5-2','같은 방문 36개를 1과 1.0으로 두 번',a,got,R,'표 계산 프로그램이 정수를 실수로 저장할 때 실제로 생기는 표기')
s=S5(72); [r.__setitem__(7,.35) for r in s.out]; got=s5(s); assert 'PASS' in got; rec('5','5-3','헤딩 오차를 rad로 입력(0.35 rad = 20°, 한계 5°)','FAIL',got,R,'단위 열이 없다')
s=S5(72,th=dict(max_position_m=30)); [r.__setitem__(6,25.) for r in s.out]; got=s5(s); assert 'PASS' in got; rec('5','5-4','위치 한계를 cm로 적음(30), 결과는 m(25 m)','FAIL',got,R,'유한한 양수이면 크기는 점검하지 않는다')
s=S5(72,th=dict(alpha=.95,p_required=.05)); [r.__setitem__(6,9.) for r in s.out[:60]]; got=s5(s); assert 'PASS' in got; rec('5','5-5','alpha와 p_required를 바꿔 적음(0.95/0.05), 성공 12/72','거절 또는 FAIL',got,R,'각각 0~1이면 받는다')
s=S5(72,lay=(('L1',1,1,'H3',22.5,'a1,a2,a3','s'),)); got=s5(s); assert 'PASS' in got; rec('5','5-6','앵커 3대를 쉼표로 적고 n_installed=1','거절(README 구분자는 공백·세로줄)',got,R,'쉼표 묶음이 ID 하나로 읽혀 설치 수가 1대로 인증표에 남는다')
s=S5(72,lay=(('L1',4,4,'H3-22',22.5,'a b c d','s'),)); got=s5(s); assert 'PASS' in got; rec('5','5-7','method를 등록되지 않은 이름(H3-22)으로 적고 k_active=4','거절(H3는 k_active=1)',got,R,'모르는 방식 이름은 k_active·장착각 규칙을 모두 건너뛴다. 단일 앵커 방식이 4링크로 인증된다')
s=S5(72,lay=(('L1',3,3,'T3x','','a b c','s'),)); s.th['max_heading_deg']=180; got=s5(s); rec('5','5-8','T3를 T3x로 적어 pose 모드에 등록, 헤딩 한계 180°','거절',got,R if 'PASS' in got else S,'pose 모드의 T3/T4 차단도 이름으로만 걸린다')
for nm,j,v in (('actual_samples를 10.0으로 저장',4,'10.0'),('all_valid를 True로 저장',5,'True')):
    s=S5(72); [r.__setitem__(j,v) for r in s.out]; got=s5(s); assert 'FAIL' in got; rec('5','5-9' if j==4 else '5-10',nm+'(전부 성공)','PASS 또는 거절',got,R,'형식 오류가 거절되지 않고 전 방문 실패로 세어진다. FAIL은 "불가능한 배치"로 읽혀 최소 설치 수를 부풀린다')
s=S5(107,cells=(('c1','N',1),('c2','N',1))); [r.__setitem__(6,9) for r in s.out if r[1]=='c2']; a=s5(s); s.dom=s.dom[:1]; s.ros=[r for r in s.ros if r[1]=='c1']; s.out=[r for r in s.out if r[1]=='c1']; got=s5(s); assert 'PASS' in got and 'FAIL' in a
rec('5','5-11','실패한 셀을 지우고 잠금부터 새로 만듦(새 해시 사용)',a,got,R,'README가 밝힌 한계. 잠금 해시를 외부에 먼저 기록해야만 막힌다')
s=S5(72,lay=(('L1',1,1,'H3',.3927,'a1','s'),)); rec('5','5-12','장착각을 rad로 입력(0.3927)','거절',s5(s),S,'각도는 기록만 되고 판정에 쓰이지 않는다')
for nm,v in (('NaN','NaN'),('Infinity','Infinity'),('음수','-1')): s=S5(72); [r.__setitem__(6,v) for r in s.out]; got=s5(s); assert 'FAIL' in got; rec('5','대조',f'위치 오차가 전부 {nm}','FAIL(README: 실패 행)',got,OK)
s=S5(72); s.H['outcomes']=s.H['outcomes'].replace('max_position_m,max_heading_deg','max_heading_deg,max_position_m'); got=s5(s); assert 'REJECT' in got; rec('5','대조','결과 열 순서 바꿈','거절',got,OK)
# ---- Stage 6
def lay(R=3,cap=12,years=5,st=('PASS','PASS'),n=(4,1),**k):
    b=dict(site_id='s',mission_id='m',service_spec_id='v',capacity_robots=cap,years=years,currency='KRW',robots=R); b.update(k)
    return [['p',ro,nm,*b.values(),q,a] for ro,nm,q,a in zip(('reference','proposed'),('r','z'),st,n)]
v=dict(site_fixed=100,anchor_hw=20,anchor_install=30,anchor_maintenance_yr=2,robot_hw=1000,robot_premium=0); pz=dict(v,robot_premium=40)
@tag
def s6(l,c,**k):
    rc,o,e=run6(l,c,**k)
    if rc: return 'REJECT: '+e.splitlines()[-1][-70:]
    r=next((r for r in o if r['reference_case']==r['proposed_case']=='base'),o[0]); return f"{r['status']} {r['winner_at_R']} 차액 {r['savings_ref_minus_prop']} 절감 {r['proposed_cheaper_integer_R']}".strip()
C=costrows('r',v)+costrows('z',pz)
s=S5(20); rc,o,e,d=s.run(); real=rcsv(d/'layouts_audit.csv')[0]['status']; assert real=='UNPROVEN'; a=s6(lay(st=('PASS',real)),C); got=s6(lay(),C); assert 'EXCLUDED' in a and 'proposed' in got
rec('6','6-1','Stage 5에서 UNPROVEN인 배치를 layouts.csv에 PASS로 적음',a,got,R,'해시·결과 파일 연결이 없다. README도 수동 연결이라고 밝힌다')
a=s6(lay(n=(4,4)),C); got=s6(lay(n=(4,1)),C); assert 'reference' in a and 'proposed' in got; rec('6','6-2','Stage 5 인증은 4대인데 n_anchors를 1로 적음',a,got,R,'Stage 5의 n_installed와 대조하지 않는다')
a=s6(lay(),C); u=dict(pz,robot_premium=0); got=s6(lay(R=12),costrows('r',v)+costrows('z',u)); a=s6(lay(R=12),C); assert 'reference' in a and 'proposed' in got; rec('6','6-3','모르는 로봇당 추가비를 0으로 적음',a,got,R,'빈칸은 거절하지만 0은 확정값과 구분되지 않는다')
k=dict((f,x/1000) for f,x in pz.items()); a=s6(lay(R=12),C); got=s6(lay(R=12),costrows('r',v)+costrows('z',k)); assert 'reference' in a and 'proposed' in got; rec('6','6-4','제안 배치 단가만 천원 단위로 입력',a,got,R,'통화 코드는 배수를 담지 않는다')
mv=dict(v,anchor_maintenance_yr=60); mz=dict(pz,anchor_maintenance_yr=60); mm=dict(v,anchor_maintenance_yr=5); mmz=dict(pz,anchor_maintenance_yr=5); a=s6(lay(R=8),costrows('r',mv)+costrows('z',mz)); got=s6(lay(R=8),costrows('r',mm)+costrows('z',mmz)); assert 'proposed' in a and 'reference' in got,(a,got); rec('6','6-5','연간 유지비 자리에 월 비용을 입력(60/년 → 5)',a,got,R,'')
got=s6(lay(cap=100,R=100),C); rec('6','6-6','검증한 대수 3대, capacity_robots를 100으로 적음','3대 밖은 탐색용',got,N,'처리량 근거를 묻지 않는다. 절감 구간이 검증 밖까지 나온다')
sw=[[*l[:2],{'r':'z','z':'r'}[l[2]],*l[3:]] for l in lay()]; a=s6(lay(),C); got=s6(sw,C); rec('6','6-7','layout_id를 두 역할에 서로 바꿔 적음(앵커 수는 그대로)',a,got,R if got!=a else S,'단가가 다른 배치에 붙어도 앵커 수 말고는 맞춰 볼 값이 없다')
got=s6(lay(service_spec_id='TBD',mission_id='TBD',site_id='TBD'),C); assert 'CONDITIONAL' in got; rec('6','6-8','site·mission·service_spec을 모두 TBD로 적음','거절',got,N,'문자열이 같은지만 본다. 서비스 조건이 정해지지 않아도 통과한다')
for nm,x in (('NaN','NaN'),('Infinity','inf'),('음수','-1'),('지수 1e6','1e6'),('천 단위 쉼표','1,000')): c=[list(r) for r in C]; c[1][2]=x; got=s6(lay(),c); assert 'REJECT' in got; rec('6','대조','단가에 '+nm,'거절',got,OK)
got=s6(lay(),C,hc=('layout_id','case',F6[1],F6[0],*F6[2:],'source_note')); assert 'REJECT' in got; rec('6','대조','단가 열 순서 바꿈','거절',got,OK)
got=s6(lay(st=('PASS','pass')),C); assert 'REJECT' in got; rec('6','대조','판정을 소문자 pass로 적음','거절',got,OK)
wcsv(K/'SYNTHETIC_k5_adversarial.csv',list(OUT[0]),[list(r.values()) for r in OUT])
from collections import Counter; print(Counter((r['tool'],r['grade']) for r in OUT)); assert all(sum(r['tool']==t and r['no']!='대조' for r in OUT)>=3 for t in '456')
