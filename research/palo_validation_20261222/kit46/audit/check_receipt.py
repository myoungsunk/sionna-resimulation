"""Usage python check_receipt.py A after F0 replay."""
import sys,json,csv
from pathlib import Path
rows=list(csv.DictReader(open('f0_replay.csv')))
assert len(rows)==9
receipt=json.loads((Path(sys.argv[1])/'results'/'receipt.json').read_text())['runs']
out=[]
for row in rows:
    key=row['route']+'_'+row['arm']
    r=receipt[key]
    out.append((key,abs(float(row['median_L'])-r['median_heading_rmse_deg']),int(row['n'])==r['epochs'],row['gate']==r['gates_sha256']))
print(out)
assert all(d<1e-7 and n and g for _,d,n,g in out)
with open('receipt_check.csv','w',newline='') as f:
    w=csv.writer(f);w.writerow(['key','abs_delta_L','epochs_equal','gates_equal']);w.writerows(out)
