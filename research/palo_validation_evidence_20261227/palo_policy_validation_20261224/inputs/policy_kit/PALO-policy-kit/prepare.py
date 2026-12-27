"""Copy pinned data and filter from two existing research directories."""
from pathlib import Path
import argparse,hashlib
def verify(p,h):
    if hashlib.sha256(p.read_bytes()).hexdigest()!=h: raise ValueError(f'check version/LFS: {p}')
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('comparison',type=Path,help='awpl_dlp_vs_anchors_20261221')
    ap.add_argument('axes',type=Path,help='awpl_heading_rmse_vs_axes_20261221 (or its parent containing supplementary_inputs/B.npz)')
    args=ap.parse_args()
    root=Path(__file__).resolve().parent
    for line in (root/'INPUT_SHA256SUMS').read_text().splitlines():
        h,name=line.split()
        src=(args.axes/'supplementary_inputs/B.npz' if name.endswith('/B.npz') else args.comparison/name)
        verify(src,h)
        dst=root/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        if not dst.exists(): dst.write_bytes(src.read_bytes())
        verify(dst,h)
        print('OK',name)
if __name__=='__main__': main()
