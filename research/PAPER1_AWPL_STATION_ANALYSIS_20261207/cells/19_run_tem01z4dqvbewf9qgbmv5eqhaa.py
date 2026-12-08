# cell 19 | run run_tem01z4dqvbewf9qgbmv5eqhaa | status succeeded | admitted 2026-12-07T09:32:25.282Z
# nadir 0° rfb5 frame 구조 확인 (CIR slot, rx 항목)
# group: CIR 디코딩과 두 포트 CIR overlay (nadir)
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import struct, zlib, json, numpy as np
WIRE = struct.Struct('<IBBHIIII'); MAGIC = struct.pack('<I', 0x35424652)
def frames(path):
    b = open(path,'rb').read(); i = 0; out=[]
    while True:
        i = b.find(MAGIC, i)
        if i < 0 or i+WIRE.size > len(b): break
        magic, ver, kind, hb, seq, jb, rb, crc = WIRE.unpack(b[i:i+WIRE.size])
        if ver!=1 or hb!=WIRE.size or jb>200000 or rb>1000000 or i+WIRE.size+jb+rb>len(b): i+=1; continue
        body = b[i+WIRE.size:i+WIRE.size+jb+rb]
        c = zlib.crc32(body, zlib.crc32(b[i:i+20])) & 0xffffffff
        if c!=crc: i+=1; continue
        try: obj=json.loads(body[:jb].decode())
        except Exception: i+=1; continue
        out.append((obj, body[jb:], kind, seq)); i += WIRE.size+jb+rb
    return out
base="/mnt/user-data/uploads/mode6_rf/"
p = base+"P001/capture/route_402790574/point_0001/attempt_01/tag_raw.rfb5"
fr = frames(p)
print(len(fr))
from collections import Counter
print(Counter((f[0].get('event'), f[0].get('role'), len(f[1])) for f in fr).most_common(12))
for obj, raw, kind, seq in fr:
    if obj.get('event')=='RESULT' and len(raw)>0:
        s = json.dumps(obj); print(len(s)); print(s[:4500]); break

