"""F1: Ma 의 psi+gamma 등식을 RT trace 로 확인. 독립된 스테이션 trace 가 보관돼 있지 않아 RT1 trace 중 22개 지점에 가장 가까운 중앙선 자세를 쓴다.
왼쪽: Rz(psi)Rz(gamma) 로 태그를 돌린 s. 오른쪽: 로봇을 psi+gamma 로 돌린 s. 지점마다 헤딩 12개 x 각도 13개."""
import sys; sys.dont_write_bytecode = True
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[2]/'stage2/post/scripts'), str(Path(__file__).resolve().parent)]
from rtpost import *
import f5_synth as S, common as C
def f(j):
    p, yaw = j; a = S.job((p, yaw, TAGS)); b = np.array([S.job((p, yaw+g, [0]))[0] for g in TAGS]); return np.abs(a-b).max()
if __name__ == '__main__':
    P = pd.read_csv(V.parent/'research/pol_heading_causal_20261221/P4/server_trace/DYNAMIC_8RUNS_POSES.csv'); T = V.parent/'research/pol_heading_causal_20261221/P4/server_trace/rt1/trace'; dx, dy = P.x_map_m-5.3586, P.y_map_m-.0156; J = []; W = []
    for x in C.M4.dx: i = int(np.hypot(dx-x, dy).values.argmin()); W.append((x, i, dx[i]-x, dy[i])); J += [(T/f'position_{i:05d}.npz', y) for y in np.arange(0, 360, 30)]
    with ProcessPoolExecutor(12, initializer=init, initargs=(257,)) as ex: d = np.array(list(ex.map(f, J, chunksize=4))).reshape(22, -1).max(1)
    print(pd.DataFrame(W, columns=['station_dx', 'pose', 'ddx_m', 'dy_m']).assign(max_ds=d).to_string()); print('등식 최대 s 차', d.max(), 'PASS' if d.max() <= 1e-12 else 'FAIL'); sys.exit(int(d.max() > 1e-12))
