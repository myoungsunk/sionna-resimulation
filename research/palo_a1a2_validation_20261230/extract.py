"""Decode read-only station sweeps. No executable content is loaded from the archives."""
from pathlib import Path
import hashlib,json,numpy as np,pandas as pd,struct,zlib,re,collections
from center_check import recal
m=pd.read_csv('members.csv');cache=Path('private')
def data(k):
 d=(cache/k).read_bytes()
 assert hashlib.sha256(d).hexdigest()==k
 return d
def js(k):return json.loads(data(k))
def fnum(v):return float(v) if v is not None else np.nan
def points(k):
 with np.load(cache/k,allow_pickle=False) as z:
  a=[]
  for i,n in enumerate(z['lengths']):
   rr=z['ranges'][i,:n].astype(float); t=z['angle_min'][i]+z['angle_inc'][i]*np.arange(n)
   mask=np.isfinite(rr)&(rr>.15)
   a.append(np.c_[rr[mask]*np.cos(t[mask])-.087,rr[mask]*np.sin(t[mask])])
 return np.vstack(a)
def walls(k,x0,h):
 # Same flat sections and joint-slope fit used in DATA_FUSION_20261206/scripts/wall_position.py
 p=points(k)
 co=np.cos(np.deg2rad(h));si=np.sin(np.deg2rad(h))
 x,y=(p@np.array([[co,-si],[si,co]])).T
 lines=[]; X=x+x0
 for key,lo,hi in [('A',.4,2.8),('N',4.85,5.6),('B',6.,9.)]:
  for side in (1,-1):
   mask=(X>lo)&(X<hi)&(abs(x)>.25)&(abs(x)<3.5)&(y*side>0)
   xx,yy=x[mask],y[mask]
   if len(yy)<8:continue
   hist,edges=np.histogram(abs(yy),np.arange(.6,1.401,.03))
   if hist.max()<6:continue
   i=hist.argmax();c=.5*(edges[i]+edges[i+1]);idx=abs(abs(yy)-c)<.05
   for tol in (.04,.03,.02,.02):
    if idx.sum()<6:break
    h0,slope=np.linalg.lstsq(np.c_[np.ones(idx.sum()),xx[idx]],yy[idx],rcond=None)[0]
    idx=abs(yy-h0-slope*xx)<tol
   if idx.sum()>=6: lines.append((key,side,xx[idx],yy[idx]))
 if not lines:return {}
 S=sum(len(q[2]) for q in lines);A=np.zeros((S,len(lines)+1));y=np.zeros(S);j=0
 for i,(key,side,xx,yy) in enumerate(lines):
  sl=slice(j,j+len(xx));j+=len(xx); A[sl,i]=1;A[sl,-1]=xx;y[sl]=yy
 w=np.linalg.lstsq(A,y,rcond=None)[0]; offsets={(key,side):w[i] for i,(key,side,*_) in enumerate(lines)}
 both=[s for s in 'ANB' if (s,1) in offsets and (s,-1) in offsets]
 mids=[-.5*(offsets[s,1]+offsets[s,-1]) for s in both]
 return dict(flat_y=np.mean(mids) if mids else np.nan,flat_pairs=len(mids),flat_span=np.ptp(mids) if len(mids)>1 else np.nan,flat_width=np.mean([offsets[s,1]-offsets[s,-1] for s in both]) if mids else np.nan,flat_res=np.sqrt(np.mean((y-A@w)**2)),slope_deg=np.rad2deg(np.arctan(w[-1])),nwall=S)
def geom(c):
 z=(((c.get('end_wall_anchor')or{}).get('capture')or{}).get('measure')or{})
 r=z.get('rear') or {}; f=z.get('front') or {};a=r.get('n',0);b=f.get('n',0)
 back=fnum(r.get('d_m'));front=12.258-fnum(f.get('d_m'))
 x=((a*back if a else 0)+(b*front if b else 0))/(a+b) if a+b else np.nan
 return dict(x=x,back=back,front=front,n_back=a,n_front=b,h=fnum(z.get('heading_deg')),raw_y=fnum(z.get('lateral_m')),raw_width=fnum(z.get('width_m')))
def frames(d):
 pos=0
 while pos<len(d):
  st=d.find(b'RFB5',pos)
  if st<0 or len(d)-st<24:break
  magic,version,kind,hlen,seq,j,r,crc=struct.unpack_from('<IBBHIIII',d,st)
  assert st==pos and hlen==24 and version==1
  end=st+24+j+r
  assert end<=len(d)
  assert zlib.crc32(d[st+24:end],zlib.crc32(d[st:st+20]))==crc
  o=json.loads(d[st+24:st+24+j]);pos=end
  if o.get('event')=='RESULT' and o.get('role')=='tag':yield o
 assert len(d)==pos
