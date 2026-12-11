# RFB5 기록 읽기(anchor.py와 같은 틀). 읽기 전용.
import struct, json
W = struct.Struct('<IBBHIIII'); MAGIC = 0x35424652
def records(path):
    b = open(path, 'rb').read(); i = 0
    while i + W.size <= len(b):
        m, v, k, h, seq, nj, nr, crc = W.unpack_from(b, i)
        if m != MAGIC: i += 1; continue
        try: o = json.loads(b[i+h:i+h+nj])
        except Exception: i += 1; continue
        yield o, b[i+h+nj:i+h+nj+nr]; i += h + nj + nr
