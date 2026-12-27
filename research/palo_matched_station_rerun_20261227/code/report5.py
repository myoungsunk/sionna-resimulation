"""Stage 5 정리: 이전 H1, R, T 행 + 새 H2, H3 행으로 원본 analyze.py 의 표시 규칙을 다시 적용한다. 사용: report5.py 변형"""
import sys; from pathlib import Path; import os; V = Path(os.environ.get('PALO_V', '/home/user/pv/research/palo_validation_20261222')); O5 = V/'stage5/est/out'; O = Path(__file__).parents[1]/'out'
import numpy as np, pandas as pd, importlib.util
sp = importlib.util.spec_from_file_location('an5', V/'stage5/est/scripts/analyze.py'); A = importlib.util.module_from_spec(sp); sp.loader.exec_module(A)
import tempfile
def table(var):
    R = {}
    for w, ns, k in (('sweep', 3, 5), ('final', 10, 20)):
        o = pd.read_csv(O5/f'{w}_seeds.csv.gz'); 
        if var != 'old': n = pd.read_csv(O/f's5_{w}_{var}.csv.gz'); assert n.error.isna().all(); o = pd.concat([o[~o.meth.isin(['H2', 'H3'])], n], ignore_index=True)
        T = Path(tempfile.mkdtemp()); o.to_csv(T/f'{w}_seeds.csv.gz', index=False); A.O = T; R[w] = A.load(w, ns, k)[1]
    return R
def labels(R):
    L = []
    for w, m in R.items():
        for cond in ('i', 'ii'):
            for (p, h), c in zip(A.TH, A.FC): n = {x: A.minN(m, x, cond, c) for x in A.ALL}; f = lambda q: min([n[x] for x in q if n[x] is not None], default=None); L.append(dict(data=w, cond=cond, pos=p, head=h, **n, H=f(['H2', 'H3']), R=f(['R2', 'R3', 'R4']), label=A.label(f(['H2', 'H3']), f(A.ALL[3:]))))
    return pd.DataFrame(L)
if __name__ == '__main__':
    pd.set_option('display.width', 250); B = []; LL = []
    for var in ['old']+sys.argv[1:]:
        R = table(var); L = labels(R); L.insert(0, 'var', var); LL.append(L); m = R['final']; b = m[~m.oracle].sort_values(['meth', 'cond', 'N', 'f_0.3_5', 'pl']).groupby(['meth', 'cond', 'N']).head(1); b.insert(0, 'var', var); B.append(b); s = R['sweep']; s = s[s.meth.str[0] == 'H'].pivot(index='pl', columns='meth', values='f_0.3_5'); s['N'] = s.index.str.count(r'\+')+1; print('==', var); print(b[b.meth.str[0] == 'H'][['meth', 'N', 'pl', 'f_0.3_5', 'f_worst', 'outage', 'p95', 'L', 'fail_pos', 'fail_head', 'f_0.3_10', 'f_0.5_10', 'f_0.2_10']].round(3).to_string(index=False)); print('훑기 같은 배치: H2-H1, H3-H1 실패율 차 중앙값, 이긴 배치 수'); print(s.groupby('N').apply(lambda q: pd.Series(dict(n=len(q), d2=(q.H2-q.H1).median(), w2=(q.H2 < q.H1).sum(), d3=(q.H3-q.H1).median(), w3=(q.H3 < q.H1).sum()))).round(3).to_string()); print(s[s.N == 1].round(3).T.to_string()); print(L.drop(columns='var').astype(object).where(L.notna(), '-').to_string(index=False)); print(L.groupby(['data', 'cond']).label.value_counts().unstack(fill_value=0).to_string())
    pd.concat(B).to_csv(O/'s5_best.csv', index=False, float_format='%.6g'); pd.concat(LL).to_csv(O/'s5_labels.csv', index=False)
