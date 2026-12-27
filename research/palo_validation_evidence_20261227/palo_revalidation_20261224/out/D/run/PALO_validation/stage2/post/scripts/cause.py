"""진단: 직접파만의 첫 샘플 s 가 직접파 모델(대역 평균)과 다른 이유. B·Zigzag 분석 자세 160개, 13각. 판정에 쓰지 않는다.
total: 대역 평균, total*f: 전파 손실 1/f 를 없앤 대역 평균, peak: 합성 진폭 최대 샘플, first: 30% 샘플. delay: 두 포트의 CIR 전력 무게중심 지연 차."""
from rtpost import *
T = REPO/'research/pol_heading_causal_20261221/P4/server_trace'; O = pd.read_csv(POST/'out/rt1/observations.csv.gz', nrows=4105); z = np.load(POST/'out/rt1/obs.npz')
k = np.flatnonzero(O.in_analysis); k = k[np.linspace(0, len(k)-1, 160).astype(int)]; init(257); f = G['banks'][0].freqs_hz; sf = lambda P: (P[..., 1]-P[..., 0])/P.sum(-1); X = {n: [] for n in ('total', 'total*f', 'peak', 'first')}; dl = []
for i in k:
    H = channel(segments(T/'rt1/trace'/O.trace_file[i], G['bins']), G['banks'], [rz(O.yaw_deg[i])@rz(g) for g in TAGS], 257)[:, 0, :, :, 0]; m = z['s_mod'][i]
    Pw = np.abs(np.fft.ifft(H*np.hanning(257)[:, None], n=1028, axis=1))**2; pk = Pw.sum(-1).argmax(1); a, b, _ = fp_obs(H); n = np.arange(1028)[None, :, None]; d = (Pw*n)[:, :300].sum(1)/Pw[:, :300].sum(1)
    for q, v in (('total', sf((abs(H)**2).mean(1))), ('total*f', sf((abs(H*f[:, None])**2).mean(1))), ('peak', sf(Pw[np.arange(13), pk])), ('first', (b-a)/(a+b))): X[q].append(v-m)
    dl.append((d[:, 1]-d[:, 0])/(1028*1.95e6)*1e9)
r = O.route.values[k]; dl = np.array(dl); R = [dict(route=n, tag_deg=t, **{'rms_'+q: np.sqrt((np.array(v)[r == n, j]**2).mean()) for q, v in X.items()}, median_abs_delay_B_minus_A_ns=np.median(abs(dl[r == n, j])), corr_first_delay=np.corrcoef(dl[r == n, j], np.array(X['first'])[r == n, j])[0, 1]) for n in ('B', 'Zigzag') for j, t in enumerate(TAGS)]
D = pd.DataFrame(R); D.to_csv(POST/'out/cause_direct.csv', index=False, float_format='%.5g'); pd.set_option('display.width', 200); print(D.round(6).to_string())
