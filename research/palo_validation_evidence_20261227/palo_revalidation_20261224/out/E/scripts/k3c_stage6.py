"""K3c: tco.py를 손계산과 대조."""
from fractions import Fraction as Q
from common import *
def lay(R=14, cap=20, years=1, st=('PASS','PASS'), n=(1,1), **k):
    b = dict(site_id='s',mission_id='m',service_spec_id='v',capacity_robots=cap,years=years,currency='KRW',robots=R)
    return [['p',ro,nm,*b.values(),s,a] for ro,nm,s,a in zip(('reference','proposed'),('r','z'),st,n)]
# 가이드 8쪽: 시설비 120 절감, 로봇당 8 추가
C = costrows('r',dict(site_fixed=200,robot_hw=50))+costrows('z',dict(site_fixed=80,robot_hw=50,robot_premium=8))
for R,sv,w in ((1,112,'proposed'),(14,8,'proposed'),(15,0,'tie'),(16,-8,'reference'),(20,-40,'reference')):
    rc,o,e = run6(lay(R),C); assert rc == 0 and len(o) == 9,e
    for r in o: assert (Q(r['savings_ref_minus_prop']),r['winner_at_R'],r['root_R_exact'],r['root_in_domain'],r['proposed_cheaper_integer_R']) == (sv,w,'15','YES','1..14')
    print(f'R={R}: 차액 {o[0]["savings_ref_minus_prop"]} {w}, 교점 15, 제안 절감 1..14')
# 앵커 4대 대 1대, 5년, 열 13개 모두 다른 값, low/base/high 별도. 손계산:
# F = 100 + 5*10 + 4*(20+30+5+7 + 5*(2+1)) = 150 + 4*77 = 458 / V = 1000+0+3 + 5*(4+6) = 1053
# G = 100 + 5*10 + 1*77 = 227 / W = 1000+40+3 + 5*(4+6) = 1093 -> 교점 231/40, 절감 대수 1..5, R=3 차액 231-120=111
v = dict(site_fixed=100,site_operation_yr=10,anchor_hw=20,anchor_install=30,anchor_survey=5,anchor_cal=7,anchor_maintenance_yr=2,anchor_operation_yr=1,robot_hw=1000,robot_premium=0,robot_cal=3,robot_maintenance_yr=4,robot_operation_yr=6)
scale = lambda d,k: {f:str(Q(x)*k if (Q(x)*k).denominator==1 else float(Q(x)*k)) for f,x in d.items()}
C2 = costrows('r',scale(v,Q(1,2)),v,scale(v,2))+costrows('z',scale(dict(v,robot_premium=40),Q(1,2)),dict(v,robot_premium=40),scale(dict(v,robot_premium=40),2))
rc,o,e = run6(lay(3,12,5,n=(4,1)),C2); assert rc == 0 and len(o) == 9,e
base = next(r for r in o if r['reference_case']==r['proposed_case']=='base')
assert [base[k] for k in ('reference_F','reference_V','proposed_F','proposed_V','reference_TCO','proposed_TCO','savings_ref_minus_prop','root_R_exact','proposed_cheaper_integer_R')] == ['458','1053','227','1093','3617','3506','111','231/40','1..5']
m = dict(low=Q(1,2),base=Q(1),high=Q(2)); assert {(r['reference_case'],r['proposed_case']) for r in o} == {(a,b) for a in m for b in m}
for r in o:                                       # 9개 조합: 배율로 손계산
    a,b = m[r['reference_case']],m[r['proposed_case']]; f,V,g,W = 458*a,1053*a,227*b,1093*b; sv = f+3*V-g-3*W
    assert Q(r['savings_ref_minus_prop']) == sv and r['winner_at_R'] == ('proposed' if sv>0 else 'reference' if sv<0 else 'tie')
    assert Q(r['root_R_exact']) == (g-f)/(V-W)
    want = [R for R in range(1,13) if f+R*V > g+R*W]; assert r['proposed_cheaper_integer_R'] == (f'{want[0]}..{want[-1]}' if want else 'NONE')
    assert r['root_in_domain'] == ('YES' if 1 <= (g-f)/(V-W) <= 12 else 'NO')
print('13개 항목·5년·앵커 4대 1: 손계산과 9개 조합 일치')
for st in [(a,b) for a in ('PASS','FAIL','UNPROVEN') for b in ('PASS','FAIL','UNPROVEN') if (a,b)!=('PASS','PASS')]:
    for c in (C,[]):
        rc,o,e = run6(lay(st=st),c); assert rc == 0 and len(o) == 1 and o[0]['status'] == f'EXCLUDED_{st[0]}_{st[1]}' and not o[0]['savings_ref_minus_prop'] and not o[0]['winner_at_R'],(st,o)
print('FAIL·UNPROVEN 8개 조합 모두 EXCLUDED, 금액 빈칸')
def rej(name, l, c):
    rc,o,e = run6(l,c); assert rc == 2 and o is None,(name,rc,o); print('  거절', name, '|', e.splitlines()[-1][-70:])
for i,nm in ((0,'low>base'),(1,'base>low 위반(base<low, high)'),(2,'high<base')):
    c = [list(r) for r in C]; c[i][2] = {0:201,1:199,2:199}[i]; rej('순서 위반 '+nm, lay(), c)
for j in range(2,15): c = [list(r) for r in C]; c[1][j] = ''; rc,o,e = run6(lay(),c); assert rc == 2 and o is None
print('  거절 빈 단가 13개 열 각각')
rej('빈 단가(공백 문자)', lay(), [[*C[0][:2],'  ',*C[0][3:]],*C[1:]]); rej('case 누락', lay(), C[:-1]); rej('비교 조건 불일치', [lay()[0],[*lay()[1][:4],'other',*lay()[1][5:]]], C)
print('K3c PASS')
