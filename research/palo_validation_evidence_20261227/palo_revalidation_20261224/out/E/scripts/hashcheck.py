import hashlib, sys, zipfile, pathlib
k = pathlib.Path(sys.argv[1]); h = lambda b: hashlib.sha256(b).hexdigest(); z = zipfile.ZipFile(sys.argv[2]); raw = lf = zp = 0; bad = []
L = [l.split(None, 1) for l in (k/'SHA256SUMS.txt').read_text().splitlines() if l.strip()]
for d, f in L:
    b = (k/f).read_bytes(); raw += h(b) == d; ok = h(b.replace(b'\r\n', b'\n')) == d or h(b) == d; lf += ok; zp += h(z.read(f)) == d
    if not ok: bad.append(f)
print('listed', len(L), 'raw match', raw, 'match raw-or-LF', lf, 'zip match', zp, 'bad', bad)
