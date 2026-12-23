"""Offline Stage 5 validation. Compatible with the five kit/templates inputs at b681987.
Precommit via lock before testing, then evaluate against the externally recorded lock digest.
The outputs are simultaneous two-sided bounds. Layout search and block independence are external.
"""
from pathlib import Path
import argparse, csv, hashlib, json, math, re, sys
from collections import defaultdict
from scipy.stats import beta

HEADERS={
    'domain':'cell,heading,area_m2',
    'layouts':'layout,n_installed,k_active,method,tag_deg,anchor_ids,scene_id',
    'roster':'layout,cell,heading,block,expected_samples',
    'outcomes':'layout,cell,heading,block,actual_samples,all_valid,max_position_m,max_heading_deg,max_age_s,max_task_m'}
PLAN=('domain.csv','layouts.csv','roster.csv','thresholds.json')
METRICS=('max_position_m','max_heading_deg','max_age_s','max_task_m')
def require(ok,msg):
    if not ok: raise ValueError(msg)
def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def strict_dict(pairs):
    out={}
    for k,v in pairs:
        require(k not in out,'Duplicate JSON key '+k)
        out[k]=v
    return out
def read_json(f):
    def reject(v): raise ValueError('Nonfinite JSON number '+str(v))
    return json.loads(f.read_text(encoding='utf-8-sig'),object_pairs_hook=strict_dict,parse_constant=reject)
def encode(o):return json.dumps(o,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2)+'\n'
def number(v):
    require(isinstance(v,(str,float,int)) and not isinstance(v,bool),'Numeric value required')
    x=float(v)
    require(math.isfinite(x),'Number must be finite')
    return x
def posint(v):
    require(re.fullmatch('[1-9][0-9]*',v) is not None,'Expected positive integer: '+v)
    return int(v)
def read_table(src,stem,keys,aliases):
    f=src/(stem+'.csv')
    rows={}
    with f.open(encoding='utf-8-sig',newline='') as h:
        reader=csv.reader(h,strict=True)
        header=next(reader,None)
        require(header==HEADERS[stem].split(','),'Header mismatch '+stem)
        for i,r in enumerate(reader,2):
            require(len(r)==len(header),f'{stem} row {i} malformed')
            line=dict(zip(header,r))
            key=tuple(line[k] for k in keys)
            require(key not in rows,f'{stem} duplicate ID {key}')
            for k,v in zip(keys,key): identifier(k,v,aliases)
            rows[key]=line
    if stem!='outcomes':require(rows,'Empty '+stem)
    return rows
def identifier(k,v,aliases):
    require(v and v.strip()==v and v.isprintable() and v.lower() not in ('nan','null','none'),f'Bad ID in {k}')
    canon=str(int(v)) if v.isdecimal() else v
    require(aliases.setdefault((k,canon),v)==v,'Alias collision in '+k+' for '+v)
def load_plan(src,mode):
    cfg=read_json(src/'thresholds.json')
    require(set(cfg)=={'alpha','p_required','example_only',*METRICS},'Unknown or missing threshold key')
    require(cfg['example_only'] is False,'Do not use example thresholds')
    for k in ('alpha','p_required',*METRICS):
        val=cfg[k]
        if k=='max_task_m' and val is None:continue
        if mode=='position' and k=='max_heading_deg':
            require(val is None,'Set max_heading_deg to null in position-only mode')
            continue
        require(type(val) in (float,int) and number(val)>0,'Invalid threshold '+k)
    require(cfg['alpha']<1 and cfg['p_required']<=1,'Invalid rates')
    if mode=='position':require(cfg['max_task_m'] is None,'A position-only layout cannot claim task or heading success')
    else:require(cfg['max_heading_deg']<=180,'Check heading limits in degrees')
    aliases={}
    d=read_table(src,'domain',('cell','heading'),aliases)
    l=read_table(src,'layouts',('layout',),aliases)
    v=read_table(src,'roster',('layout','cell','heading','block'),aliases)
    areas={}
    for (cell,h),r in d.items():
        a=number(r['area_m2'])
        require(a>0 and areas.setdefault(cell,a)==a,'Area must be positive and consistent within each cell')
    require(math.isfinite(math.fsum(areas.values())),'Total area must be finite')
    for (ly,),row in l.items():
        n=posint(row['n_installed'])
        active=posint(row['k_active'])
        require(active<=n,'Too many active anchors')
        ids=re.split(r'[\s|]+',row['anchor_ids'].strip())
        for s in ids: identifier('anchor',s,aliases)
        require(n==len(ids)==len(set(ids)),'Installed anchor IDs and count do not match')
        for field in ('scene_id','method'):identifier(field,row[field],aliases)
        kind=row['method'].upper()
        requested={'R2':2,'R3':3,'R4':4,'T3':3,'T4':4,'H1':1,'H2':1,'H3':1}
        if kind in requested:require(active==requested[kind],'k_active must match method')
        if kind in ('H2','H3'):require(row['tag_deg'].strip(),'Tag angle is required')
        if row['tag_deg']:number(row['tag_deg'])
        if kind=='H2': require(number(row['tag_deg'])==0,'H2 is the 0 degree reference')
        if mode=='pose': require(row['method'].upper() not in ('T3','T4'),'Register raw T3/T4 in a position-only plan')
    require(len({r['scene_id'] for r in l.values()})==1,'Use a single facility scene per family or encode scenarios in the common domain')
    plans=defaultdict(set)
    lens={}
    for (ly,c,h,b),row in v.items():
        require((ly,) in l and (c,h) in d,'Unknown layout/domain')
        n=posint(row['expected_samples'])
        require(lens.setdefault((c,h),n)==n,'Different evaluation lengths within a stratum')
        plans[(ly,c,h)].add(b)
    for c,h in d:
        ref=None
        for (ly,) in l:
            blocks=plans[(ly,c,h)]
            require(blocks and (ref is None or blocks==ref),'Every stratum must have a complete, paired roster')
            ref=blocks
    return cfg,areas,l,plans,v,aliases
