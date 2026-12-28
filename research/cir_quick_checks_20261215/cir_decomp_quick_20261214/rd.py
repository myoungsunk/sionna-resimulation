import json,glob,numpy as np
exec(open('/home/user/work/drive/data/b_c2_r13_20261211/ekf_export/rfb5.py').read())
def probes(path):
    for o,raw in records(path):
        if len(raw)!=11904 or not o.get('ok'): continue
        out=[]
        for r in o['rx'][1:]:
            if r.get('cir_samples')!=992 or not r.get('received'): out.append(None); continue
            a=np.frombuffer(raw[r['wire_cir_offset']:r['wire_cir_offset']+3968],'<i2').astype(float)
            out.append(dict(type=r['type'],c=a[0::2]+1j*a[1::2],fp=r['fp_index'],rxpacc=r['rxpacc'],f=(r['f1'],r['f2'],r['f3']),fp_dbm=r.get('fp_dbm'),fp_unc=r.get('fp_dbm_uncorrected'),rx_hw=r['rx_hw'],sat=r['cir_saturated_samples'],noise=r['std_noise']))
        yield o['txn'],o,out
