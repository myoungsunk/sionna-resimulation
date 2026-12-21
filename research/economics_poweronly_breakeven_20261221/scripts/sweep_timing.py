"""Per-pose RF capture time and pose-to-pose cycle time of the R5 station sweep.
Reads only JSON keys (boot, tx_start_us, esp_us) by regex from each tag_raw.rfb5 inside the zip; no vendor code."""
import csv, re, sys, zipfile
zp, index_csv, out_csv = sys.argv[1:4]
z = zipfile.ZipFile(zp)
rows = list(csv.DictReader(open(index_csv)))
out = []
for r in rows:
    d = z.read(r['path'])
    boot = re.search(rb'"boot":(\d+)', d)
    us = [int(x) for x in re.findall(rb'"(?:tx_start_us|esp_us)":(\d+)', d)]
    ntx = len(re.findall(rb'"event":"RESULT"', d))
    out.append(dict(campaign=r['campaign'], station=r['physical_station'], angle_station=r['angle_station'],
                    attempt=r['attempt_dir'], angle_deg=r['angle_deg'], status=r['rf_status_final'],
                    boot=int(boot.group(1)) if boot else -1,
                    t0_us=min(us) if us else -1, t1_us=max(us) if us else -1, n_result=ntx, bytes=len(d)))
w = csv.DictWriter(open(out_csv, 'w', newline=''), fieldnames=list(out[0]))
w.writeheader(); w.writerows(out)
print(len(out))
