"""Launch one user-authorized run27_execute.sh, detached. One claim file per launch."""
import hashlib, json, os, subprocess, sys, time
from pathlib import Path
w = Path(sys.argv[1]).resolve()
last = int(sys.argv[2])
assert w.parent == Path('/mnt/experiment') and 1 <= last <= 27
stamp = time.strftime('%Y%m%dT%H%M%S')
with (w / f'run27_claim_{stamp}.json').open('x') as f:
    f.write(json.dumps(dict(created_wall_ns=time.time_ns(), last_station=last,
                            boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                            authorization=sys.argv[3])))
    f.flush(); os.fsync(f.fileno())
script = w / 'run27_execute.sh'
with (w / f'run27_launch_{stamp}.log').open('xb') as log:
    p = subprocess.Popen(['bash', str(script), str(w), str(last)], stdin=subprocess.DEVNULL, stdout=log,
                         stderr=subprocess.STDOUT, start_new_session=True, close_fds=True)
print(json.dumps(dict(pid=p.pid, script_sha256=hashlib.sha256(script.read_bytes()).hexdigest(), work=str(w), last=last)))
