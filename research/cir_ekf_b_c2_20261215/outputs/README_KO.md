# C2 주행, R5 정차 측정, 흡수체 비교 실험의 CIR 원본

분석에 쓴 자료를 찾으려면 `CIR_selected.zip`을 여세요. GitHub의 Sweep ZIP과 bench ZIP 3개를 원형 그대로 보관하려면 `CIR_original_zips.zip`을 받으세요. 두 패키지에 C2 주행 원본이 공통으로 들어 있어 하나만 받아도 됩니다. Windows에서는 경로가 길어질 수 있으니 드라이브 바로 아래의 짧은 폴더에 풀어 주세요.

## 01_C2

`C2/collection/capture` 아래에 `tag_raw.rfb5`와 시각 동기화 기록이 있습니다. rosbag은 `C2/collection/rosbag`에 있습니다. 저장소 설명에 따르면 `ekf_export/rf_txn_C2.csv`의 `x_m`, `y_m`은 LiDAR 추정 위치를 시각에 맞춰 보간한 값입니다. 이번에는 rosbag에서 truth를 다시 계산하거나 Table I 입력과 대조하지 않았습니다.

## 02_R5

선별본의 `R5_station_sweep/INDEX.csv`에서 각도와 시도별로 `tag_raw.rfb5` 1,054개의 경로를 찾을 수 있습니다. 재시도 전의 기록도 포함합니다. `DATA_FUSION_20261206/rf_probes_r5.csv`에는 `rx_hw`가 있습니다. 보관본의 Sweep ZIP에는 R30 주행 6회도 들어 있습니다.

## 03_bench

선별본에는 두 측정 ZIP을 그대로 넣었습니다. 템플릿용 03 absorber-25 cm는 PART2에, 비교용 02 reflection-25 cm는 PART1에 있습니다. 두 세트의 기록 거리는 1.040024 m입니다. 원본에 저장된 CIR은 각각 5,058개와 5,086개입니다.

## 파일 확인

`SOURCES.csv`에서 GitHub 커밋과 원본 해시를 확인할 수 있습니다. `CONTENTS.csv`에는 패키지 안의 데이터 파일별로 원본 경로를 적었습니다. 파일별 SHA-256은 최상위 폴더의 `SHA256SUMS.txt`에 있습니다. 각 폴더의 기존 안내문은 원래 배포 범위를 기준으로 작성했습니다. 선별본에서 생략한 파일의 설명도 남아 있습니다.

<!-- HUMANIZE-SUMMARY -->
<!--
경로 light | 장르 report | 강도 보수 | 등급 B | 자체검증 6/6 통과
A-15, A-18. 파일별 원본 경로를 어디에 적었는지 밝히고 기존 안내문의 배포 범위와 생략 파일에 관한 설명을 나눴습니다.
변경률 1.29%, 공통 게이트 통과. 복원·보류 0건. 별도 진단 및 추가 교정 없음. 잔존 S1 없음. 수치와 파일명, 경로, 기술 용어, 미검증 범위를 원문과 대조했습니다.
-->
