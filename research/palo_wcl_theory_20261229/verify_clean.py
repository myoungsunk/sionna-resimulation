from pathlib import Path
import tempfile,sys,shutil,subprocess
root=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as w:
 t=Path(w)
 for src in root.glob('*.py'):
  if src.name not in ['report.py','figures.py','verify_clean.py','prepare.py','pack.py']:shutil.copy(src,t)
 shutil.copytree(root/'input',t/'input')
 with (root/'verify.log').open('wb') as f:status=subprocess.run([sys.executable,'-X','utf8','run.py'],stdout=f,stderr=subprocess.STDOUT,cwd=t)
 if status.returncode: print((root/'verify.log').read_text(encoding='utf8')[-1250:]);sys.exit(1)
 missing=[p.name for p in (root/'tables').glob('*.csv') if not (t/'tables'/p.name).exists()]
 diff=[p.name for p in (t/'tables').glob('*.csv') if p.read_bytes()!=(root/'tables'/p.name).read_bytes()]
 print(len(list((t/'tables').glob('*.csv'))),'tables regenerated. Missing',missing,'different',diff)
 assert not (missing or diff)
