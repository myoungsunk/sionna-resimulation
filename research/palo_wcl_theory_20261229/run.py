from pathlib import Path
import sys,subprocess
root=Path(__file__).resolve().parent
for name in ['unpack','static','geometry','replay_tests','resets','robust_mount','margin','summaries','factors','checks','direction']:
 print('Starting',name,flush=True)
 cmd=[sys.executable,'-X','utf8',name+'.py']
 if name=='margin':cmd+=['replay','tables']
 subprocess.run(cmd,cwd=root,check=True)
if (root/'figures.py').exists():subprocess.run([sys.executable,'-X','utf8','figures.py'],cwd=root,check=True)
print('Completed')
