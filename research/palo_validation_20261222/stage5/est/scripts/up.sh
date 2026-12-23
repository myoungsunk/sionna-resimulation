# 로컬 스크립트를 서버의 내 폴더로 올린다
R=$(cat ../out/server_dir.txt); scp -q -o BatchMode=yes est.py run.py "Snowball:$R/V/PALO_validation/stage5/est/scripts/"; ssh -o BatchMode=yes Snowball "sha256sum $R/V/PALO_validation/stage5/est/scripts/{est,run}.py; ls $R/V/PALO_validation/stage1/scripts $R/V/PALO_validation/stage3/cache"; sha256sum est.py run.py
