set -eu
case "$1" in
   P3) src=.;lo=4464;end=7488;;
   P2) src=.;lo=0;end=4464;;
   P1) src=../ideal_bc;lo=0;end=1512;;
   Office) src=../office_ext;lo=0;end=1512;;
   P1_1GHz) src=../wide_ext;lo=0;end=1512;;
   *) exit 2;;
esac
python3 - "$src" "$lo" "$end" "$1" <<'PY'
from pathlib import Path
import time,sys
p=Path(sys.argv[1])
files=[p/'bc'/('el_%04d.npz'%i) for i in range(int(sys.argv[2]),int(sys.argv[3]))]
if sys.argv[4]=='P1_1GHz':files.extend(p/('fit_%03d.npz'%i) for i in range(21))
while True:
    missing=sum(not a.exists() for a in files)
    if not missing:break
    time.sleep(45)
time.sleep(3)
PY
bash finish_sets.sh "$1"
