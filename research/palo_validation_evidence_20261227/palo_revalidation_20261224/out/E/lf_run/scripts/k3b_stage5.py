"""K3b: certify_strict.py를 정확 산술 이항분포와 대조하고 나쁜 입력·잠금·누락을 확인."""
import math, sys
from fractions import Fraction as Q
from decimal import Decimal, getcontext
from common import *
sys.dont_write_bytecode = True; sys.path.insert(0, str(TOOLS/'stage5')); import certify_strict as cs
getcontext().prec = 60; D = Decimal
def tail_ge(k, n, p): return sum((D(math.comb(n,i))*p**i*(1-p)**(n-i) for i in range(k,n+1)), D(0))
def status(k, n, miss, K, al='0.05', target='0.95'):
    """역산 정의로 직접 판정: 하한>=p0 <=> P(X>=k|p0)<=tail, 상한<p0 <=> P(X<=k+miss|p0)<tail."""
    t = D(al)/(2*K); p = D(target)
    if not miss and k > 0 and tail_ge(k,n,p) <= t: return 'PASS'
    return 'FAIL' if 1-tail_ge(k+miss+1,n,p) < t else 'UNPROVEN'
def nmin(K):
    n = 1
    while D('0.95')**n > D('0.05')/(2*K): n += 1
    return n
assert [nmin(K) for K in (1,6,100)] == [72,107,162]; print('무실패 최소 방문 수(정확 산술)', [nmin(K) for K in (1,6,100)])
for K in (1,6,100):
    for n,want in ((nmin(K)-1,(3,'UNPROVEN')),(nmin(K),(0,'PASS'))):
        s = S5(n, cells=[(f'c{i}','N',1) for i in range(K)]); rc,o,e,_ = s.run(); assert (rc,o) == (want[0],'L1 '+want[1]), (K,n,rc,o,e); print(f'  도구 K={K} n={n}: 종료 {rc} {o}')
