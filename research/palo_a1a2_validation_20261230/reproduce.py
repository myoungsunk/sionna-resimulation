"""Launch from a clean copy of the unzipped folder. Requires Python 3.11+."""
from pathlib import Path
import os,sys,subprocess,hashlib,zipfile
base=Path(__file__).resolve().parent
os.chdir(base)
def call(*arg):
 print('Running',*arg,flush=True)
 subprocess.run([sys.executable,'-X','utf8',*arg],check=True)
def check():
 for line in Path('SHA256SUMS').read_text().splitlines():
  h,p=line.split('  ',1)
  if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h:raise ValueError(p)
 print('Package checksums OK')
if '--verify' in sys.argv:check()
if '--raw' in sys.argv:
 if not os.environ.get('LANE_PATH'):raise ValueError('Set LANE_PATH to the raw tar directory')
 for script in ('audit','cache','extract'):call(script+'.py')
for script in ('center_check','analysis','contrasts'):call(script+'.py')
if '--drives' in sys.argv:
 call('reference/unpack.py')
 call('check_drives.py','reference')
call('freeze.py')
if '--charts' in sys.argv:call('charts.py')
if '--pdf' in sys.argv:call('report.py')
