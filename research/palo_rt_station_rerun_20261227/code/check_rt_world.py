"""스테이션 스윕 RT 와 주행 RT 가 같은 세계인지: 주행 자세 중 중앙선에 가깝고(|dy|<0.05 m) 스테이션 x 에 가까운(<0.12 m) 자세의 RT s 를, 그 스윕의 원자료 s 를 yaw 로 보간한 값(모델 적합 없음)과 견준다. 정지 자세의 패킷 산포도 실측과 견준다."""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); from station import *
s = ratio(A0, B0_); M = calibrate(*synth(None, 'raw'), ks=KS6)[0]; yaw = PO.psi_deg.values; sx = SW.dx.values; L = []
for r in ('Loop', 'B', 'Zigzag'):
    q = gen.slots(r); a, b, *_ = gen.power(r, 0); sr = ratio(a, b); dx = (q.x-AX).values; dy = (q.y-gen.ekf.AYd).values; j = abs(dx[:, None]-sx[None]).argmin(1); k = (abs(dy) < .05) & (abs(dx-sx[j]) < .12); psi = np.rad2deg(q.yaw.values) % 360
    v = np.array([np.interp(psi[i], yaw[m := (PO.station == SW.station[j[i]]).values][np.argsort(yaw[m])], s[m][np.argsort(yaw[m])], period=360) for i in np.flatnonzero(k)]); L.append((r, k.sum(), np.sqrt(np.mean((sr[k]-v)**2)), np.sqrt(np.mean((sr[k]-M.hs(q.x.values, q.yaw.values)[k])**2))))
print(pd.DataFrame(L, columns=['주행', '자세 수', 'RMS 대 스윕 원자료', 'RMS 대 2psi 모델']).round(3).to_string(index=False))
c = gen.fit(('Loop', 'B'), 4, 2); print('정지 자세 패킷 s 표준편차 중앙값: 실측', round(calibrate(PO.s_PRIMARY.values, PK.pose_row.values, PK.s.values)[3]['sigma'], 3), '4A 합성', round(np.median([calibrate(*synth(c, 'gen', i))[3]['sigma'] for i in range(20)]), 3))