cnt = {}; m = 0
for K in (1,2,6,30):
    for n in (1,20,72,107,150,300):
        for k in sorted({0,n//2,*range(max(0,n-25),n+1)}):
            for miss in {0,1,(n-k)//2,n-k}:
                if k+miss > n: continue
                a = cs.bounds(k,n,miss,.05/(2*K),.95)[2]; b = status(k,n,miss,K); assert a == b,(K,n,k,miss,a,b); cnt[a] = cnt.get(a,0)+1; m += 1
print('판정 경계 대조', m, '건 일치', cnt); assert len(cnt) == 3
for k,n in ((71,72),(150,155),(3,9)):           # 구간 끝점: 이분법 역산
    lo,hi,_ = cs.bounds(k,n,0,.025,.95)
    for x,f in ((lo,lambda p: tail_ge(k,n,p)),(hi,lambda p: 1-tail_ge(k+1,n,p))): assert abs(float(f(D(x)))-.025) < 1e-10
def edges(n):   # 실제 CLI로 세 판정
    kp = min(k for k in range(n+1) if status(k,n,0,1)=='PASS'); kf = max(k for k in range(n+1) if status(k,n,0,1)=='FAIL')
    for k,w,rcw in ((kp,'PASS',0),(kp-1,'UNPROVEN',3),(kf+1,'UNPROVEN',3),(kf,'FAIL',3)):
        s = S5(n); [r.__setitem__(6,.31) for r in s.out[k:]]; rc,o,e,_ = s.run(); assert (rc,o) == (rcw,'L1 '+w),(k,o,e); print(f'  CLI n={n} 성공 {k}: {o} 종료 {rc}')
edges(200)
# 나쁜 입력
two = (('c1','N',1),('c2','N',1))
def bad(name, s, tamper=None):
    s.write()
    rc,o,e = s.lock()
    if rc == 0 and tamper: tamper(s); s.write(); rc,o,e,_ = s.evaluate(o)
    elif rc == 0: rc,o,e,_ = s.evaluate(o)
    assert rc == 2, (name,rc,o,e); print(f'  거절 {name}: 종료 {rc} {e[:90]}')
s = S5(th=dict(max_position_m=float('inf'))); [r.__setitem__(6,99) for r in s.out]; bad('1 위치 한계 Infinity', s)
s = S5(); s.th['max_task'] = .3; s.th.pop('max_task_m'); bad('2 작업점 한계 키 오기(max_task)', s)
bad('3 방문 1과 01', S5(72, blocks=[str(i) for i in range(1,37)]+['0'+str(i) for i in range(1,37)]))
s = S5(107, cells=two); [r.__setitem__(6,9) for r in s.out if r[1]=='c2']
def drop(s): s.dom=s.dom[:1]; s.ros=[r for r in s.ros if r[1]=='c1']; s.out=[r for r in s.out if r[1]=='c1']
bad('4a 잠금 뒤 실패한 셀 삭제', s, drop)
s = S5(107, lay=(('L1',1,1,'H3',22.5,'a1','s'),('L2',1,1,'H3',45,'a2','s'))); [r.__setitem__(6,9) for r in s.out if r[0]=='L2']
def dropL(s): s.lay=s.lay[:1]; s.ros=[r for r in s.ros if r[0]=='L1']; s.out=[r for r in s.out if r[0]=='L1']
bad('4b 잠금 뒤 실패한 배치 삭제', s, dropL)
s = S5(107, cells=two); s.write(); dig = s.lock()[1]; drop(s); s.write(); (s.d/'lock.json').unlink(); s.lock(); rc,o,e,_ = s.evaluate(dig); assert rc == 2; print('  거절 4c 다시 잠근 뒤 원래 해시로 평가:', e)
s = S5(); s.H['layouts'] += ',worst_lcb'; s.lay = [l+[0] for l in s.lay]; bad('5 결과 열 이름과 같은 추가 열(worst_lcb)', s)
s = S5(lay=(('L1',3,1,'H3',22.5,'a1','s'),)); bad('6 n_installed=3에 앵커 ID 하나', s)
# 1바이트 변경: 계획 네 파일의 모든 파일, 잠금 파일, 도구
for f in ('domain.csv','layouts.csv','roster.csv','thresholds.json','lock.json'):
    s = S5(); s.write(); dig = s.lock()[1]; assert s.evaluate(dig, out='r0')[0] == 0
    b = (s.d/f).read_bytes(); (s.d/f).write_bytes(b+b'\n'); r1 = s.evaluate(dig,out='r1'); (s.d/f).write_bytes(b[:-1]+bytes([b[-1]^1])); r2 = s.evaluate(dig,out='r2')
    assert r1[0] == r2[0] == 2 and not (s.d/'r1').exists() and not (s.d/'r2').exists(),(f,r1,r2); print('  1바이트 변경 거절', f, '|', r1[2])
s = S5(); s.write(); dig = s.lock()[1]; t2 = s.d/'tool.py'; t2.write_bytes((TOOLS/'stage5/certify_strict.py').read_bytes()+b'#')
r = subprocess.run([sys.executable,'-B',str(t2),'evaluate','--input',str(s.d),'--lock',str(s.d/'lock.json'),'--expected',dig,'--out',str(s.d/'r')],capture_output=True,text=True); assert r.returncode == 2; print('  1바이트 변경 거절 도구 자체')
# 누락 행
s = S5(400); s.out = s.out[1:]; rc,o,e,d = s.run(); assert (rc,o) == (3,'L1 UNPROVEN'); a = rcsv(d/'strata_audit.csv')[0]; assert a['missing_reports'] == '1' and float(a['lower']) >= .95
print('누락 1행(나머지 399 성공, 하한', a['lower'], '):', o, '종료', rc)
s = S5(); s.out = []; assert s.run()[1] == 'L1 UNPROVEN'
s = S5(200); [r.__setitem__(6,9) for r in s.out[:60]]; s.out = s.out[:-5]; assert s.run()[1] == 'L1 FAIL'   # 누락을 전부 성공으로 쳐도 기각
print('K3b PASS')
