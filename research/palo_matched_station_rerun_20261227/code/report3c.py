"""N1 잡음 10벌에서 두 모델(Ma, Mb)이 함께 '유지 권고' 인 벌의 수. 원본 summary_nseed.csv 를 다시 셈."""
from kern import *; import analyze as A
X = pd.read_csv(OUT/'summary_nseed.csv'); v = X.groupby(['tag', 'nseed', 'model']).verdict.agg(A.overall).unstack('model'); r = pd.DataFrame(dict(both=(v == '유지 권고').all(axis=1), **{m: v[m] == '유지 권고' for m in v})).groupby('tag').agg(['sum', 'size']); r.columns = ['_'.join(c) for c in r]; r = r[[c for c in r if c.endswith('sum')]+['both_size']]; r.to_csv(OUTD/'s3_n1_noise_sets.csv'); print(r.to_string())