attempts=[]; poses=[]; raw=[];copies=[];counts=collections.Counter();seen=set()
for (ar,root),g in m[m.path.str.contains('/F6_execute_E1/collection/capture/')].groupby(['tar',m.path.str.split('/F6_execute_E1/').str[0]],sort=False):
 if not root.startswith('A1/lane_campaign'):continue
 files={q.path.split('/F6_execute_E1/collection/capture/')[1]:q.sha256 for q in g.itertuples()}
 if 'capture.json' not in files:continue
 c=js(files['capture.json']);key=c['run_id'];group=root.split('/')[1];pn=int(root[-3:])
 row=dict(tar=ar,root=root,run=key,status=c.get('status'),n_stations=len(c.get('stations') or []),capture=files['capture.json'],start=c.get('started_wall_ns'))
 if key in seen:
  copies.append(row);continue
 seen.add(key)
 st=c.get('stations') or []
 n=pn+ (8 if group in ['lane_campaign_p009','lane_campaign_p009b','lane_campaign_p009b_superseded'] else 12 if group=='lane_campaign_p013' else 0)
 lane='A2' if group=='lane_campaign_a2' else 'A1'
 h=geom(c);row.update(station=lane+'-'+str(n).zfill(2),lane=lane,no=n,**h)
 if 'scans/P001.npz' in files and np.isfinite(h['x']+h['h']):row.update(walls(files['scans/P001.npz'],h['x'],h['h']))
 row['route_ok']=int(c.get('status')=='ROUTE_CAPTURE_COMPLETE' and len(st)==36 and len(set(s.get('angle_deg') for s in st))==36)
 row['phys_id']=st[0].get('physical_station_id') if st else None
 row['closure_d_m']=(c.get('station_along_check') or {}).get('difference_m')
 attempts.append(row)
 sd={s['id']:s for s in st}
 for s in st:
  angle=s.get('angle_deg'); ah=s.get('actual_heading') or {};v=s.get('mode6_rf') or {};request=v.get('request_id')
  if angle is None:continue
  typ=ah.get('status')
  eps=ah.get('error_deg') if typ in ('LIDAR','ANCHOR') else None
  if eps is None:eps=(s.get('error')or{}).get('yaw_deg');typ='ODOM' if eps is not None else 'missing'
  poses.append(dict(run=key,slot=s['id'],angle=angle,err=fnum(eps),heading_src=typ,psi=angle+fnum(eps)-h['h'],rf_status=v.get('status'),final_request=request,real=v.get('real_rf'),stationary_move=(s.get('capture') or {}).get('moved_during_capture_m')))
 for loc,k in files.items():
  if not loc.endswith('/tag_raw.rfb5'):continue
  rfdir=loc.split('/')[1];slot=rfdir.split('_')[0];base='mode6_rf/'+rfdir+'/'
  req=js(files[base+'request.json']);cx=req.get('context')or{};rcp=js(files[base+'receipt.json']) if base+'receipt.json' in files else {}
  if slot in sd:assert sd[slot]['angle_deg']%360==cx['angle_deg']%360
  for e in frames(data(k)):
   rr=dict(run=key,slot=slot,dir=rfdir,request=req['request_id'],receipt=rcp.get('status'),session=e['session'],txn=e['txn'],ok=int(bool(e['ok'])),seq=e.get('probe_sequence'),raw_sha=k)
   probe=[q for q in e.get('rx',[]) if q.get('type')!='POLL' and q.get('received')]
   counts['results']+=1
   if rr['ok'] and len(probe)==3 and all(q.get('fp_dbm_uncorrected') is not None and q.get('rx_dbm_uncorrected') is not None and q.get('fp_dbm') is not None for q in probe):
    probe=sorted(probe,key=lambda q:q['type'])
    assert all((q['ctrl']==1)==q['type'].startswith('A') for q in probe)
    assert ''.join(q['type'] for q in probe) in ('A1A2B','AB1B2')
    for idx,q in enumerate(probe):
     rr['fp'+str(idx)]=q['fp_dbm_uncorrected'];rr['rx'+str(idx)]=q['rx_dbm_uncorrected'];rr['port'+str(idx)]=q['ctrl']
    rr['valid']=1
   else:rr['valid']=0
   raw.append(rr)
df=pd.DataFrame(attempts);df.to_csv('attempts.csv',index=False)
pd.DataFrame(copies).to_csv('copies.csv',index=False)
pp=pd.DataFrame(poses);pp.to_csv('headings.csv',index=False)
rr=pd.DataFrame(raw)
z=rr[rr.valid==1].copy()
x=np.stack([recal(z['fp'+str(i)],z['rx'+str(i)]) for i in range(3)],axis=1)
a=z[['port0','port1','port2']].to_numpy()
for alt in (0,1):
 w=10**(x/10) if alt else x
 p=(w*a).sum(axis=1)/a.sum(axis=1);q=(w*(1-a)).sum(axis=1)/(1-a).sum(axis=1)
 if not alt:p=10**(p/10);q=10**(q/10)
 rr.loc[z.index,'s_mw' if alt else 's']=(p-q)/(p+q)
rr.to_csv('transactions.csv.gz',index=False)
print('unique',len(df),'copies',len(copies),'complete',df.route_ok.sum(),len(pp),'results',len(rr),'valid',len(z))
print(df[df.route_ok==1][['station','x','back','front','h','raw_y','flat_y','flat_pairs','flat_width','slope_deg']].round(3).to_string(index=False))
