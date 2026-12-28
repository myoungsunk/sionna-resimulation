import io,sys,time,zlib,pickle
from pathlib import Path
import numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0,'/home/user/dl/r5/x/tools/vendor')
from rf_transport import read_frame
ROOT=Path('/home/user/dl/r5/x')
IDX=pd.read_csv(ROOT/'R5_station_sweep/INDEX.csv')
def one(i):
    r=IDX.iloc[i]; data=(ROOT/r.path).read_bytes(); b=io.BytesIO(data); out=[]
    while b.tell()<len(data):
        try: fr=read_frame(b.read,time.monotonic()+0.5)
        except TimeoutError: break
        o=fr.obj
        if o.get('event')!='RESULT' or o.get('role')!='tag': continue
        for e in o.get('rx',[]):
            if not e.get('received') or 'cir_samples' not in e: continue
            blob=fr.raw[e['wire_cir_offset']:e['wire_cir_offset']+4*e['cir_samples']]
            a=np.frombuffer(blob,'<i2').reshape(-1,2).astype(np.int64)
            assert e['cir_samples']==992 and int((a**2).sum())==e['cir_energy'] and zlib.crc32(blob)&0xffffffff==e['cir_crc']
            c=(a[:,0]+1j*a[:,1]); k=int(np.floor(e['fp_index']))
            if k-80<0 or k+20>992: continue
            out.append(dict(row=i,txn=o.get('txn'),typ=e['type'],ctrl=e['ctrl'],fp=e['fp_index'],rxpacc=e['rxpacc'],rx_hw=e['rx_hw'],
                            fp_dbm=e['fp_dbm'],f=(e['f1'],e['f2'],e['f3']),w=c[k-80:k+20].astype(np.complex64)))
    return out
if __name__=='__main__':
    with Pool(4) as p: R=p.map(one,range(len(IDX)),chunksize=8)
    L=[x for r in R for x in r]; print('files',len(IDX),'probes',len(L))
    pickle.dump(L,open('sw_cir.pkl','wb'))
