import sqlite3,struct,numpy as np
def _al(o,k=8): return 4+(-(o-4)%k)+(o-4)
def _str(b,o):
    n,=struct.unpack_from('<I',b,o); return b[o+4:o+4+n-1].decode(),o+4+n
def joint(b):
    o=4; sec,nsec=struct.unpack_from('<iI',b,o); o+=8; fr,o=_str(b,o)
    o=_al(o,4); n,=struct.unpack_from('<I',b,o); o+=4; names=[]
    for _ in range(n): s,o=_str(b,o); o=_al(o,4); names.append(s)
    o=_al(o,4); m,=struct.unpack_from('<I',b,o); o=_al(o+4,8); pos=struct.unpack_from(f'<{m}d',b,o); o+=8*m
    o=_al(o,4); m2,=struct.unpack_from('<I',b,o); o=_al(o+4,8); vel=struct.unpack_from(f'<{m2}d',b,o)
    return sec*10**9+nsec,names,pos,vel
def read(db,topic='/joint_states'):
    c=sqlite3.connect(f'file:{db}?mode=ro',uri=True); tid,=c.execute('select id from topics where name=?',(topic,)).fetchone()
    return [joint(bytes(d)) for ts,d in c.execute('select timestamp,data from messages where topic_id=? order by timestamp',(tid,))]
