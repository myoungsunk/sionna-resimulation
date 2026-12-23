"""Paired undiscounted TCO for matched Stage 5 designs. Python 3.9+; no dependencies."""
import argparse, csv, itertools, re, sys
from fractions import Fraction as Q
from decimal import Decimal, localcontext
from pathlib import Path

MATCH = 'site_id mission_id service_spec_id capacity_robots years currency robots'.split()
LAY = ['pair_id','role','layout_id', *MATCH, 'stage5_status','n_anchors']
LEVELS = ('low','base','high')
FIELDS = ('site_fixed site_operation_yr anchor_hw anchor_install anchor_survey anchor_cal '
          'anchor_maintenance_yr anchor_operation_yr robot_hw robot_premium robot_cal '
          'robot_maintenance_yr robot_operation_yr').split()
COST = ['layout_id','case',*FIELDS,'source_note']
OUT = ['pair_id','reference','proposed',*MATCH,'status','reference_case','proposed_case',
       'reference_F','reference_V','proposed_F','proposed_V','reference_TCO','proposed_TCO',
       'savings_ref_minus_prop','winner_at_R','root_R_exact','root_in_domain','proposed_cheaper_integer_R']

def need(ok, why):
    if not ok: raise ValueError(why)

def table(file, cols):
    with open(file, encoding='utf-8-sig', newline='') as f:
        rd = csv.DictReader(f)
        need(rd.fieldnames == cols, f'{file} 열 이름·순서를 양식과 맞추세요.')
        for no, d in enumerate(rd,2):
            need(None not in d and all(v and v.strip() for v in d.values()), f'{file} {no}행에 누락 또는 추가 열이 있습니다.')
            yield {k:v.strip() for k,v in d.items()}

def pos(s):
    need(re.fullmatch(r'[1-9][0-9]{0,8}',s),f'양의 정수 필요 {s!r}')
    return int(s)

def money(s):
    need(re.fullmatch(r'[0-9]{1,18}(?:[.][0-9]{1,9})?',s),f'비용은 0 이상 유한 소수로 입력하세요. {s!r}')
    return Q(s)

def show(value):
    with localcontext() as ctx:
        ctx.prec=60
        return format(Decimal(value.numerator)/Decimal(value.denominator),'f')

def total(layout, c):
    a, y=layout['n_anchors'],layout['years']
    f=c['site_fixed']+y*c['site_operation_yr']+a*(c['anchor_hw']+c['anchor_install']+
       c['anchor_survey']+c['anchor_cal']+y*(c['anchor_maintenance_yr']+c['anchor_operation_yr']))
    v=c['robot_hw']+c['robot_premium']+c['robot_cal']+y*(c['robot_maintenance_yr']+c['robot_operation_yr'])
    return f,v

def interval(df,dv,cap):
    # Exact strict inequality df + dv * R > 0, including negative and integer roots.
    if not dv:return ('ALL' if not df else 'NONE','NA',f'1..{cap}' if df>0 else 'NONE')
    t=-df/dv
    lo=max(1,int(t//1)+1) if dv>0 else 1
    hi=min(cap,-int((-t)//1)-1) if dv<0 else cap
    return str(t),('YES' if 1<=t<=cap else 'NO'),(f'{lo}..{hi}' if lo<=hi else 'NONE')

def assess(layouts,costs):
    pairs={}; ids=set(); prices={}
    for z in table(layouts,LAY):
        key,role,name=z['pair_id'],z['role'],z['layout_id']
        group=pairs.setdefault(key,{})
        need(role in ('reference','proposed') and role not in group and name not in ids, f'역할 또는 중복 오류 {key}/{name}')
        for k in ('capacity_robots','robots','n_anchors','years'):z[k]=pos(z[k])
        need(z['robots']<=z['capacity_robots'],f'{name} 검증 대수 초과')
        need(re.fullmatch('[A-Z]{3}',z['currency']), f'{name} 통화 코드 오류')
        need(z['stage5_status'] in ('PASS','FAIL','UNPROVEN'),f'{name} Stage 5 판정 오류')
        group[role]=z;ids.add(name)
    need(pairs, '비교할 설계가 없습니다.')
    for d in table(costs,COST):
        name,k=d['layout_id'],d['case']
        p=prices.setdefault(name,{})
        need(name in ids and k in LEVELS and k not in p, f'비용 행이 중복되었거나 잘못되었습니다. {name}/{k}')
        p[k]={f:money(d[f]) for f in FIELDS}
    out=[]
    for key,g in pairs.items():
        need(len(g)==2, f'{key} 비교군 누락')
        x,z=g['reference'],g['proposed']
        for f in MATCH:need(x[f]==z[f],f'{key} 비교 조건 불일치 {f}')
        idx=[key,x['layout_id'],z['layout_id'],*[x[f] for f in MATCH]]
        if any(u['stage5_status']!='PASS' for u in (x,z)):
            status='EXCLUDED_'+x['stage5_status']+'_'+z['stage5_status']
            print(key,status,file=sys.stderr)
            out.append([*idx,status]+['']*(len(OUT)-len(idx)-1));continue
        for u in (x,z):
            name=u['layout_id']; q=prices.get(name,{})
            need(set(q)==set(LEVELS),f'{name} 비용 시나리오 누락')
            for f in FIELDS:need(q['low'][f]<=q['base'][f]<=q['high'][f],f'{name}/{f} 비용 순서 오류')
        for a,b in itertools.product(LEVELS,repeat=2):
            F,V=total(x,prices[x['layout_id']][a]); G,W=total(z,prices[z['layout_id']][b])
            r=x['robots'];ref=F+r*V;prop=G+r*W
            winner='reference' if ref<prop else ('proposed' if ref>prop else 'tie')
            out.append([*idx,'CONDITIONAL',a,b,*map(show,(F,V,G,W,ref,prop,ref-prop)),winner,
                        *interval(F-G,V-W,x['capacity_robots'])])
    return out

def write(path,cols,rows):
    with open(path,'x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); w.writerow(cols); w.writerows(rows)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('layouts',type=Path);ap.add_argument('costs',type=Path)
    ap.add_argument('--out',type=Path,required=True);a=ap.parse_args()
    try:
        rows=assess(a.layouts,a.costs);write(a.out,OUT,rows)
        print('저장',a.out,'행 수',len(rows))
    except (OSError,ValueError,csv.Error) as exc:ap.error(str(exc))
