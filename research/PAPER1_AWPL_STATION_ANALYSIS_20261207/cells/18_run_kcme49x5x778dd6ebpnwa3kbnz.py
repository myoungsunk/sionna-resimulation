# cell 18 | run run_kcme49x5x778dd6ebpnwa3kbnz | status succeeded | admitted 2026-12-07T09:32:17.003Z
# FAFB12R5 zip에서 rf_transport.py 위치와 frame 포맷 확인
# group: CIR 디코딩과 두 포트 CIR overlay (nadir)
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import zipfile, re
zp = "/mnt/user-data/uploads/run3_fafb_20261128/F6_Left_Sweep_Shadow_Pi_Source_FAFB12R5_20261204.zip"
z = zipfile.ZipFile(zp)
names = [n for n in z.namelist() if n.endswith("rf_transport.py")]
print(names)
src = z.read(names[0]).decode("utf-8", "replace")
print(len(src))
print(src[:6000])

