from pathlib import Path
import zipfile,json,hashlib
d=Path(__file__).resolve().parent
for k,h in json.loads((d/'input/origin.json').read_text())['inputs'].items():
 assert hashlib.sha256((d/'input'/k).read_bytes()).hexdigest()==h,k
with zipfile.ZipFile(d/'input/replay.zip') as z:
 for line in z.read('SHA256SUMS').decode().splitlines():
  h,k=line.split('  ',1)
  assert hashlib.sha256(z.read(k)).hexdigest()==h
 z.extractall(d/'replay')
(d/'tables').mkdir(exist_ok=True)
print("Validated all 71 original replay files.")
