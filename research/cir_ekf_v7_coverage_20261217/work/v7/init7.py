from common7 import *
def git(*args):return subprocess.check_output(['git','-C',str(repo),*args],text=True).strip()
vm=read(prev/'manifest.json')
for n,h in vm['governance'].items():ck(Path.home()/'.codex/research-governance'/n,h)
ck(old/'mapping.json',lock['mapping']);ck(old/'lock.json',vm['prior_lock']);ck(v5/'manifest.json',vm['prior_stage'])
assert git('rev-parse','HEAD')=='594510c02f5365feb3c820e97be60ca1f4b52831'
assert not git('status','--porcelain','--untracked-files=no')
m={k:vm[k] for k in ['repo','branch','governance','r30_raw_commit','cir_commit','prior_lock','prior_stage']}
m.update(upstream=git('rev-parse','HEAD'),dirty=False,question='CIR-v7-polarimetric-R5-R13-R30',role='IMPLEMENTER / self-check only',thread=os.environ['CODEX_THREAD_ID'],run=sys.argv[1],created=stamp(),versions=[sys.version,np.__version__,pd.__version__,scipy.__version__],attachment_sha256=sha(Path(sys.argv[2])),code={n:sha(a/n) for n in ['supplied7.py','common7.py','init7.py','extract7.py']},helpers={'common6':sha(prev/'common6.py')},routes=routes,ms=ms,refs=refs,
 contract='Attached event 8 source. Stationary R5 filter fit only. compute_rx_hw_delta_BA_ns, estimate_r5_hardware_delay_offset_ns near balanced only, batched_mp_cfar_and_poles, apply_strong_port_guided_los_transfer, extract_6_methods_v7, fit_26_stations_and_null_far_loso. Keep 6 methods, common |s_PRIMARY|>0.70 and zones. S2 all, M5 22; EKF R2 M5 20 seeds H2 A ZUPT gate 10.83 continuous R evaluated at current filter state, k_r=6.98 k_s=7.309 C7 fixed and C6 matched. No retuning. Preserve frozen R30 references/starts. Match R5, observations, S2 and seed metrics to previous PRIMARY and both ContTpl controls. Descriptive results only. No holdout, independent audit, adoption, absolute LoS or calibrated false alarm claim.')
save(a/'manifest.json',m)
print(m['run'],m['versions'])
