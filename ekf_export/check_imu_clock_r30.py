# R30 런 6개용(R13 check_imu_clock.py에서 런 목록만 바꿈). 1) /imu z 각속도 단위·부호·간격  2) 시계 관계. 읽기 전용. 사용: python check_imu_clock.py <R30 폴더>
import sys, json, csv, math, glob, os, numpy as np
from bagread import read, imu, odom, LP
R = sys.argv[1]
yaw = lambda q: math.atan2(2*(q[3]*q[2]+q[0]*q[1]), 1-2*(q[1]*q[1]+q[2]*q[2]))
for name, col in [(os.path.basename(d), d+'/collection') for d in sorted(glob.glob(R+'/*_rf'))]:
    print('=====', name)
    I = read(col+'/rosbag/rosbag_0.db3', '/imu', imu); O = read(col+'/rosbag/rosbag_0.db3', '/odom', odom)
    ti = np.array([m['stamp_ns'] for _, m in I])/1e9; wz = np.array([m['w'][2] for _, m in I]); bi = np.array([t for t, _ in I])/1e9
    to = np.array([m['stamp_ns'] for _, m in O])/1e9; yo = np.unwrap([yaw(m['q']) for _, m in O]); wo = np.array([m['w'][2] for _, m in O])
    yi = np.unwrap([yaw(m['q']) for _, m in I])
    d = np.diff(ti)
    print('[imu] n %d, frame %s, 간격 ms 중앙 %.2f p01 %.2f p99 %.2f 최대 %.2f → %.2f Hz' % (len(I), I[0][1]['frame'], 1e3*np.median(d), 1e3*np.percentile(d, 1), 1e3*np.percentile(d, 99), 1e3*d.max(), 1/np.median(d)))
    print('[imu] bag 수신시각 - header.stamp ms: 중앙 %.1f p99 %.1f' % (1e3*np.median(bi-ti), 1e3*np.percentile(bi-ti, 99)))
    print('[imu] /imu와 /odom header.stamp 동일 여부: %s (차이 최대 %.3f ms)' % (np.array_equal(ti, to), 1e3*np.abs(ti[:len(to)]-to[:len(ti)]).max()))
    gi = np.cumsum(np.r_[0, (wz[1:]+wz[:-1])/2*d])          # 자이로 z 적분(rad 가정)
    print('[imu] wz 범위 %.4f ~ %.4f, 정지(처음 5초) 평균 %.5f 표준편차 %.5f' % (wz.min(), wz.max(), wz[ti < ti[0]+5].mean(), wz[ti < ti[0]+5].std()))
    print('[imu] 전체: 자이로 적분 %.2f deg, odom yaw 변화 %.2f deg, imu orientation yaw 변화 %.2f deg' % (math.degrees(gi[-1]), math.degrees(yo[-1]-yo[0]), math.degrees(yi[-1]-yi[0])))
    A = np.c_[gi, np.ones_like(gi)]; k, _ = np.linalg.lstsq(A, np.interp(ti, to, yo), rcond=None)[0]
    print('[imu] odom yaw = k*자이로적분 + c 의 k = %.4f (1이면 rad/s·같은 부호), 잔차 표준편차 %.3f deg' % (k, math.degrees((np.interp(ti, to, yo)-A@np.array([k, _])).std())))
    k2 = np.polyfit(wz, np.interp(ti, to, wo), 1)[0]; print('[imu] odom twist.angular.z = %.4f * imu wz (회귀 기울기)' % k2)
    # 라이다 yaw와 부호 비교: 첫 회전 창
    est = [r for r in map(json.loads, open(LP(col+'/capture/lidar_estimate.jsonl'))) if r.get('kind') == 'scan' and r.get('fit') and not r.get('error')]
    off = np.array([r['stamp_ns']/1e9 - r['scan_t'] for r in est])
    T = [r for r in est if r['window'].startswith('T')]; w0 = T[0]['window']; T = [r for r in T if r['window'] == w0]
    s0, s1 = T[0]['stamp_ns']/1e9, T[-1]['stamp_ns']/1e9; m = (ti >= s0) & (ti <= s1)
    dl = math.degrees((T[-1]['fit'][2]-T[0]['fit'][2]+math.pi) % (2*math.pi)-math.pi)
    print('[imu] 첫 회전창 %s: 라이다 yaw 변화 %+.1f deg, 자이로 적분 %+.1f deg, odom yaw %+.1f deg (계획: +왼쪽)' % (w0, dl, math.degrees(gi[m][-1]-gi[m][0]), math.degrees(np.interp(s1, to, yo)-np.interp(s0, to, yo))))
    print('[clock] lidar_estimate: stamp_ns/1e9 - scan_t = %.6f s (범위 %.3f ms, n %d)' % (np.median(off), 1e3*(off.max()-off.min()), len(off)))
    U = list(csv.DictReader(open(LP(col+'/capture/rf_stream/route_001/uwb_times.csv'))))
    uo = np.array([int(r['t_begin_wall_ns'])-int(r['t_begin_mono_ns']) for r in U])
    print('[clock] uwb_times: t_begin_wall_ns - t_begin_mono_ns = %d ns (범위 %d ns, n %d)' % (np.median(uo), uo.max()-uo.min(), len(uo)))
    cf = json.load(open(LP(col+'/capture/rf_stream/route_001/clock_fit.json')))
    print('[clock] clock_fit wall_minus_mono_ns = %d ; lidar와 차이 %.3f ms ; uwb_times와 차이 %d ns' % (cf['wall_minus_mono_ns'], 1e3*(np.median(off)-cf['wall_minus_mono_ns']/1e9), np.median(uo)-cf['wall_minus_mono_ns']))
    e = np.array([int(r['begin_us']) for r in U]); mn = np.array([int(r['t_begin_mono_ns']) for r in U]); pred = cf['slope_ns_per_us']*e+cf['intercept_mono_ns']
    print('[clock] uwb_times t_begin_mono_ns - (slope*begin_us+intercept): 최대 |%.1f| ns  → Tag esp_us→mono는 clock_fit 식 그대로. drift %.2f ppm, 판정 잔차 최대 %.2f ms' % (np.abs(mn-pred).max(), cf['drift_ppm'], cf['residual_abs_max_ns']/1e6))
    ro = [json.loads(l) for l in open(LP(col+'/capture/rf_odom.jsonl'))]; rm = np.array([r['source_mono'] for r in ro]); rp = np.array([r['raw_odom'] for r in ro])
    wall = rm + cf['wall_minus_mono_ns']/1e9; j = np.searchsorted(to, wall); j = np.clip(j, 1, len(to)-1); near = np.minimum(np.abs(wall-to[j-1]), np.abs(wall-to[j]))
    print('[clock] rf_odom.source_mono + wall_minus_mono → 가장 가까운 /odom header.stamp 까지: 중앙 %.3f ms, p99 %.3f ms (0이면 source_mono = header.stamp를 mono로 옮긴 값)' % (1e3*np.median(near), 1e3*np.percentile(near, 99)))
    jj = np.argmin(np.abs(to[:, None]-wall[None, ::500]), axis=0); px = np.array([O[q][1]['p'][0] for q in jj])
    print('[clock] rf_odom.raw_odom x - /odom pose x (같은 시각): 최대 |%.4f| m (원점 이동 여부)' % np.abs(rp[::500, 0]-px).max(), ' 예:', rp[::500, :2][3].round(4), np.array(O[jj[3]][1]['p'][:2]).round(4))
    print('[clock] bag 구간 wall %.3f ~ %.3f ; uwb wall %.3f ~ %.3f' % (bi[0], bi[-1], int(U[0]['t_begin_wall_ns'])/1e9, int(U[-1]['t_begin_wall_ns'])/1e9))
