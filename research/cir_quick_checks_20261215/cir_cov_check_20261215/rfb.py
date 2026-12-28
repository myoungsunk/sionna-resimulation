import struct, json, zlib
import numpy as np
WIRE=struct.Struct('<IBBHIIII'); MAGIC=struct.pack('<I',0x35424652)
def frames(path):
    d=open(path,'rb').read(); i=0; n=len(d)
    while True:
        j=d.find(MAGIC,i)
        if j<0 or j+WIRE.size>n: return
        magic,ver,kind,hb,seq,jb,rb,crc=WIRE.unpack_from(d,j)
        if ver!=1 or hb!=WIRE.size or jb>200000 or rb>1000000 or j+hb+jb+rb>n: i=j+1; continue
        hdr=d[j:j+20]; body=d[j+hb:j+hb+jb+rb]
        c=zlib.crc32(hdr); c=zlib.crc32(body[:jb],c)
        if rb: c=zlib.crc32(body[jb:],c)
        if (c&0xffffffff)!=crc: i=j+1; continue
        try: o=json.loads(body[:jb].decode())
        except Exception: i=j+1; continue
        yield o, body[jb:]; i=j+hb+jb+rb
def probes(path):
    """yield dict per received tag probe with complex cir"""
    for o,raw in frames(path):
        if o.get('event')!='RESULT' or o.get('role')!='tag': continue
        for e in o.get('rx',[]):
            if not e.get('received') or e.get('cir_samples')!=992: continue
            blob=raw[e['wire_cir_offset']:e['wire_cir_offset']+3968]
            a=np.frombuffer(blob,'<i2').astype(float)
            if zlib.crc32(blob)&0xffffffff!=e['cir_crc']: continue
            yield dict(txn=o.get('txn'),typ=e['type'],ctrl=e['ctrl'],fp=e['fp_index'],rxpacc=e['rxpacc'],fp_dbm=e.get('fp_dbm'),
                       rx_dbm=e.get('rx_dbm'),f=(e.get('f1'),e.get('f2'),e.get('f3')),cir_pwr=e.get('cir_pwr'),noise=e.get('std_noise'),
                       rx_hw=e.get('rx_hw'),fp_unc=e.get('fp_dbm_uncorrected'),rx_unc=e.get('rx_dbm_uncorrected'),sat=e.get('cir_saturated_samples'),c=a[0::2]+1j*a[1::2],keys=list(e.keys()))
