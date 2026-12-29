from pathlib import Path
s=Path("grid.py").read_text()
s=s.replace('for i,r in enumerate(rows):','for i,r in enumerate(rows):\n    if i%36>=18:continue')
s=s.replace("if sys.argv[1]=='pilot':jobs=[jobs[i] for i in [0,184,1,220,4,9,22]]","if sys.argv[1]=='pilot':raise ValueError('Use worker count and rank for ideal-only RT')")
s=s.replace("jobs=jobs[w::n]+[v for j,v in enumerate(jobs) if j%n!=w]","jobs=jobs[w::n]+[v for j,v in enumerate(jobs) if j%n!=w]")
s=s.replace('    if path.exists():continue\n    import fcntl',"""    import fcntl
    if tag.startswith('el_'):
        i=int(tag[3:])
        mate=i+36+(1-2*(i%2))
        matefile=path.with_name('el_%04d.npz'%mate)
        if matefile.exists() and not path.exists():
            try:os.link(matefile,path)
            except FileExistsError:pass
    if path.exists():continue""")
Path('grid_pair.py').write_text(s)
