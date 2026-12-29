"""Reapply the frozen G2 no-sign-flip convention after linear spline evaluation."""
from pathlib import Path
import json,hashlib,numpy as np
manifest=json.load(open('BANK_MANIFEST.json'))
frozen=json.load(open('frozen.json'))
for name,h in manifest['source_raw_file_sha256'].items():
    assert frozen['source_raw_file_sha256'][name]==h
out=Path('noflip')
out.mkdir(exist_ok=True)
manifest['fft_convention']='G2 noflip, raw HFSS E_phi, remove former CP2 sign inversion prior to field synthesis'
for name,h in manifest['npz_sha256'].items():
    src=Path(name)
    assert hashlib.sha256(src.read_bytes()).hexdigest()==h
    fields=dict(np.load(src))
    fields['e_phi']*=-1
    with np.load('/previous/measured_P1/'+name if name.startswith('RH') else '/ref/'+name) as z:
        assert np.array_equal(fields['freqs_hz'],np.linspace(6e9,7e9,513))
        for key in ['theta_deg','phi_deg']:assert np.array_equal(fields[key],z[key])
        for key in ['e_theta','e_phi']:
            assert fields[key].shape==(513,181,361) and np.isfinite(fields[key]).all()
            assert np.array_equal(fields[key][256],z[key][128]),(name,key)
    dest=out/name
    np.savez(dest,**fields)
    manifest['npz_sha256'][name]=hashlib.sha256(dest.read_bytes()).hexdigest()
    print('CHECKED',name,manifest['npz_sha256'][name])
manifest['bank_content_sha256']=hashlib.sha256(json.dumps({k:v for k,v in manifest.items() if k!='bank_content_sha256'},sort_keys=True,separators=(',',':')).encode()).hexdigest()
(out/'BANK_MANIFEST.json').write_text(json.dumps(manifest,indent=2))
