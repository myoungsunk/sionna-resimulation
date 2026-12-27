import sys,os,glob,datetime,numpy as np
sys.dont_write_bytecode=True
sys.path.insert(0,sys.argv[1])
import end_wall as ew
rows=[];seen=set()
for root in sys.argv[2:]:
    for d,_,fs in os.walk(root):
        if 'candidate' in d or 'cand_' in d or 'fixtures' in d: continue
        for f in fs:
            if not f.endswith('.npz'): continue
            p=os.path.join(d,f)
            try:
                z=np.load(p,allow_pickle=False)
                if not all(k in z.files for k in ('ranges','lengths','angle_min','angle_inc')): continue
                st=int(z['scan_stamp_ns'][0]) if 'scan_stamp_ns' in z.files else 0
                if st in seen and st: continue
                seen.add(st)
                m=ew.measure({k:z[k] for k in ('ranges','lengths','angle_min','angle_inc')})
            except Exception as e: continue
            if not m.get('rear') or not m.get('front') or m['heading_at_edge']: continue
            rows.append((st,m['rear']['d_m'],m['front']['d_m'],m['front']['n'],m['heading_deg'],m['width_m'],p.replace(sys.argv[2],'')))
rows.sort()
for st,r,f,n,h,w,p in rows:
    t=datetime.datetime.utcfromtimestamp(st/1e9).strftime('%m-%d %H:%M') if st else '?'
    print('%s rear %.3f front %6.3f n%3d d %+6.1fcm head %+5.1f w %.3f %s'%(t,r,f,n,(r+f-ew.CORRIDOR_LENGTH_M)*100,h,w,p[-70:]))
