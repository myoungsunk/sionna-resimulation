from pathlib import Path
import json, hashlib, numpy as np, subprocess,sys
import build_ffd_bank_257 as mod; src=Path(sys.argv[1]); old=json.load(open("frozen.json"))
ports=['LP_plus45','LP_minus45','RHCP']
for port in ports:
    for f in range(6000,7001,25):
        name=f'{port}/{f}MHz.ffd'
        assert hashlib.sha256((src/name).read_bytes()).hexdigest()==old['source_raw_file_sha256'][name],name
print('Verified 123 raw input SHA256',flush=True)
mod.PORTS=ports
mod.N_BINS=513
mod.FREQ_START=6e9
mod.FREQ_SPACING=1e9/512
mod.TARGET_FREQS=np.linspace(6e9,7e9,513)
sys.argv=['build','--ffd-root',str(src),'--out','banks']
mod.main()
