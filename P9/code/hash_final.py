"""보고서를 쓴 뒤 실행: 보고서·로그·run_info·NUMBERS_SOURCE·스크립트의 sha256을 P9/hashes_final.json에 기록."""
import hashlib, json, pathlib, datetime
O = pathlib.Path(__file__).resolve().parents[1]
fs = ['FINAL_REPORT_KO.md', 'make_p9.log', 'run_info.json', 'NUMBERS_SOURCE.csv', 'PLAN_KO.md', 'code/make_p9.py', 'code/hash_final.py']
json.dump(dict(created=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), files={f'P9/{f}': hashlib.sha256((O/f).read_bytes()).hexdigest() for f in fs}),
          open(O/'hashes_final.json', 'w', encoding='utf-8'), indent=1)
print('ok')
