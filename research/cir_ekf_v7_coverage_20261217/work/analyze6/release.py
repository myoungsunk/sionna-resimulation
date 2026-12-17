from analyze import *
import re
from PIL import Image
from matplotlib import __version__ as mpl_v
rec=js(a/'record.json')
for n,h in rec['inputs'].items():assert sha(ws/n)==h
for n,h in rec['outputs'].items():assert sha(out/n)==h
draft=w/'_workspace/2026-12-15-011-4fd1/01_input.txt'
doc=out/'00_v6_KO.md'
src=draft.read_text(encoding='utf8');txt=doc.read_text(encoding='utf8')
assert txt.count('<!-- HUMANIZE-SUMMARY -->')==1
nums=lambda s:sorted(re.findall(r'\d+(?:\.\d+)?%?',s.split('<!-- HUMANIZE-SUMMARY -->')[0]))
assert nums(src)==nums(txt)
assert all((out/n).is_file() for n in re.findall(r'\]\((.+?)\)',txt))
images={}
for p in out.glob('*.png'):
 with Image.open(p) as im:
  images[p.name]=im.size
  im.verify()
assert len(images)==4
e=csv(out/'v6_ContTpl_RX_fixed_8.csv')
d=csv(out/'EKF_by_drive.csv').query("model=='M5' and basis=='R2' and segment=='full'")
t=csv(out/'EKF_summary.csv').query("model=='M5' and window=='R2' and cohort=='All8'")
m=rec['methods'][4]
assert len(d)==168 and len(t)==21 and len(e)==8
assert e.run.tolist()==runs and (e.S2_rms_gain_pct>0).all() and e.both_improved.sum()==4
assert e.loc[2,'head_wins']==0 and e.loc[2,'xy_wins']==0
assert (d.query("run=='r30_b_loop3' and method!='PRIMARY'")[['head_gain_pct','xy_gain_pct']]<0).all().all()
assert (e.n_seeds_last60_gt6.sum(),e.primary_n_seeds_last60_gt6.sum())==(3,11)
assert (e.loc[3,'n_seeds_last60_gt6'],e.loc[3,'primary_n_seeds_last60_gt6'])==(2,10)
assert (d.query("method!='PRIMARY' and regime=='C6_matched'").groupby('method')[['head_gain_pct','xy_gain_pct']].mean()<0).all().all()
print(e[['head_gain_pct','xy_gain_pct','S2_rms_gain_pct']].mean().round(4))
assert (t[t.method.str.startswith('V6_')].query('head_mean_pct>0 and xy_mean_pct>0').regime.tolist()==['C7_fixed'])
print(t[t.method==m][['regime','head_mean_pct','xy_mean_pct','both_wins']].round(4))
rr=csv(out/'R5_LOSO.csv').query("model=='M5'")
for q,u in rr.groupby('method'):
 z=u[u.zone!='all']; y=u[u.zone=='all'].iloc[0]
 compare((np.average(z.loso_rms**2,weights=z.n_pose))**.5,y.loso_rms)
 k=d[(d.method==q)&(d.regime==reg[2])].kappa_s_used
 compare(k,7.309*y.kappa_s_sweep/rr[(rr.method=='PRIMARY')&(rr.zone=='all')].kappa_s_sweep.item(),.000051)
rec.update(release=stamp(),status='Reaggregation and self-check complete. Existing replays only. No independent audit, new data or adoption.',figures_px=images,matplotlib=mpl_v,code={p.name:sha(p) for p in a.glob('*.py')},delivered={p.name:sha(p) for p in out.iterdir() if p.is_file() and p.name!='checks.json'})
rec['verified'].update(chart_rows_R2_M5=len(d)-24,primary_reference='C6_matched PRIMARY',R5_pooled_RMS_rechecked=True,kappa_s_ratio_rechecked=True,report_numbers_unchanged=True)
dump(out/'checks.json',rec)
print(images,'verified',len(rec['delivered']))

