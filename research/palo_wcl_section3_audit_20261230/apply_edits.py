import sys, io
d='/mnt/user-data/outputs/wcl_edit/'
def rep(f, pairs):
    t=io.open(d+f,encoding='utf-8',newline='').read()
    for old,new,n in pairs:
        assert t.count(old)==n,(f,old[:40],t.count(old))
        t=t.replace(old,new)
    io.open(d+f,'w',encoding='utf-8',newline='').write(t)
en1="also remain unchanged [1]. We call (1) a common rotation"
en1n="also remain unchanged, so the two trajectories are indistinguishable from ranges and relative motion [1]. We call (1) a common rotation"
ko1="헤딩 증분도 보존된다 [1]. 식 (1)을 공통 회전이라 부르고"
ko1n="헤딩 증분도 보존되므로, 거리와 상대운동만으로는 두 궤적을 구별할 수 없다 [1]. 식 (1)을 공통 회전이라 부르고"
rep('II-Common-Rotation-EN.md',[(en1,en1n,1),(ko1,ko1n,1),('revision: r3','revision: r4',1)])
rep('II-Common-Rotation-KO.md',[(ko1,ko1n,1)])
en2="The off-center set comprised 24 A1 and 11 A2 stops, including 11 lateral pairs [Fig. 2(a)]."
en2n="The off-center set comprised 24 A1 and 11 A2 stops. Every A2 stop was paired with the A1 stop at the same corridor position (within 4.1 cm), giving 11 lateral pairs [Fig. 2(a)]."
ko2="중심선 밖의 A1 24곳과 A2 11곳 중 22곳이 좌우 대응 정차점 11쌍을 이룬다[그림 2(a)]."
ko2n="중심선 밖 정차점은 A1 24곳과 A2 11곳이다. A2의 11곳 모두를 복도 방향 위치가 같은(차이 4.1 cm 이내) A1 정차점과 짝지어 좌우 대응 11쌍을 구성했다[그림 2(a)]."
en3="Axis calibration improved 24 of 35 stops. The reduction was larger for $u<0$ (0.333 to 0.257) than for $u\\geq0$ (0.319 to 0.313). The smaller gain is consistent with the smaller axis deviations in (5), although only A1 covered $u\\geq0$."
en3n="Axis calibration improved 12 of the 13 stops whose predicted axis offset $|\\bar\\chi-\\chi_{\\rm R5}(u_i)|$ exceeded $10^\\circ$, about twice the residual shift error in Section III-C, and 12 of the other 22. For $u<0$, the RMSE fell from 0.333 to 0.257 and the rms shift error from $13.51^\\circ$ to $4.31^\\circ$. For $u\\geq0$, where only A1 was measured, the centerline axis did not predict the off-center shift (rms error $6.74^\\circ$ against $7.61^\\circ$ for zero shift), and the calibration gave no gain there (0.319 to 0.313)."
ko3="축 보정으로 35곳 중 24곳에서 오차가 줄었다. $u<0$에서의 감소 폭(0.333에서 0.257)이 $u\\geq0$에서의 감소 폭(0.319에서 0.313)보다 컸다. 후자의 작은 개선은 공통축과의 차이가 작을 때 식 (5)에서 예상하는 경향과 일치한다. 다만 $u\\geq0$은 A1 한 차선에서만 측정했다."
ko3n="예측한 축 차이 $|\\bar\\chi-\\chi_{\\rm R5}(u_i)|$가 III-C의 남은 이동각 오차의 약 두 배인 $10^\\circ$를 넘는 13곳 중 12곳에서, 나머지 22곳 중 12곳에서 축 보정으로 오차가 줄었다. $u<0$에서는 RMSE가 0.333에서 0.257로, 이동각 오차 RMS가 $13.51^\\circ$에서 $4.31^\\circ$로 줄었다. A1 한 차선만 측정한 $u\\geq0$에서는 중심선 축이 중심선 밖의 이동각을 예측하지 못했고(이동각을 0으로 둔 오차 RMS $7.61^\\circ$에 대해 $6.74^\\circ$), 보정의 효과도 없었다(0.319에서 0.313)."
rep('III-Stationary-Measurements-EN.md',[(en2,en2n,1),(ko2,ko2n,1),(en3,en3n,1),(ko3,ko3n,1),('revision: r1','revision: r2',1)])
rep('III-Stationary-Measurements-KO.md',[(ko2,ko2n,1),(ko3,ko3n,1),('revision: r1','revision: r2',1)])
print('ok')
