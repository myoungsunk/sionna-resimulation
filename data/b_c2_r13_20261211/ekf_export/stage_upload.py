# 업로드용 사본 만들기(원본은 읽기만). 사용: python stage_upload.py <runs_r13> <F> <DATA_FUSION> <PAPER1.zip> <dest>
import sys, os, shutil, hashlib, re
R, F, DF, ZIP, DEST = sys.argv[1:6]
PRE = chr(92)*2 + '?' + chr(92)
LP = lambda p: p if p.startswith(PRE) else PRE + os.path.abspath(p)
IP = re.compile(rb'\b100\.\d{1,3}\.\d{1,3}\.\d{1,3}\b'); withheld = []; n = 0
def put(src, rel):
    global n
    data_head = open(LP(src), 'rb').read()
    if IP.search(data_head):                      # 사설망 주소가 든 파일은 공개 저장소에 올리지 않는다
        withheld.append((hashlib.sha256(data_head).hexdigest(), rel)); return
    dst = os.path.join(DEST, rel); os.makedirs(LP(os.path.dirname(dst)), exist_ok=True)
    with open(LP(dst), 'wb') as f: f.write(data_head)
    n += 1
def tree(src, rel, skip=()):
    for d, _, fs in os.walk(LP(src)):
        for f in fs:
            full = os.path.join(d, f); r = os.path.relpath(full, LP(src)).replace(chr(92), '/')
            if f in skip or '__pycache__' in r: continue
            put(full, rel + '/' + r)
for name, col in (('B', R+'/full/run_b_loop3/F6_execute_E1/collection'), ('C2', R+'/c2/run_c2_zigzag3/F6_execute_E1/collection')):
    for f in ('rosbag/rosbag_0.db3', 'rosbag/metadata.yaml', 'capture/rf_odom.jsonl', 'capture/lidar_estimate.jsonl', 'capture/rf_location_labels.json', 'capture/alignment_reference.npz',
              'capture/rf_stream/route_001/uwb_times.csv', 'capture/rf_stream/route_001/clock_fit.json', 'capture/rf_stream/route_001/timesync.jsonl'):
        put(col+'/'+f, name+'/collection/'+f)
    tree(col+'/capture/scans', name+'/collection/capture/scans')
    for d, _, fs in os.walk(LP(col+'/capture/rf_stream')):
        for f in fs:
            if f == 'tag_raw.rfb5':
                full = os.path.join(d, f); put(full, name+'/collection/capture/rf_stream/'+os.path.relpath(full, LP(col+'/capture/rf_stream')).replace(chr(92), '/'))
for f in ('labpc/serial_20261210T171518Z.bin', 'labpc/serial_20261210T175121Z.bin'): put(R+'/'+f, f)
put(R+'/SHA256SUMS.txt', 'labpc/SHA256SUMS.txt'); put(F+'/evidence_s2_fw/anchor.py', 'labpc/anchor.py')
tree(F+'/RECOVERY_B_R13_20261211', 'RECOVERY_B_R13_20261211'); tree(F+'/FLOOR_TILE_MAP_20261211', 'FLOOR_TILE_MAP_20261211')
tree(F+'/EKF_EXPORT_B_C2_R13_20261211', 'ekf_export', skip=('README.md', 'stage_upload.py'))
put(F+'/EKF_EXPORT_B_C2_R13_20261211/README.md', 'README.md'); put(F+'/EKF_EXPORT_B_C2_R13_20261211/stage_upload.py', 'ekf_export/stage_upload.py')
ROOT = F+'/../..'
tree(ROOT+'/REFERENCE_MAP_STATIC_20261203', 'maps/REFERENCE_MAP_STATIC_20261203')
for f in ('f6_map_gap_2d.pgm', 'f6_map_gap_2d.yaml', 'f6_map_gap_2d.pbstream', 'f6_map_gap_2d_preview.png', 'f6_map_gap_2d_measure.txt', 'f6_corridor_2d.lua', 'MAP_REPORT_KO.md', 'OUTPUT_SHA256.txt'):
    put(ROOT+'/MAP_RUN_P001_P028_20261203/map_build/'+f, 'maps/cartographer_20261203/'+f)
put(ZIP, 'station_sweep/PAPER1_AWPL_STATION_ANALYSIS_20261207.zip')
for f in ('rf_probes_r5.csv', 'rf_probes_r5_clock.csv', 'rf_txn_timing_r5.csv', 'yaw_points.csv', 'physical_stations.csv', 'attempts_r5.csv', 'README_KO.md', 'run_info.json', 'run_info_r5.json', 'run_info_r5_clock.json', 'SHA256SUMS'):
    if os.path.exists(DF+'/'+f): put(DF+'/'+f, 'station_sweep/DATA_FUSION_20261206/'+f)
open(os.path.join(DEST, 'WITHHELD.txt'), 'w', newline='\n').write('# not uploaded (contain a private network address); sha256  path\n' + ''.join('%s  %s\n' % w for w in withheld))
open(os.path.join(DEST, '.gitattributes'), 'w', newline='\n').write('*.db3 filter=lfs diff=lfs merge=lfs -text\n*.rfb5 filter=lfs diff=lfs merge=lfs -text\n*.bin filter=lfs diff=lfs merge=lfs -text\n*.zip filter=lfs diff=lfs merge=lfs -text\nstation_sweep/DATA_FUSION_20261206/*.csv filter=lfs diff=lfs merge=lfs -text\n')
print('copied', n, 'withheld', len(withheld)); [print('  withheld', w[1]) for w in withheld]
