# 동결 입력 출처

## 공개 Office Mount 0 채널

[Office M0 RF 릴리스](https://github.com/myoungsunk/sionna-resimulation/releases/tag/office-m0-rf-20261026-complete)의 원본 세 아카이브를 사용한다.

| 입력 | SHA-256 |
|---|---|
| O01_M0.tar.gz | `77f257b7a7cc3a043f126a8c5234c6a8eb277f5497f1f6615cff09e724c0bb3f` |
| O02_M0.tar.gz | `5bcab3ee880b0027838f8b91a13cd276bbaf4fedc3ac4e4a57bea4c696a70ebf` |
| O03_M0.tar.gz | `e5ab3a768d3836a056026a6aba7463205237df17462ea58eebb886c2dd166f23` |

O03L은 O03의 99–194 s LoS 구간이다. 채널 아카이브의 사본은 이 패키지에 중복 수록하지 않았다.

## 모델과 EKF 입력

- [Track 2 소스와 결과](../../awpl_office_track2_20261210)와 [복도 3-zone 소스](../../awpl_3zone_lut5_20261210)를 사용했다.
- 이 폴더의 `office_track2_results/<scenario>/protocol_1B/`에는 사용된 피팅 CSV를 넣었다. `office_track1_results/protocol_1B/split_manifest.json`은 원본 위치 분할이다.
- [사전 검증](../results/ekf_parity.json)의 `input_sha256`은 레거시 O3 range/DR 입력, 초기 상태·공분산, H2 보정, 원본 scorer, Office pose, FFD 뱅크, Office 채널 및 Track 1·2 캐시·영수증의 파일별 해시를 기록한다. `<WORKSPACE>`와 `<M0_RELEASE>`는 원래 로컬 작업 폴더와 채널 저장 폴더를 나타낸다.
