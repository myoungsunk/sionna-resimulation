"""Per-file and per-transaction timing from R5 tag_raw.rfb5 (regex on JSON keys only; no vendor code).
usage: python3 -I parse_r5_txn_times.py <r5.zip> <out_dir>"""
import sys, re, zipfile, csv
zp, od = sys.argv[1:3]
z = zipfile.ZipFile(zp)
idx = list(csv.DictReader(z.read('R5_station_sweep/INDEX.csv').decode().splitlines()))
pat = re.compile(rb'"(event|txn|esp_us|begin_us|done_us|tx_start_us|type)":"?(\w+)')
files, txns = [], []
for r in idx:
    d = z.read(r['path'])
    cur = None; ps = None; last_esp = None; first_esp = None; pr = None
    for m in pat.finditer(d):
        k, v = m.group(1).decode(), m.group(2).decode()
        if k == 'event':
            if cur is not None: txns.append(cur); cur = None
            if v == 'RESULT': cur = dict(path=r['path'], txn=None, begin=None, end=None)
        elif k == 'tx_start_us' and ps is None: ps = int(v)
        elif k == 'tx_start_us' and pr is None: pr = int(v)
        elif cur is not None:
            if k == 'txn' and cur['txn'] is None: cur['txn'] = int(v)
            elif k == 'begin_us' and cur['begin'] is None: cur['begin'] = int(v)
            elif k == 'esp_us': cur['end'] = int(v)
        if k == 'esp_us':
            last_esp = int(v); first_esp = first_esp or int(v)
    if cur is not None: txns.append(cur)
    files.append(dict(campaign=r['campaign'], station=r['physical_station'], angle_station=r['angle_station'],
                      attempt=r['attempt_dir'], angle_deg=r['angle_deg'], status=r['rf_status_final'], path=r['path'],
                      point_start_us=ps if ps is not None else -1, point_ready_us=pr if pr is not None else -1,
                      last_esp_us=last_esp if last_esp is not None else -1))
with open(f'{od}/r5_files.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(files[0])); w.writeheader(); w.writerows(files)
with open(f'{od}/r5_txn.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['path','txn','begin','end']); w.writeheader(); w.writerows(txns)
print(len(files), len(txns))
