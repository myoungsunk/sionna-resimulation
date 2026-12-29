from pathlib import Path
import hashlib,json,numpy as np
a=json.load(open('BANK_MANIFEST.json'))
b=json.load(open('frozen.json'))
for n,h in a['source_raw_file_sha256'].items():assert b['source_raw_file_sha256'][n]==h,n
for n,h in a['npz_sha256'].items():
    assert hashlib.sha256(Path(n).read_bytes()).hexdigest()==h,n
    with np.load(n) as new,np.load('/ref/'+n) as old:
        assert np.array_equal(new['freqs_hz'],np.linspace(6e9,7e9,513))
        assert np.array_equal(new['theta_deg'],old['theta_deg']) and np.array_equal(new['phi_deg'],old['phi_deg'])
        for k in ['e_theta','e_phi']:
            v=new[k]
            assert np.isfinite(v).all() and v.shape==(513,181,361)
            assert np.array_equal(v[256],old[k][128])
        print('OK',n,h)
