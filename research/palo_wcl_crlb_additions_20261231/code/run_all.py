import subprocess, sys; from pathlib import Path
H = Path(__file__).resolve().parent; (H.parent/'results').mkdir(exist_ok=True); log = ''
for f in ('01_nadir_crlb.py', '02_gaussian_check.py', '03_trajectory_crlb.py', '04_heldout_and_interpolation.py'):
    r = subprocess.run([sys.executable, str(H/f)], capture_output=True, text=True); log += '=== %s\n%s%s\n' % (f, r.stdout, r.stderr); assert r.returncode == 0, log
(H.parent/'results/run.log').write_text(log, encoding='utf-8'); print(log)
