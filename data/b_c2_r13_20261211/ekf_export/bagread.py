# rosbag2 sqlite3(.db3)에서 /imu, /odom을 ROS 없이 읽는다(CDR 직접 해석). 읽기 전용.
import sqlite3, struct, os
LP = lambda p: chr(92)*2 + '?' + chr(92) + os.path.abspath(p)
def _hdr(b):
    o = 4; sec, nsec, n = struct.unpack_from('<iII', b, o); o += 12 + n
    return sec*10**9 + nsec, b[16:16+n-1].decode(), o
def _al(o, k=8): return 4 + (-(o-4) % k) + (o-4)          # 정렬은 캡슐 머리 4바이트 뒤부터
def imu(b):
    t, f, o = _hdr(b); o = _al(o)
    v = struct.unpack_from('<37d', b, o)                   # q4 cov9 w3 cov9 a3 cov9
    return dict(stamp_ns=t, frame=f, q=v[0:4], w=v[13:16], a=v[25:28])
def odom(b):
    t, f, o = _hdr(b); o = _al(o, 4); n, = struct.unpack_from('<I', b, o); child = b[o+4:o+4+n-1].decode(); o = _al(o+4+n)
    v = struct.unpack_from('<7d', b, o); tw = struct.unpack_from('<6d', b, o+(7+36)*8)
    return dict(stamp_ns=t, frame=f, child=child, p=v[0:3], q=v[3:7], v=tw[0:3], w=tw[3:6])
def read(db, topic, fn):
    c = sqlite3.connect('file:///' + os.path.abspath(db).replace(chr(92), '/') + '?mode=ro', uri=True)
    tid, = c.execute('select id from topics where name=?', (topic,)).fetchone()
    return [(ts, fn(bytes(d))) for ts, d in c.execute('select timestamp,data from messages where topic_id=? order by timestamp', (tid,))]
