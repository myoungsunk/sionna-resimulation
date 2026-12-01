# FG-V1 검증 패키지 (2026-12-01)

| 파일 | 내용 |
|---|---|
| `REPORT_VERIFICATION_20261201.md` | 2026-11-28 ~ 12-01 검증 정리 보고서: 단계별 결과, 회의 결정, 정정 이력, 미해결 사항, 실측 검증 요구사항, 다음 단계 |
| `REPRO.md` | 단계별 재현 명령 |
| `MANIFEST.json` | 코드·워크플로·계획서·결과 파일 전체의 sha256, 결과 폴더별 해시, 기준 commit |
| `DATA_INPUTS.md` | 커밋하지 않은 외부 입력(FFD bank, packets_n 등)의 경로·크기·sha256과 재생성 방법 |

코드는 `../code/`, 결과는 `../results/`에 그대로 있다(복사하지 않음). 이 색인은 `python3 code/build_package.py`로 다시 만든다.
`packets_n/`, `native/`, `sur/`, `traces/`는 폴더의 `.gitignore`에 따라 커밋하지 않으며 `DATA_INPUTS.md`의 sha256으로 동일성을 확인한다.
