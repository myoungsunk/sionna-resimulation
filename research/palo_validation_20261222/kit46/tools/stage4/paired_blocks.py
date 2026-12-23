"""Paired independent-block screen, one fixed design. Python >=3.9, standard library."""
import argparse, csv, json, math, random, re, statistics as st, sys
from pathlib import Path

FIELDS = ('block_id design_id n_expected n_scored_h10 n_scored_h1g n_scored_h2 n_scored_h3 '
          'L_h10 L_h1g L_h2 L_h3 p95_h2_m p95_h3_m out2_h2 out2_h3 fail_h2 fail_h3 '
          'outage_h2_s outage_h3_s').split()
KEYS = ('design_id block_ids min_blocks alpha min_gain min_dpol pos_ni_pct out2_ni_pp '
        'fail_ni_pp outage_ni_s outage_cap_s fail_improve_pp seed draws denominator_policy '
        'loss_unit loss_definition failure_definition').split()
METRICS = ['gain','dpol','log_position_ratio','failure_pp','out2_pp','outage_delta_s']
def need(ok,why):
    if not ok: raise ValueError(why)
def ident(v):
    need(isinstance(v,str) and re.fullmatch('[A-Za-z][A-Za-z0-9_.-]*',v),'invalid ID '+repr(v))
    return v.casefold()
def num(v):
    need(type(v) in (int,float) and math.isfinite(v) and v>=0,'invalid nonnegative value '+repr(v))
    return v
def conf(pairs):
    c=dict(pairs)
    need(len(c)==len(pairs) and set(c)==set(KEYS),'missing/unknown/duplicate config keys')
    for k in ('denominator_policy','loss_definition','failure_definition'):
        need(isinstance(c[k],str) and c[k].strip(),k)
    need(c['loss_unit'] in ['deg','m'],'loss_unit')
    ident(c['design_id'])
    ids=c['block_ids'];need(isinstance(ids,list) and len(set(map(ident,ids)))==len(ids),'block_ids')
    for k in ('min_blocks','draws','seed'):need(type(c[k]) is int and c[k]>=0,k)
    need(2<=c['min_blocks']<=len(ids),'too few planned blocks')
    for k in KEYS[3:12]:num(c[k])
    need(0<c['alpha']<1 and c['draws']*c['alpha']/12>=20,'bootstrap requires >=20 draws per tail')
    need(max(c[k] for k in ('out2_ni_pp','fail_ni_pp','fail_improve_pp'))<=100,'percentage point limit')
    return c
def read(path,c):
    rows={};worst=0
    with open(path,encoding='utf-8-sig',newline='') as f:
        reader=csv.reader(f);need(next(reader,None)==FIELDS,'header must equal template')
        for line,a in enumerate(reader,2):
            need(len(a)==len(FIELDS) and all(x.strip() for x in a),'missing/extra field line '+str(line))
            b,d=a[:2];ident(b)
            need(d==c['design_id'] and b in c['block_ids'] and b not in rows,'unknown/duplicate ID '+b)
            cnt=[int(v) for v in a[2:7]]
            need(cnt[0]>0 and len(set(cnt))==1,'unpaired denominator '+b)
            x,y,z,w,p,q,u,v,h,k,s,t=[num(float(r)) for r in a[7:]]
            need(min(p,q)>0 and max(u,v,h,k)<=1,'invalid ratio, P95 or fraction '+b)
            if c['loss_unit']=='deg':need(max(x,y,z,w)<=180,'wrapped RMSE outside 0..180')
            rows[b]=(z-w,(y-w)-(x-z),math.log(q)-math.log(p),100*(k-h),100*(v-u),t-s)
            need(all(map(math.isfinite,rows[b])),'numeric overflow')
            worst=max(worst,t)
    need(set(rows)==set(c['block_ids']),'incomplete block manifest')
    return [rows[b] for b in c['block_ids']],worst

def quant(a,p):
    k=(len(a)-1)*p;i=int(k);f=k-i
    return (1-f)*a[i]+f*a[min(i+1,len(a)-1)]
def analyze(rows,worst,c):
    cols=list(zip(*rows));n=len(rows);rng=random.Random(c['seed'])
    tail=c['alpha']/(2*len(cols))
    valid=[not math.isclose(max(x),min(x),abs_tol=1e-12,rel_tol=1e-12) for x in cols]
    boot=[[] for _ in cols]
    for _ in range(c['draws']):
        ii=rng.choices(range(n),k=n)
        for j,x in enumerate(cols):
            if valid[j]:boot[j].append(math.fsum(x[i] for i in ii)/n)
    bands=[]
    for j,x in enumerate(cols):
        a=sorted(boot[j]);bounds=(quant(a,tail),quant(a,1-tail)) if a else (None,None)
        if bounds[0]==bounds[1]:bounds=(None,None)
        bands.append((st.fmean(x),*bounds))
    def above(j,k):
        lo=bands[j][1]
        return lo is not None and lo>k
    def below(j,k):
        hi=bands[j][2]
        return hi is not None and hi<k
    margins={2:math.log1p(c['pos_ni_pct']/100),3:c['fail_ni_pp'],4:c['out2_ni_pp'],5:c['outage_ni_s']}
    accuracy=above(0,c['min_gain']); attribution=above(1,c['min_dpol'])
    cap=worst<=c['outage_cap_s']
    guard=cap and all(below(j,k) for j,k in margins.items())
    reliable=below(3,-c['fail_improve_pp'])
    loss=not cap or below(0,-c['min_gain']) or any(above(j,k) for j,k in margins.items())
    state='LOSS_OR_CAP_BREACH' if loss else 'JOINT' if guard and accuracy and reliable else 'GAIN_WITH_GUARDS' if guard and accuracy else 'UNRESOLVED'
    flags=dict(n_blocks=n,accuracy_gain=accuracy,fail_improvement=reliable,guard_NI=guard,
               dpol_gain=attribution,max_observed_outage_h3_s=worst,screen=state)
    return bands,flags

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('input','config','out'):ap.add_argument('--'+k,type=Path,required=True)
    a=ap.parse_args()
    c=json.loads(a.config.read_text(encoding='utf-8-sig'),object_pairs_hook=conf)
    need(isinstance(c,dict),'config must be an object')
    rows,w=read(a.input,c);bands,flags=analyze(rows,w,c)
    with a.out.open('x',encoding='utf-8',newline='') as f:
        wr=csv.writer(f);wr.writerow(['design_id','metric','unit','mean','low','high','interval',*flags])
        for j,(m,lo,hi) in enumerate(bands):
            unit=[c['loss_unit']]*2+['ln','pp','pp','s']
            wr.writerow([c['design_id'],METRICS[j],unit[j],m,lo,hi,'DEGENERATE' if lo is None else 'BOOT_APPROX',*flags.values()])
    print(json.dumps(flags,ensure_ascii=False))
if __name__=='__main__':
    try:main()
    except (ValueError,OverflowError,TypeError,OSError,csv.Error) as e:sys.exit('Rejected: '+str(e))
