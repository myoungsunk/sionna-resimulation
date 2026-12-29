"""Extract only the fields used here from the Dec 9 data release and the public Dec 29 replay."""
import sys,hashlib,json,io,zipfile,shutil
from pathlib import Path
import pandas as pd
p=Path(__file__).resolve().parent/'input'
p.mkdir(exist_ok=True)
z=zipfile.ZipFile(sys.argv[1]); names=['04_eq5_analysis/upstream/rt_meas_matched_fp.csv','01_measurement/rf_probes_r5.csv']
sha=lambda v:hashlib.sha256(v).hexdigest()
cols=['new_name','rf_dir','txn','txn_ok','probe_sequence','probe','route','fp_dbm','rx_dbm','rx_hw']
(p/'rt.csv').write_bytes(z.read(names[0]))
pd.read_csv(z.open(names[1]),usecols=cols).to_csv(p/'ports.csv.gz',columns=cols,index=False,compression={'method':'gzip','mtime':0})
shutil.copyfile(sys.argv[2],p/'replay.zip')
assert sha((p/'replay.zip').read_bytes())=='d63b6c77460320453e99de902fc0108e1a14a6bbd82a45db388256719c239d66'
(p/'origin.json').write_text(json.dumps(dict(replay_commit='a548dec032d959b2004e0b2a95752a7ee2201c7e',station_commit='a5b3b7e0b6019b55e1adac20ce34f37bb57f2470',station_archive=Path(sys.argv[1]).name,original_sha256={n:sha(z.read(n)) for n in names},inputs={f:sha((p/f).read_bytes()) for f in ['replay.zip','rt.csv','ports.csv.gz']}),indent=2),encoding='utf8')
