"""새 경로·저장되지 않은 각도 입력 점검: Zigzag 를 새 이름과 자세 표, trace, 입력 npz 로 넣고 2.5도에서 g7rt 의 독립 계산과 비교."""
from g7rt import *
if __name__ == '__main__':
    T, d = table('Zigzag'); f = G/'cache/new_poses.csv'; d.to_csv(f, index=False); a, b, tap, fill = power('NEWZ', 2.5, str(f), str(T), str(INPUT['Zigzag'])); z = np.load(G/'cache/g7_Zigzag_0.npz'); q = slots('NEWZ', str(INPUT['Zigzag'])); j = np.abs(z['t'][None]-q.t.values[:, None]).argmin(1); m = GA.index(2.5)
    v = max(np.abs(a-db(z['A'][j, m])).max(), np.abs(b-db(z['B'][j, m])).max()); print('최대차 dB', v); assert v < 1e-9; o = generate('NEWZ', 2.5, 0, fit(('Loop', 'B'), 4, 2), BASE, (str(f), str(T), str(INPUT['Zigzag']))); print(len(o), o.s.notna().sum(), 'PASS')
