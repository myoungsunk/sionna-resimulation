import csv,math,sys
from routes import *
OUT=sys.argv[1]
def sim(st,x=0,y=0,h=0):
    for k,q in st:
        if k=='turn': h+=q
        else: x+=q*math.cos(math.radians(h)); y+=q*math.sin(math.radians(h))
    return x,y,wrap(h)
def ret(e):
    x,y,h=e; t=wrap(180-h); n=2 if abs(t)>120 else 1
    return [('turn',t/n)]*n+[('line',x)]+[('turn',90)]*2
RET={k:ret(sim(steps(r['pts']))) for k,r in R.items()}
A=128 # s, measured overhead of the 12-24 trial (326 s total - 198 s route), RF off
rows=[]
for k,r in R.items():
    st=steps(r['pts']); e=sim(st); b=sim(RET[k],*e); print(k,'end',[round(v,2) for v in e],'after return',[round(v,2) for v in b],'drive .03 %.1f min .06 %.1f'%(dur(st,.03)/60,dur(st,.06)/60),'return %.1f min (+%.1f)'%(dur(RET[k],.06)/60,A/60))
    assert max(abs(v) for v in b)<.05,b
    for i,x,y,hi,t,ho,L in table(r['pts']):
        sc=r['score'][0]; rows.append([k,r['name'],i,x,y,round(hi,2),round(t,2),round(ho,2),round(L,3),'Y' if (i>=sc and L>0) else 'N'])
    for j,(a,q) in enumerate(RET[k]): pass
csv.writer(open(OUT+'/waypoints.csv','w',newline='',encoding='utf-8-sig')).writerows([['route','name','idx','x_m','y_m','heading_in_deg','turn_deg','heading_out_deg','leg_m','scored']]+rows)
def words(st):
    return ', '.join(f'앞으로 {q:.4f} m'.replace('0000 m','0 m') if a=='line' else ('왼쪽' if q>0 else '오른쪽')+f' {abs(q):.2f}도' for a,q in st)
HB=[(-45,0,22.5),(90,45,22.5),(45,0,-22.5),(0,45,67.5)]
def sB(d):
    st=[('line',d/math.ceil(d))]*math.ceil(d); h=0
    for s in HB:
        for t in s:
            q=wrap(t-h); 
            if abs(q)>1e-6: st.append(('turn',q))
            h=t; st.append(('hold',3))
    st+=[('turn',180-h)]+[('line',d/math.ceil(d))]*math.ceil(d)+[('turn',90),('turn',90)]
    return st
def dB(st): return sum(3 if a=='hold' else 0 for a,q in st)+dur([s for s in st if s[0]!='hold'],.06)
SB={'P1':sB(3.97),'P2':sB(.97)}
for n,s in SB.items(): print(n,'min %.1f'%(dB(s)/60),sim([q for q in s if q[0]!='hold']))
with open(OUT+'/route_steps.txt','w',encoding='utf-8') as f:
    f.write('# free_route.py --steps 형식의 초안. P001(0,0,0°) 출발. plan 파일이 아니며 PC에서 검사와 해시를 거쳐야 함.\n')
    for k,r in R.items(): f.write(f'\n[{k}] {r["name"]}\n{words(steps(r["pts"]))}\n[{k} 복귀]\n{words(RET[k])}\n')
    for n,s in SB.items(): f.write(f'\n[실험 B {n}] 각 회전 뒤 (정지 3 s)는 지금 도구에 없는 동작\n'+', '.join('(정지 3 s)' if a=='hold' else words([(a,q)]) for a,q in s)+'\n')
order='LF ZR ZF LR ZF LR LF ZR LR ZF ZR LF ZR LF LR ZF'.split()
for d,o in ((1,order[:8]),(2,order[8:])):
    for v in (.03,.06): print('day',d,v,'%.0f min'%sum((dur(steps(R[k]['pts']),v)+A+dur(RET[k],.06))/60 for k in o))
from collections import Counter; print(Counter(order))
