import csv, hashlib, glob, os, platform, numpy, pandas, matplotlib, datetime
sha = lambda p: hashlib.sha256(open(p,'rb').read()).hexdigest()
out=[]
for tag,f in (('stored','parity_stored.tmp.csv'),('fromzip','parity_C_fromzip.csv')):
    r=list(csv.reader(open(f,encoding='utf-8'))); hdr=r[0]
    out += [[f'{tag}|{x[0]}']+x[1:] for x in r[1:] if tag=='stored' or not x[0].startswith(('arith','guide'))]
exp='e0dfe034ba89efdf9fd4431300829d4cfcc762fcc912fa85fd8094f52ffed5f0'; got=open('zip_sha256.txt').read()[:64]
out.append(['fromzip|zip_sha256',exp,got,'','exact','','rerun','MATCH' if exp==got else 'MISMATCH'])
csv.writer(open('parity_C.csv','w',newline='',encoding='utf-8')).writerows([hdr]+out)
from collections import Counter; print(Counter(x[-1] for x in out)); [print(x[0],x[3],x[5]) for x in out if x[-1]!='MATCH']
ver=f'{platform.platform()}; Python {platform.python_version()}; numpy {numpy.__version__}; pandas {pandas.__version__}; matplotlib {matplotlib.__version__}; GNU bash 5.2.37'
t=lambda n:open(n).read().strip()
runs={'run_stored':('bash run_all.sh',t('run_stored_start.txt')+'/'+t('run_stored_end.txt')),
 'run_fromzip':('bash run_all.sh --from-zip D:/SLAM_bot/artifacts/CIR_RAW_PACKAGE_20261214/CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip',t('run_fromzip_start.txt')+'/'+t('run_fromzip_end.txt'))}
c='76dbd698'; m=[]
root=os.getcwd().replace('\\','/')
for f in sorted(glob.glob('original_*/*')+['original_run_manifest.json']):
    if 'worktree' in f: continue
    m.append([c,f'{root}/{f}'.replace('\\','/'),sha(f),'original','','git archive (core.autocrlf=false)','',''])
for r,(cmd,ts) in runs.items():
    code=t(r+'.log').splitlines()[-1].replace('exit=','')
    for f in sorted(glob.glob(r+'/**/*',recursive=True)):
        if os.path.isfile(f):
            role='rerun_output' if ('\\out\\' in f or '\\figs\\' in f) else 'input_or_script'
            m.append([c,f'{root}/{f}'.replace('\\','/'),sha(f),role,ver,cmd,code,ts])
m.append(['', 'D:/SLAM_bot/artifacts/CIR_RAW_PACKAGE_20261214/CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip',got,'external_input','','','',''])
now=datetime.datetime.now(datetime.timezone.utc).strftime('%FT%TZ')
for f in ('compare_C.py','finish_C.py','parity_C.csv','run_stored.log','run_fromzip.log'): m.append(['',f'{root}/{f}',sha(f),'check_script_or_log',ver,'','',now])
csv.writer(open('manifest_C.csv','w',newline='',encoding='utf-8')).writerows([['commit','path','sha256','role','versions','command','exit_code','timestamp_utc']]+m); print(len(m),'manifest rows')
d=pandas.read_csv('original_out/sweep_pose_times.csv'); d=d[d.campaign!='campaign_superseded']
g=d.groupby(['campaign','station','boot']); s=pandas.DataFrame({'n':g.size(),'uniq':g.angle_deg.nunique(),'uniq_complete':d[d.status=='COMPLETE'].groupby(['campaign','station','boot']).angle_deg.nunique()}).fillna(0)
s=s[s.n>=35]; print('stations n>=35:',len(s),'36 unique headings:',(s.uniq>=36).sum(),'36 unique COMPLETE:',(s.uniq_complete>=36).sum(),'complete range',s.uniq_complete.min(),s.uniq_complete.max(),'median',s.uniq_complete.median())
