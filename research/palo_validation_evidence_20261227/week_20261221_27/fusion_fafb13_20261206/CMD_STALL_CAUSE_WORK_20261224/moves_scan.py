import tarfile,json,glob
B='D:/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/run3_fafb_20261128/fusion_fafb13_20261206/R49H_FIELD_20261222/tars/'
for t in sorted(glob.glob(B+'moves*')):
    T=tarfile.open(t)
    for m in T:
        if m.name.endswith('runtime_diagnostics.jsonl') and 'validation' not in m.name:
            rows=[]
            for l in T.extractfile(m).read().decode('utf8','replace').splitlines():
                try: rows.append(json.loads(l))
                except Exception: pass
            s=rows[0]['mono']; g=sorted(((round(b['mono']-a['mono'],3),round(a['mono']-s,1),a['event'],b['event']) for a,b in zip(rows,rows[1:])),reverse=True)[:4]
            L=[(round(d['mono']-s,2),d.get('reason')) for d in rows if d['event']=='LATCH']
            print(t[-22:-7],m.name.split('/')[0][:24],'len',round(rows[-1]['mono']-s,1),L,g if L else '')
            if L and 'STALE' in str(L):
                t0=s+L[0][0]
                for d in rows:
                    if -.6<d['mono']-t0<.12: print('   ',round(d['mono']-t0,3),d['event'],{k:(round(d[k]-t0,3) if k in('source_mono','receipt') else d[k]) for k in('source_mono','receipt','v','w','lt_wall','lt_cpu','lt_cmd','graph_age_max_s','reason') if k in d})
