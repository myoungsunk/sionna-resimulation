"""Rebuild the standalone 71-member analysis ZIP from the exact files in Git."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipInfo,ZipFile,ZIP_DEFLATED

base=Path(__file__).resolve().parents[1]
out=base/'rendered'
out.mkdir(exist_ok=True)
target=out/'PALO-WCL-theory.zip'
original='8f899a76c15c19926179011f5d94380fc034edc18b6346efc42db60753695670'
items={}
for line in (base/'SHA256SUMS').read_text(encoding='ascii').splitlines():
    h,k=line.split('  ',1)
    assert base in (base/k).resolve().parents
    v=(base/k).read_bytes()
    assert sha256(v).hexdigest()==h,k
    items[k]=v
assert len(items)==70
items['SHA256SUMS']=(base/'SHA256SUMS').read_bytes()
with ZipFile(target,'w',compression=ZIP_DEFLATED,compresslevel=8) as z:
    for k,v in items.items():
        # Preserve the two original member timestamps (KST) and host metadata.
        t=32 if k<'tables/s2_response.csv' and k!='SHA256SUMS' else 34
        info=ZipInfo(k,(2026,12,29,13,44,t))
        info.create_system=0
        info.external_attr=25165824
        z.writestr(info,v,compress_type=ZIP_DEFLATED,compresslevel=8)
with ZipFile(target) as z:
    assert z.testzip() is None
    assert all(z.read(k)==v for k,v in items.items())
h=sha256(target.read_bytes()).hexdigest()
print('All 71 members verified.', h, 'Original archive hash matched:',h==original)
if h!=original:print('ZIP metadata or deflate implementation differs. All uncompressed bytes match.')
