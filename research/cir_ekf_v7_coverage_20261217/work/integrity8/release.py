from verify_report import *
import sys
g=txt(rd/'gates.json')
g=json.loads(g[g.index('{'):]);assert g['gate']['exit_code']==0
rate=f"{g['change_rate']['rate']*100:.1f}%"
a=txt(rd/'01_input.txt')
assert a==txt(base/'draft.txt')
sep='<!-- HUMANIZE-SUMMARY -->'
b,log=txt(rd/'final.md').split(sep)
for reg in [r'\d[\d,.]*\d|\d',r'[A-Za-zακσ_]+',r'\]\(([^)]+)\)',r'°|%p|%|±',r'(?m)^#+.*$',r'(?m)^\|.*$']:
    assert re.findall(reg,a)==re.findall(reg,b),reg
assert b.count('55.80 cm')==1
b=b.replace('55.80 cm','55.79 cm')
validate_report(b)
e=json.loads(txt(base/'evidence.json'))
extra=json.loads(txt(base/'extra.json'))
for n,h in e['hashes'].items():assert sha(out/n)==h
assert extra['output']==sha(out/'yaw_crosscheck.csv')
assert sha(base/'stats.py')==e['stats_code'] and sha(base/'aggregate.py')==e['aggregate_code']
assert all(r['results'][k]['exact_t_error_P3'] for r in e['observations'].values() for k in ('C6_PRIMARY','SG000'))
notes=txt(base/'editlog.txt').strip().replace('RATE',rate)
b+='<details>\n<summary>문장과 수치 검토 기록</summary>\n\n'+notes+'\n\n</details>\n\n'+sep+'\n'+log.strip()+'\n'
assert b.count(sep)==1
(out/'final.md').write_text(b,encoding='utf-8')
cfg=e['configuration']
receipt={k:cfg[k] for k in ('question','run','repo','branch','upstream','governance','role','methods','contract','measures','versions')}
receipt.update(total_per_method=e['samples_per_method'],tables=e['rows'],timelines_pose_errors_cov3_exact=True,seed_metrics_max_abs_diff=e['comparison_max_abs'],posthoc=extra,field_notes={'method':'C6_PRIMARY, SG000=StrongGuide alpha=0 (matched)','by_drive':'All time-seed pairs per drive except seed median RMSE, longest_s, span_total_s, episodes. _worst_s denotes max across seeds. *_max over all epochs and seeds.','macro':'Unweighted mean of by_drive metrics (including counts, percentiles and maxima), not pooled extrema or sample fractions.','comparison':'lower, equal, higher count the direction of SG000 relative to C6_PRIMARY regardless of desirability.','cal6_pp':'Mean absolute calibration gap at 50, 68.27, 80, 90, 95, 99 percent. gap95_pp absolute (calibration.csv uses signed gap_pp and abs_gap_pp).','ratio95':'sqrt(NEES/95% cutoff), not a validated protection level.','acf':'Pearson correlation within seed, then mean across seeds. Gaps >1.5 times median valid update interval break lag pairs.','nees':'Mean, except nees_seed_median. Degrees of freedom 1 per scalar, 2 xy, 3 pose.','nis':'Mean before gate, within valid scalar candidates, no missing values filled.','excursions':'Only yaw, xy, pose, lat. Zero-based, times relative to first scored epoch. edge_or_gap flags a boundary or a gap. No alarm event meaning.','gaussian_nll':'Mean Gaussian negative log density with errors in m and rad, including constant.','R_mean':'Measurement variance incl. kappa. S_mean is innovation variance.'},sources={r:{'start':j['start'],'completed':j['completed'],'code':j['kernel'],'trace_hashes':{k:cfg['inputs'][next(f for f in cfg['inputs'] if (r+'-main-1') in f and f.endswith(k+'.npz'))] for k in ('C6_PRIMARY','SG000')},'result':j['results']} for r,j in e['observations'].items()},files={p.name:sha(p) for p in out.iterdir() if p.suffix in ('.csv','.md','.png')})
(out/'verification.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False),encoding='utf-8')
release=out.parent/'CIR_integrity8.zip'
with zipfile.ZipFile(release,'w',compression=zipfile.ZIP_DEFLATED) as z:
 for p in sorted(out.iterdir()):z.write(p,arcname=p.name)
with zipfile.ZipFile(release) as z:
 assert z.testzip() is None and len(z.namelist())==15
 for n,h in receipt['files'].items():assert hashlib.sha256(z.read(n)).hexdigest()==h
(base/'published.json').write_text(json.dumps(dict(zip_sha256=sha(release),completed=datetime.datetime.now().astimezone().isoformat(),cmd=sys.argv,hashes={x.name:sha(x) for x in base.glob('*.py')},editorial=notes),indent=2,ensure_ascii=False),encoding='utf-8')
print('verified',rate,len(receipt['files']),release.stat().st_size,sha(release))
