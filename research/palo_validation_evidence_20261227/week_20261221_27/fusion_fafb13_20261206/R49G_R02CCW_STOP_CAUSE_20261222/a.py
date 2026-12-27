import json,sys,glob,collections,math
for tag in sys.argv[1:]:
    f=glob.glob(tag+'/*/F6_execute_E1/collection/capture/lidar_corrections.jsonl')[0]
    L=collections.OrderedDict()
    for l in open(f):
        d=json.loads(l); L.setdefault(d['line'],[]).append(d)
    print('==',tag)
    for k,v in L.items():
        dec=collections.Counter((x['decision'],(x.get('rule') or {}).get('reason')) for x in v)
        ap=[x for x in v if x['decision']=='APPLIED']
        sx=sum(x['delta_xy_m'][0] for x in ap); sy=sum(x['delta_xy_m'][1] for x in ap); syaw=sum(x['delta_yaw_rad'] for x in ap)
        refs=collections.Counter(x['reference'] for x in v)
        la=[x.get('lateral_after_m') for x in v if x.get('lateral_after_m') is not None]
        fy=[x['fit'][1] for x in v if x.get('fit')]
        print(k,'n%3d'%len(v),'applied dxy (%+.3f,%+.3f) dyaw %+.2fdeg'%(sx,sy,math.degrees(syaw)),'lat_after first %+.3f last %+.3f'%(la[0],la[-1]) if la else '', 'fit_y last %+.3f'%fy[-1] if fy else '', 'refs',len(refs), dict(dec))
