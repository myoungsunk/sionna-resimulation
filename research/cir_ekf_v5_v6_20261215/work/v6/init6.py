from common6 import *
import as_supplied as v
def git(*args):return subprocess.check_output(['git','-C',str(repo),*args],text=True).strip()
ks=read(w/'kappa30/manifest.json')
for n,h in ks['governance'].items():ck(Path.home()/'.codex/research-governance'/n,h)
assert git('rev-parse','HEAD')==ks['upstream']
ck(old/'mapping.json',lock['mapping'])
assert list(v.discover_r30_rfb5_pieces(zpath))==routes[2:]
ctx=read(v5/'manifest.json')
code=(a/'as_supplied.py').read_text(encoding='utf8')
def change(x,y):
 global code
 assert code.count(x)==1,x
 code=code.replace(x,y)
change('        out_df.to_csv(out_csv_path, index=False)','''        import csv
        assert len(use_idx)==n_joined and prim_err < 2e-6, (run_id,len(use_idx),n_joined,prim_err)
        with base_csv.open(encoding="utf-8-sig",newline="") as fr, out_csv_path.open("w",encoding="utf8",newline="") as fw:
            reader=csv.reader(fr); writer=csv.writer(fw,lineterminator="\\n")
            assert next(reader)==base_df.columns.tolist() and len(base_df.columns)==BASE_DRIVE_COLS_N
            writer.writerow(out_df.columns)
            for orig, extra in zip(reader,out_df.iloc[:,BASE_DRIVE_COLS_N:].itertuples(index=False,name=None),strict=True):
                writer.writerow(orig+["" if pd.isna(v) else v for v in extra])''')
change('    pts_df, model_df, zone_df, st_diag_df, r5_summary = fit_', '''    assert len(use_r5)==26090 and len(r5_repro)==895 and r5_prim_err<2e-6
    assert all(len(method_pose_s[m])==895 for m in METHODS)
    pts_df, model_df, zone_df, st_diag_df, r5_summary = fit_''')
change('    pts_df.to_csv(out_dir','''    assert r5_summary['eq5_source']=='upstream_archive_exact' and r5_summary['used_upstream_model']
    assert len(st_diag_df)==182 and len(zone_df)==42
    pts_df.to_csv(out_dir''')
change('    # 3. Extract R13', '''    import pickle
    with (out_dir/'frozen.pkl').open('wb') as fh:
        pickle.dump((tpl_model,selfcals,params,frozen_r5_scale),fh)
    # 3. Extract R13''')
change('    for run_id, ov_csv in (("B", args.b_base_csv), ("C2", args.c2_base_csv)):','    for run_id, ov_csv in (() if os.environ.get("CAL_ONLY") else (("B", args.b_base_csv), ("C2", args.c2_base_csv))):')
change('    old_ret = ','''    assert src_mod.count("_rrr_eval(St[:,0])")==1 and src_mod.count("if cont_r:")==2
    old_ret = ''')
change('    n_total_ok = 0','    n_total_ok = n_error = n_empty = 0')
change('                if not np.any(keep):','                if not np.any(keep):\n                    n_empty += 1')
change('            except Exception:\n                e_uncon','            except Exception:\n                n_error += 1\n                e_uncon')
change('        "n_ok": n_total_ok,','        "n_ok": n_total_ok, "fallback_exception": n_error, "fallback_empty":n_empty,')
compile(code,'cir_purification_v6.py','exec')
(a/'cir_purification_v6.py').write_bytes(code.encode())
m={k:ks[k] for k in ['repo','branch','upstream','governance','role','r30_raw_commit','cir_commit']}
m.update(run=sys.argv[1],thread=os.environ['CODEX_THREAD_ID'],question='CIR-v6-JOINTMP-R5-R13-R30',time=stamp(),dirty=git('status','--porcelain','--untracked-files=no'),attachment_sha256=sha(Path(sys.argv[2])),prior_lock=sha(old/'lock.json'),prior_stage=sha(v5/'manifest.json'),versions=[sys.version,np.__version__,pd.__version__,scipy.__version__],code={p:sha(a/p) for p in ['as_supplied.py','init6.py','cir_purification_v6.py','common6.py','extract6.py']},contract='Run supplied v6 formulas unchanged including blending in dBm, station and LOSO fits on R5 only. Use published R13 R2/box, prior R30 R2/P01 starts and references, 20 paired initializations, H2 A ZUPT 22-station continuous variance at current state after range, gate 10.83, k_r=6.98. C6 matched vs C7 fixed vs C6 ratio. Compare R2 M5 by drive. Same records as v5. No new holdout or adoption. Preserve counts; verify sensors, PRIMARY and historical comparisons before inference.',adaptations=['preserve first 34 columns verbatim; snapshot bench and R5; count exceptions; isolate jobs, reuse existing maps.'],routes=routes)
save(a/'manifest.json',m)
print(m['run'],m['dirty'],m['question'])
