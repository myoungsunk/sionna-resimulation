RT 시뮬레이션이 실측 주행을 대신할 수 있는지 본 검증이다. 기준을 통과하지 못했다(평균 heading 오차 합성 4.22°, 실측 2.90°, 8개 주행 중 2개만 허용 범위). RT 각도를 실측 성능으로 인용하지 말 것.

재실행에 필요한 입력과 의존 코드는 rerun_inputs에 있다. rerun_inputs/w와 rt_intermediate의 내용은 /home/user/w에, code의 내용은 /home/user/w/job에, results의 파일은 /home/user/w/res에, rerun_inputs/project_files의 내용은 /mnt/project-files에 둔다. 안테나 bank 2개(LP_plus45_bank.npz, LP_minus45_bank.npz)와 rfb5 원본은 크기 때문에 넣지 않았다.
