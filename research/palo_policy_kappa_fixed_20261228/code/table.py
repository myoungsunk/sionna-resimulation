"""One table for reading: median 1 s heading RMSE per virtual route type (mean of both error worlds) and per measured drive, kappa of the whole s record."""
import pandas as pd; from pathlib import Path
O = Path(__file__).parents[1]/'out'; A = pd.read_csv(O/'rt48.csv.gz'); R = pd.read_csv(O/'real.csv'); C = {'range only': '거리만', 'fixed': 's 모두 사용(fixed)', 'diag': '45도 방향 근처의 s 빼기(diag)', 'turn': '회전 중 s 빼기(turn)', 'both': '45도 근처에서 회전 중일 때만 빼기(both)'}
F = dict(A='직진', D='짧은 대각선 직진', S='S자 곡선', Z='지그재그', P0F='빠른 제자리 회전 1', P45F='빠른 제자리 회전 2', P0S='느린 제자리 회전 1', P45S='느린 제자리 회전 2')
a = A[A.kap == 'all'].groupby(['route', 'policy']).L.mean().unstack().loc[list(F), list(C)].rename(index=F); a.loc['48개 평균'] = a.mean(); r = R[R.kap == 'all'].pivot(index='route', columns='policy', values='L').loc[list(dict.fromkeys(R.route)), list(C)]; r.loc['8개 평균'] = r.mean()
T = pd.concat({'RT 가상 주행': a, '실측 주행(각 1회)': r}).rename(columns=C).round(2); T.index.names = ['구분', '주행']; T.to_csv(O/'table_ko.csv', encoding='utf-8-sig'); print(T.to_string())