def manifest(src,mode):
    require(mode in ('position','pose'),'Unknown mode')
    return dict(version=1,mode=mode,inputs={f:digest(src/f) for f in PLAN},script=digest(__file__),
        rule='Clopper-Pearson, both tails, alpha/(2K), all required strata')
def freeze(src,mode,lock):
    p=manifest(src,mode)
    load_plan(src,mode)
    require(p==manifest(src,mode),'Plan changed during lock')
    with lock.open('x',encoding='utf-8') as f:f.write(encode(p))
    return digest(lock)
def visit(row,n,cfg):
    if row is None:return False
    ok=(row['actual_samples']==n and row['all_valid']=='1')
    for k in METRICS:
        x=row[k]
        if cfg[k] is None:
            require(not x.strip(),'Unused metric must be blank '+k)
            continue
        try: y=number(x)
        except (ValueError,TypeError,OverflowError):ok=False;continue
        if not 0<=y<=cfg[k]:ok=False
    return ok
def bounds(k,n,missing,tail,target):
    # Missing reports count against the lower bound. They cannot establish infeasibility.
    upper_k=k+missing
    lo=0. if k==0 else beta.ppf(tail,k,n-k+1)
    hi=1. if upper_k==n else beta.isf(tail,upper_k+1,n-upper_k)
    require(0<=lo<=hi<=1,'Numerical failure in bounds')
    status='PASS' if not missing and lo>=target else 'FAIL' if hi<target else 'UNPROVEN'
    return lo,hi,status
def summarize(statuses):
    return 'FAIL' if 'FAIL' in statuses else 'PASS' if statuses and all(x=='PASS' for x in statuses) else 'UNPROVEN'
def evaluate(src,lock,expected,out):
    require(digest(lock)==expected,'Recorded lock SHA-256 mismatch')
    p=read_json(lock)
    require(p==manifest(src,p['mode']),'Frozen plan or program changed')
    cfg,areas,layouts,plans,roster,aliases=load_plan(src,p['mode'])
    sha=digest(src/'outcomes.csv')
    results=read_table(src,'outcomes',('layout','cell','heading','block'),aliases)
    require(set(results)<=set(roster),'Unexpected result key')
    K=len(plans)
    tail=cfg['alpha']/(2*K)
    require(tail>0,'Underflow in tail probability')
    strata=[];cells=[];summaries=[];parts=defaultdict(list)
    for (ly,c,h),blocks in sorted(plans.items()):
        keys=[(ly,c,h,b) for b in blocks]
        k=sum(visit(results.get(t),roster[t]['expected_samples'],cfg) for t in keys)
        n=len(keys)
        missing=sum(t not in results for t in keys)
        lo,hi,status=bounds(k,n,missing,tail,cfg['p_required'])
        strata.append(dict(layout=ly,cell=c,heading=h,k=k,n=n,missing_reports=missing,lower=lo,upper=hi,status=status))
        parts[ly,c].append(status)
    for (ly,),meta in layouts.items():
        area=defaultdict(float)
        states=[]
        for c,a in areas.items():
            st=summarize(parts[ly,c])
            states.append(st)
            area[st]+=a
            cells.append(dict(layout=ly,cell=c,area_m2=a,status=st))
        total=math.fsum(areas.values())
        summaries.append(dict(**meta,status=summarize(states),coverage_lower=area['PASS']/total,
            coverage_upper=1-area['FAIL']/total,unproven_area_m2=area['UNPROVEN']))
    require(p==manifest(src,p['mode']) and digest(src/'outcomes.csv')==sha and digest(lock)==expected,'Inputs changed')
    out.mkdir(parents=True,exist_ok=False)
    for stem,rows in [('strata',strata),('cells',cells),('layouts',summaries)]:
        with (out/(stem+'_audit.csv')).open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]))
            w.writeheader();w.writerows(rows)
    audit=dict(plan=p,lock_sha256=expected,outcomes_sha256=sha,thresholds=cfg,K=K,alpha_per_tail=tail,
        minimum_n_zero_failures=math.ceil(math.log(tail)/math.log(cfg['p_required'])) if cfg['p_required']<1 else None)
    (out/'audit.json').write_text(encode(audit),encoding='utf-8')
    return summaries
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest='cmd',required=True)
    for name in ('lock','evaluate'):
        par=sub.add_parser(name)
        par.add_argument('--input',type=Path,required=True)
        par.add_argument('--lock',type=Path,required=True)
        if name=='lock':par.add_argument('--mode',choices=('pose','position'),default='pose')
        else:
            par.add_argument('--expected',required=True,help='Externally preregistered lock SHA256')
            par.add_argument('--out',type=Path,required=True)
    args=cli.parse_args()
    if args.cmd=='lock':
        print(freeze(args.input,args.mode,args.lock))
    else:
        summaries=evaluate(args.input,args.lock,args.expected,args.out)
        for r in summaries:print(r['layout'],r['status'])
        if not all(r['status']=='PASS' for r in summaries):return 3
    return 0
if __name__=='__main__':
    try: sys.exit(main())
    except (OSError,ValueError,KeyError,TypeError,ArithmeticError,csv.Error) as e:
        print('STOP:',e,file=sys.stderr);sys.exit(2)
