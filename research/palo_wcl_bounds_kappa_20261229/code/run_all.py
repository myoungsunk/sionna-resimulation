"""Run every step in order and write results/logs/<step>.log. python -X utf8 code/run_all.py"""
import subprocess, sys, time
from pathlib import Path
C = Path(__file__).resolve().parent; L = C.parent/'results/logs'; L.mkdir(parents=True, exist_ok=True)
STEPS = [('s01_sweep_noise_model', []), ('s02_sweep_structure', []), ('s03_drive_correlation', []), ('s04_route_bounds', []), ('s05_table1_fig6', []), ('s06_update_interval', []), ('s06_update_interval', ['--fixed']), ('s07_theory_checks', []), ('s08_baseline_comparison', []), ('s09_theory_backups', []), ('s10_ambiguity_capture', [])]
for name, arg in STEPS:
    t = time.time(); r = subprocess.run([sys.executable, '-X', 'utf8', str(C/f'{name}.py'), *arg], cwd=C, capture_output=True, text=True); tag = name+('_fixed' if arg else '')
    (L/f'{tag}.log').write_text(r.stdout+(('\n[stderr]\n'+r.stderr) if r.returncode else ''), encoding='utf8'); print(tag, 'exit', r.returncode, '%.0f s' % (time.time()-t), flush=True)
    if r.returncode: print(r.stderr[-2000:]); sys.exit(1)
