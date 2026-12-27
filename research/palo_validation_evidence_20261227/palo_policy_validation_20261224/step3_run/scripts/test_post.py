"""RT 없는 연결 시험: 두 경로를 이미 추적된 Loop 위치로 옮겨 post.py 전체를 돌린다. 정책 성능은 보지 않고 개수와 형식만 검사한다. 출력은 임시 폴더."""
import tempfile
from post import *
if __name__ == '__main__':
    L = pd.read_csv(V/'stage2/loop_rt/trace/LOOP_POSES.csv', float_precision='round_trip').iloc[2400]; R = ['dev00_P0F', 'dev00_P45F']
    before = {p: p.stat().st_mtime_ns for p in (V/'stage4').rglob('*') if p.is_file()}
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); (d/'plans').mkdir(); A = pd.read_csv(B/'server/ALL_POSES.csv', float_precision='round_trip'); A = A[A.run.isin(R)].assign(x_map_m=L.x_map_m, y_map_m=L.y_map_m, trace_file=L.trace_file); A.to_csv(d/'p.csv', index=False, float_format='%.17g')
        for r in R:
            with np.load(B/f'plans/{r}_inputs.npz') as f: z = {k: f[k].copy() for k in f.files}
            z['Tr'][:, 1], z['Tr'][:, 2] = L.x_drive_m, L.y_drive_m; np.savez(d/f'plans/{r}_inputs.npz', **z)
        D = main(R, V/'stage2/loop_rt/trace', d/'p.csv', d/'plans', ('Loop', 'B'), 4, 2, d/'work', d/'out'); qa = json.loads((d/'out/qa.json').read_text(encoding='utf-8'))
        # 정답 대조: 같은 위치·헤딩의 저장된 stage2 전력과 새 경로 전력이 이어지는가 (헤딩은 보간)
        o = np.load(V/'stage2/post/out/loop/obs.npz'); k = list(o['trace_file']).index(L.trace_file); pw = pd.read_csv(d/'out/dev00_P0F_port_power.csv')
        one = pd.DataFrame([L.to_dict()]); import rtpost; e = rtpost.synth(V/'stage2/loop_rt/trace', one, tags=[0], workers=1); assert np.allclose([e['PA'][0, 0, gen.FP], e['PB'][0, 0, gen.FP]], [o['PA'][k, 0, gen.FP], o['PB'][k, 0, gen.FP]], rtol=1e-12)
        assert np.isfinite(pw[['rt_pA_db', 'rt_pB_db']]).all().all() and len(pw) == 361
        assert len(D) == 2*2*20*5*20 and (D.scored == 108).all() and D.groupby(['route', 'condition', 'set']).n_range.nunique().max() == 1 and (D[D.policy == 'fixed'].policy_excluded == 0).all()
        assert np.isfinite(D[['head_rmse', 'pos_p95', 'fail_pct', 'longest_s']]).all().all(); print('행', len(D), '| R1 누락 코드 종류', sorted({c for v in qa['routes'].values() for m in v['missing'].values() for c in m}))
    assert before == {p: p.stat().st_mtime_ns for p in (V/'stage4').rglob('*') if p.is_file()}; print('PALO_validation/stage4 변경 없음. PASS')
