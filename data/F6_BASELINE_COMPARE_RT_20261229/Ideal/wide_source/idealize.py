from pathlib import Path
s=Path('wide_trace.py').read_text()
s=s[:s.index("rows=list(")]+"""
stations=[(ax+round((i-10)*.3,3),ay) for i in range(21)]
rows=[dict(x_m=x,y_m=y,psi_deg=q) for x,y in stations for q in range(0,360,10)]
"""+s[s.index("jobs=[('A_"):]
s=s.replace("root/'rays'","root/'wide_rays'").replace("jobs=jobs[w::n]","jobs=jobs[:21]+jobs[21:][::-1]\n    jobs=jobs[w::n]+[v for j,v in enumerate(jobs) if j%n!=w]")
s=s.replace("    t=time.time()", """    import fcntl
    lockfile=path.with_suffix('.lck').open('a')
    try: fcntl.flock(lockfile.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError: continue
    if path.exists():continue
    t=time.time()""")
Path('grid.py').write_text(s)
