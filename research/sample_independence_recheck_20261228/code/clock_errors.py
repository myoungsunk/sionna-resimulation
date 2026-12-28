"""usage: clock_errors.py <clock_sync.py of the drive kit> <folder with <drive>/timesync.jsonl and clock_fit.json>
line error of each drive with the drive kit's own clock_sync.session_fit (unchanged); LF and LR must give back their stored values"""
import sys,json,types,importlib.util
from pathlib import Path
m=types.ModuleType('rf_deadline'); m.checkpoint=lambda *a:None; sys.modules['rf_deadline']=m
s=importlib.util.spec_from_file_location('cs',sys.argv[1]); cs=importlib.util.module_from_spec(s); s.loader.exec_module(cs)
for d in sorted(Path(sys.argv[2]).iterdir()):
    b=[]
    for l in (d/'timesync.jsonl').read_text().splitlines():
        o=json.loads(l); x=o.get('burst')
        if x: b.append(dict(x,_stream=True) if 'stream' in o else x)
    k=json.loads((d/'clock_fit.json').read_text()); f=cs.session_fit(b)
    print(json.dumps(dict(drive=d.name,line_error_ns=f.get('line_error_ns'),stored=k.get('line_error_ns'),wall_step_ns=f['wall_step_ns'],stored_wall=k['wall_step_ns'],slope_same=f['slope_ns_per_us']==k['slope_ns_per_us'],loo=f.get('loo_line_shift_ns'),quiet=f.get('quiet_line_vs_envelope_ns'),end=f.get('end_quiet_burst'),wall_minus_mono=k['wall_minus_mono_ns'])))
