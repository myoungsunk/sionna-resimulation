import re,sys,collections
D=collections.defaultdict(list);U=[]
for l in open(sys.argv[1]):
    m=re.match(r'(\S+)(?: (\S+))? rear (\S+) front\s+(\S+) n\s*(\d+) d\s+(\S+)cm',l)
    if not m: continue
    day,_,r,f,n,d=m.groups(); r=float(r);f=float(f);d=float(d)
    if abs(d)>40: continue
    if day=='?': U.append((d,f));continue
    if day=='01-01': continue
    D[day].append((d,f,r))
for k in sorted(D):
    v=sorted(x[0] for x in D[k]); far=[x[0] for x in D[k] if x[1]>9.5]
    print(k,'n=%3d'%len(v),'d min %+5.1f med %+5.1f max %+5.1f'%(v[0],v[len(v)//2],v[-1]),'| front>9.5m: n=%d max %s'%(len(far),('%+.1f'%max(far)) if far else '-'),'| >+10: %d'%sum(x>10 for x in v))
v=sorted(x[0] for x in U);print('unstamped n=%d min %+.1f med %+.1f max %+.1f >+10: %d'%(len(v),v[0],v[len(v)//2],v[-1],sum(x>10 for x in v)))
# d vs front distance, all stamped before 12-22
import statistics
for lo,hi in [(4,7),(7,9),(9,10),(10,11)]:
    a=[x[0] for k in D if k<'12-22' for x in D[k] if lo<=x[1]<hi]
    if a: print('front %d-%dm n=%d mean %+.1f sd %.1f max %+.1f'%(lo,hi,len(a),statistics.mean(a),statistics.pstdev(a),max(a)))
