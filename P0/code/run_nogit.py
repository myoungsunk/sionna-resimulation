"""기존 스크립트를 그대로 실행한다. 단, 스크립트 내부의 git 호출은 막는다(P0 git 제한: log/branch/status만).
사용: python -B run_nogit.py <script.py> [원 스크립트 인자...]"""
import runpy, subprocess, sys
from pathlib import Path
_popen = subprocess.Popen.__init__
def guarded(self, args, *a, **k):
    if (args if isinstance(args, str) else str(args[0])).split()[0].lower().endswith('git'):
        raise FileNotFoundError('git blocked by P0 runner')
    return _popen(self, args, *a, **k)
subprocess.Popen.__init__ = guarded
sys.argv = sys.argv[1:]
sys.path.insert(0, str(Path(sys.argv[0]).resolve().parent))
runpy.run_path(sys.argv[0], run_name='__main__')
