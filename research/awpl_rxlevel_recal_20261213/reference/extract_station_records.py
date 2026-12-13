import json, os, sys, re, time, pickle, numpy as np, base64, gzip, io
camp, st, BUD = sys.argv[1], sys.argv[2], float(sys.argv[3]); t0 = time.time()
root = os.path.expanduser("~/mnt/pi_rf_retrieval_P001_P024_20261206")
key = camp.replace("/", "_") + "_" + st; pk = key + ".pkl"
done = pickle.load(open(pk, "rb")) if os.path.exists(pk) else {}
fl = [l.split()[1:] for l in open("idx.txt") if l.split()[0] == camp + "/" + st]
fl = [(rf, rt) for rf, rt, pt, at in fl if "_R2" not in rf]
dec = json.JSONDecoder(); pat = re.compile(r'\{"event":"RESULT"')
for rf, rt in fl:
    if rf in done: continue
    if time.time() - t0 > BUD: break
    p = f"{root}/data/{camp}/{st}/F6_execute_E1/collection/capture/mode6_rf/{rf}/capture/{rt}/point_0001/attempt_01/tag_raw.rfb5"
    t = open(p, "rb").read().decode("latin-1"); rows = []
    for m in pat.finditer(t):
        try: d, _ = dec.raw_decode(t, m.start())
        except Exception: continue
        for r in d.get("rx", []):
            if r.get("type") == "POLL" or not r.get("received", True) or r.get("fp_dbm_uncorrected") is None or r.get("rx_dbm_uncorrected") is None: continue
            rows.append((d["txn"], 1 if d.get("ok") else 0, 1 if r.get("ctrl") == 1 else 0, round(r["fp_dbm_uncorrected"] * 100), round(r["rx_dbm_uncorrected"] * 100)))
    done[rf] = rows; pickle.dump(done, open(pk + ".tmp", "wb")); os.replace(pk + ".tmp", pk)
print(key, len(done), "of", len(fl), round(time.time() - t0))
if len(done) == len(fl):
    arr = np.array([(int(rf[1:4]),) + r for rf in sorted(done) for r in done[rf]], dtype=np.int16)
    b = io.BytesIO(); np.save(b, arr); open(key + ".b64", "w").write(base64.b64encode(gzip.compress(b.getvalue(), 9)).decode()); print("rows", len(arr), "b64 bytes", os.path.getsize(key + ".b64"))
