"""Build the CANONICAL 257-bin interpolated FFD bank (CP family: RHCP, LHCP, M2
stage) that BOTH native and Sionna CP2 runners consume identically, per the
dual-engine common-input rule. Interpolation method is the SAME CubicSpline
approach already used (and verified against real production H) in
results/RT_STAGE78_CIR_NORMALIZATION_FIX_20260914/reproduce_and_fix_cir.py:
CubicSpline across the 41 raw 25MHz-spaced points, evaluated at each of the
257 production-grid frequencies.

Compact format: ONE .npz per port (not 514 JSON files -- an earlier version of
this script wrote per-frequency JSON and produced a 2.5GB bank; fixed here to a
~250MB/port binary array, generated independently on each host from its own
LOCAL copy of the M2 FFD raw files (hash-verified identical between hosts), so
no large transfer is needed -- only BANK_MANIFEST.json's bank_content_sha256 is
compared to prove both engines consumed identical antenna data.
"""
from __future__ import annotations
import json, hashlib, argparse
from pathlib import Path
import numpy as np
from scipy.interpolate import CubicSpline

PORTS = ["RHCP", "LHCP", "LP_X", "LP_Y", "LP_plus45", "LP_minus45"]  # full 6-polarization M2 set, per plan sec 7
FREQ_START, FREQ_SPACING, N_BINS = 6250400000.0, 1950000.0, 257
TARGET_FREQS = FREQ_START + FREQ_SPACING * np.arange(N_BINS)


def load_raw_ffd(path: Path):
    with path.open(encoding="utf-8") as handle:
        ta, tb, nt = map(float, handle.readline().split())
        pa, pb, np_ = map(float, handle.readline().split())
        assert handle.readline().strip() == "Frequencies 1"
        frequency = float(handle.readline().split()[-1])
        raw = np.loadtxt(handle).reshape(int(nt), int(np_), 4)
    theta_deg = np.linspace(ta, tb, int(nt))
    phi_deg = np.linspace(pa, pb, int(np_))
    keep = theta_deg >= -1e-9
    et = (raw[..., 0] + 1j * raw[..., 1])[keep]
    ep = -(raw[..., 2] + 1j * raw[..., 3])[keep]  # HFSS-to-IEEE E_phi sign convention
    theta_deg = theta_deg[keep]
    return theta_deg, phi_deg, et, ep, frequency


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ffd-root", type=Path, required=True, help="path to .../exports/M2 (per-port subfolders)")
    ap.add_argument("--out", type=Path, required=True, help="output directory for the bank")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)

    file_hashes = {}
    manifest = {"ports": PORTS, "n_freq": N_BINS, "freq_start_hz": FREQ_START, "freq_spacing_hz": FREQ_SPACING,
                "npz_sha256": {}}
    theta_deg_ref = phi_deg_ref = None
    for port in PORTS:
        files = sorted((a.ffd_root / port).glob("*MHz.ffd"), key=lambda p: int(p.stem.replace("MHz", "")))
        assert len(files) == 41, f"expected 41 files for {port}, got {len(files)}"
        grid_hz, et_stack, ep_stack = [], [], []
        theta_deg = phi_deg = None
        for f in files:
            file_hashes[f"{port}/{f.name}"] = hashlib.sha256(f.read_bytes()).hexdigest()
            td, pd, et, ep, freq = load_raw_ffd(f)
            if theta_deg is None:
                theta_deg, phi_deg = td, pd
            else:
                assert np.array_equal(theta_deg, td) and np.array_equal(phi_deg, pd)
            grid_hz.append(freq); et_stack.append(et); ep_stack.append(ep)
        if theta_deg_ref is None:
            theta_deg_ref, phi_deg_ref = theta_deg, phi_deg
        grid_hz = np.asarray(grid_hz); order = np.argsort(grid_hz)
        grid_hz, et_stack, ep_stack = grid_hz[order], np.asarray(et_stack)[order], np.asarray(ep_stack)[order]
        x = (grid_hz - 6.5e9) / 1e9
        cs_et = CubicSpline(x, et_stack, axis=0); cs_ep = CubicSpline(x, ep_stack, axis=0)
        xt = (TARGET_FREQS - 6.5e9) / 1e9
        et_interp = cs_et(xt).astype(np.complex64)   # (257, nt, np)
        ep_interp = cs_ep(xt).astype(np.complex64)
        npz_path = a.out / f"{port}_bank.npz"
        np.savez_compressed(npz_path, theta_deg=theta_deg, phi_deg=phi_deg,
                             freqs_hz=TARGET_FREQS, e_theta=et_interp, e_phi=ep_interp)
        manifest["npz_sha256"][f"{port}_bank.npz"] = hashlib.sha256(npz_path.read_bytes()).hexdigest()
        print(f"{port}: {len(files)} raw points -> {N_BINS} bins, wrote {npz_path} ({npz_path.stat().st_size/1e6:.1f} MB)")

    manifest["source_raw_file_sha256"] = file_hashes
    manifest_bytes = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    manifest["bank_content_sha256"] = hashlib.sha256(manifest_bytes).hexdigest()
    (a.out / "BANK_MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("bank_content_sha256:", manifest["bank_content_sha256"])


if __name__ == "__main__":
    main()
