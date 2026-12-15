import os,sys,hashlib,json,subprocess,datetime
from pathlib import Path
import numpy as np,pandas as pd, scipy
a=Path(__file__).resolve().parent
w=a.parent
root=w/'publish'/'research/cir_ekf_b_c2_20261215'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def git(*args):
    return subprocess.check_output(['git','-C',str(w/'publish'),*args],text=True).strip()
assert git('rev-parse','HEAD')=='b4209d8d1e39ef1cbf40d0d8b30711d3edf6f5c7'
H={k:h for h,k in (ln.split('  ',1) for ln in (root/'SHA256SUMS').read_text(encoding='utf8').splitlines())}
assert sha(root/'SHA256SUMS')=='9337af573271ce4c78afae6e4f9b6105df7c3125239bcf4f2c8bc41de89cb6df'
keys=[k for k in H if k.startswith(('stage/','work/diag/full/', 'work/diag/calibration/', 'outputs/cir_v4_B/inputs/', 'work/v4/ekf_input/','work/v4b/run/rf_txn_B_v4','outputs/ekf_v3_continuity_out/0')) or k in ['work/diag/bench_sessions.csv','work/diag/R5_pose_PRIMARY.csv'] or (k.startswith('work/gemini_full/') and k.split('/')[-1] in ['absorber_03.npz','reflection_02.npz','C2.npz','R5_sweep.npz'])]
for k in keys:assert sha(root/k)==H[k],k
m=json.loads((w/'cont/manifest.json').read_bytes())
for k,h in m['governance'].items():assert sha(Path.home()/'.codex/research-governance'/k)==h
code=(a/'as_supplied.py').read_text(encoding='utf8')
def ed(old,new):
    global code
    assert code.count(old)==1,old
    code=code.replace(old,new)
ed('dir=stage.parent','dir=out_dir')
ed('    old_ret = ','''    assert src_mod.count("_rrr_eval(St[:,0])") == 1
    old_ret = ''')
ed('                continue\n            rad = np.deg2rad(deg)','                raise ValueError("missing station")\n            rad = np.deg2rad(deg)')
ed('    out_df.to_csv(out_dir / f"rf_txn_{run}_v5.csv", index=False)', '''    import csv
    assert len(use_idx) == int(out_df["s_common_valid"].sum()) == {"B":2695,"C2":1407}[run]
    assert prim_max_err < 2e-6
    # Keep original transaction timestamps and floats intact.
    dst = out_dir / f"rf_txn_{run}_v5.csv"
    with base_csv_path.open(encoding="utf-8-sig",newline="") as fb, dst.open("w",encoding="utf8",newline="") as fw:
        inp=csv.reader(fb); writer=csv.writer(fw,lineterminator="\\n")
        assert next(inp)[:BASE_DRIVE_COLS_N]==base_df.columns.tolist()
        writer.writerow(out_df.columns)
        for orig, extra in zip(inp, out_df.iloc[:,BASE_DRIVE_COLS_N:].itertuples(index=False,name=None),strict=True):
            writer.writerow(orig[:BASE_DRIVE_COLS_N]+["" if pd.isna(v) else v for v in extra])
    pd.testing.assert_frame_equal(base_df,pd.read_csv(dst).iloc[:,:BASE_DRIVE_COLS_N],check_exact=True)''')
ed('    pts_df, model_df, zone_df, st_diag_df, r5_summary = fit_', '''    assert len(use_r5)==26090 and len(r5_repro)==895 and r5_prim_max_err<2e-6
    assert all(len(method_pose_s[m])==895 for m in METHODS)
    pts_df, model_df, zone_df, st_diag_df, r5_summary = fit_''')
ed('    pts_df.to_csv(out_dir', '''    assert r5_summary["eq5_source"]=="upstream_archive_exact" and r5_summary["used_upstream_model"]
    assert len(st_diag_df)==len(METHODS)*26 and len(zone_df)==len(METHODS)*6
    pts_df.to_csv(out_dir''')
ed('            rrr_c6 = ','''            np.testing.assert_allclose([np.median(per_c0.head_rmse),100*np.median(per_c0.xy_rmse)],
                {"B":[5.851413251730188,18.86046746700724],"C2":[2.157214,14.5768]}[run],rtol=0,atol=0.00005)
            rrr_c6 = ''')
ed('                segs = [("full", t0_b, end, False)]','''                if os.environ.get("V5_BASIS",basis)!=basis: continue
                segs = [("full", t0_b, end, False)]''')
ed('                        obs_df = base_x.assign', '''                        print(run,basis,model,m,flush=True)
                        if os.getenv("MANAGED_PROCESS_STOP_FILE") and Path(os.environ["MANAGED_PROCESS_STOP_FILE"]).exists(): raise SystemExit(2)
                        obs_df = base_x.assign''')
ed('                            for seg, lo, hi, excl in segs:', '''                            np.testing.assert_array_equal(per.seed.to_numpy(), np.arange(10,30))
                            assert all(np.isfinite(t).all() for t in [tt,h,xy,ne])
                            assert np.all(np.diff(tt)>0)
                            for seg, lo, hi, excl in segs:''')
ed('                                if seg == "full" and model == "M5":','''                                if seg == "full":
                                    np.testing.assert_allclose(per.head_rmse,h_rmse,atol=1e-12,rtol=0)
                                    np.testing.assert_allclose(100*per.xy_rmse,xy_cm,atol=1e-12,rtol=0)''')
ed('        seed_df.to_csv(out_dir / "05_', '''        seed_df.to_csv(out_dir/"seed_check_all_models.csv",index=False)
        seed_df[seed_df.model=="M5"].to_csv(out_dir / "05_''')
ed('    print("[5/5] Writing unified', '''    print("[5/5] Writing unified''')
ed('        "methods": list(METHODS),','''        "methods": list(METHODS),
        "template": {"rx_centers_dbm":tpl_model["rx_centers"].tolist(),"passband_indices":tpl_model["pb_idx"].tolist(),"edges_dbm":list(tpl_model["edges"])},''')
compile(code,'cir_purification_v5.py','exec')
(a/'cir_purification_v5.py').write_bytes(code.encode())
data=dict(question='CIR-v5-R5-B-C2-C6-C7',role='IMPLEMENTER/self-check',run='8bc77490-2725-433d-b31f-64dab21f1dee',thread=os.environ['CODEX_THREAD_ID'],governance=m['governance'],upstream=m['upstream'],source_commit=git('rev-parse','HEAD'),branch=git('branch','--show-current'),repo='myoungsunk/sionna-resimulation',all_input_hashes_verified=True,inputs={k:H[k] for k in keys},attachment=sha(Path(sys.argv[1])),as_supplied=sha(a/'as_supplied.py'),executed=sha(a/'cir_purification_v5.py'),prepare=sha(a/'prepare.py'),python=sys.version,numpy=np.__version__,pandas=pd.__version__,scipy=scipy.__version__,time=datetime.datetime.now().astimezone().isoformat(),changes=['Keep original drive fields','Use output scratch','Fail on coverage, values, C0 and hook issues','Partition EKF by run/basis; retain M4 internally, original M5 full file','Record template knots and band'],scope='Full supplied seven-method, R5 LOSO; pre-window S2; continuous C6/C7 H2 M5/M4 both bases, historical inputs; no additional run selection, no adoption.')
(a/'manifest.json').write_text(json.dumps(data,indent=2),encoding='utf8')
print('OK',len(keys),data['executed'])

