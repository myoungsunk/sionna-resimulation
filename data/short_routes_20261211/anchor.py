import sys,struct,json,collections,statistics
W=struct.Struct('<IBBHIIII');MAGIC=0x35424652
b=open(sys.argv[1],'rb').read();i=0;ev=collections.Counter();routes=collections.OrderedDict();bad=0;other=[]
hb=[]
while i+W.size<=len(b):
    m,v,k,h,seq,nj,nr,crc=W.unpack_from(b,i)
    if m!=MAGIC: i+=1;bad+=1;continue
    try:o=json.loads(b[i+h:i+h+nj])
    except Exception: i+=1;bad+=1;continue
    i+=h+nj+nr;e=o.get('event');ev[e]+=1
    if e=='RESULT':routes.setdefault(o.get('session'),[]).append(o)
    elif e=='HEARTBEAT':hb.append(o)
    elif e in('C707_STREAM_END','R03_POINT_COMMITTED','R1L_POINT_BLOCKS','R03_POINT_REJECT','R03_ROUTE_END'):other.append(o)
print('bytes',len(b),'resync_bytes',bad,dict(ev))
for s,rs in routes.items():
    t=[r['txn'] for r in rs];ok=sum(1 for r in rs if r.get('ok'))
    bu=[r.get('begin_us') for r in rs]
    d=[(bu[j+1]-bu[j])/1000 for j in range(len(bu)-1) if t[j+1]==t[j]+1]
    cont=all(t[j+1]==t[j]+1 for j in range(len(t)-1))
    fails=collections.Counter(r.get('failure') for r in rs if not r.get('ok'))
    line=f'route {s} n {len(rs)} txn {t[0]}..{t[-1]} contiguous {cont} ok {ok} fail {dict(fails)}'
    if d:
        ds=sorted(d);q=lambda p:ds[min(len(ds)-1,int(p*len(ds)))]
        line+=f' gap_ms min {ds[0]:.3f} p01 {q(.01):.3f} med {statistics.median(ds):.3f} p99 {q(.99):.3f} max {ds[-1]:.3f}'
        off=[(t[j],round(d[j],2)) for j in range(len(d)) if abs(d[j]-300)>1]
        line+=f' off>1ms {len(off)} {off[:24]}'
    print(line)
for o in other:print({k:o[k] for k in o if k not in('role',)})
if hb:
    print('hb n',len(hb),'keys',sorted(hb[0].keys())[:40])
    for k in('output_drop','resource_drop','period_miss'):print(k,sorted(set(x.get(k) for x in hb)))
    hp=[x.get('heap',x.get('free_heap')) for x in hb if x.get('heap',x.get('free_heap')) is not None]
    if hp:print('heap',min(hp),max(hp))
