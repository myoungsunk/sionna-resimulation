"""Build the P3 condition list; plane positions are solved from the requested excess delay."""
from pathlib import Path
import numpy as np
import pandas as pd

P3 = Path(__file__).resolve().parents[1]
C0, AX, H, TAG_Z = 299792458.0, 5.3564, 1.568, 0.232
F_MID = 6250.4e6 + 128 * 1.95e6
R, PHI = (0.3, 1.0, 2.0, 3.0), (-45.0, 0.0, 45.0, 90.0)
TAUS = np.r_[0.2, 0.4, 0.6, 0.8, np.arange(10, 25) / 10, 2.7, 3.0, 4.0, 6.0, 8.0]


def plane(geom, x, y, tau_ns):
    """World coordinate of the plane (z for floor, y for wall) giving the excess delay."""
    length = np.sqrt(x * x + y * y + H * H) + C0 * tau_ns * 1e-9
    if geom == "floor":
        return TAG_Z - (np.sqrt(length**2 - x * x - y * y) - H) / 2
    return (y + np.sqrt(length**2 - x * x - H * H)) / 2


def excess_ns(geom, x, y, pos):
    d = np.sqrt(x * x + y * y + H * H)
    image = np.hypot(np.hypot(x, y), H + 2 * (TAG_Z - pos)) if geom == "floor" else np.sqrt(x * x + (2 * pos - y)**2 + H * H)
    return (image - d) / C0 * 1e9


rows = []
def add(group, geom, mat, r, phi, x, y, tau, pos):
    rows.append(dict(cond=len(rows), group=group, geom=geom, material=mat, r=r, phi=phi, x=AX + x, y=y, tau_ns=tau, plane=pos))

def offset(r, phi):
    return r * np.cos(np.deg2rad(phi)), r * np.sin(np.deg2rad(phi))

poses = pd.read_csv(P3.parent / "P0/runs/pose_levels/pose_levels_899.csv")
for x, y in poses[["x_m", "y_m"]].drop_duplicates().to_numpy():
    add("none", "none", "none", np.nan, np.nan, x - AX, y, np.nan, np.nan)
for geom in ("floor", "wall"):
    for r in R:
        for phi in PHI:
            x, y = offset(r, phi)
            for tau in TAUS:
                for mat in ("metal", "concrete", "plasterboard"):
                    add("main", geom, mat, r, phi, x, y, tau, plane(geom, x, y, tau))
        for tau0 in (0.6, 1.2, 1.8):
            for k in range(16):
                tau = tau0 + k / 16 / F_MID * 1e9
                add("fine", geom, "metal", r, 0.0, r, 0.0, tau, plane(geom, r, 0.0, tau))
        pos, mat = (0.0, "concrete") if geom == "floor" else (0.99, "plasterboard")
        add("f6dim", geom, mat, r, 0.0, r, 0.0, excess_ns(geom, r, 0.0, pos), pos)
df = pd.DataFrame(rows)
b = df[df.geom != "none"]
back = np.array([excess_ns(g, x - AX, y, p) for g, x, y, p in b[["geom", "x", "y", "plane"]].itertuples(index=False)])
assert np.allclose(back, b.tau_ns, atol=1e-9)
assert (b[b.geom == "wall"].plane > b[b.geom == "wall"].y.clip(lower=0)).all() and (b[b.geom == "floor"].plane < TAG_Z).all()
df.to_csv(P3 / "runs/conditions.csv", index=False, float_format="%.12g", lineterminator="\n")
print(df.groupby(["group", "geom", "material"]).size(), len(df))
