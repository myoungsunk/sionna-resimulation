"""Compare the frozen LoS statistic with the proposed 3-tap statistic on identical inputs."""
from datetime import datetime, timezone
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy.fft import ifft

ROOT = Path("D:/SLAM_bot")
sys.path.insert(0, str(ROOT))
import meas_ffd_forward as frozen

OUTPUT = Path(__file__).parent
ZIP = ROOT / "deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip"
THREE_ZONE = ROOT / "deliverables/AWPL_3ZONE_GITHUB_20261210/payload"
STATIC = THREE_ZONE / "forward_replay_inputs/poses.csv"
BANKS = [ROOT / f"artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/LP_{sign}45_bank.npz"
         for sign in ("plus", "minus")]
GOV = Path("C:/Users/Myoungsun Kim/.codex/research-governance")
FREQ_REQUESTED = 6_489_600_000.0 + 1_950_000.0 * np.arange(-128, 129)
NFFT = 2048

def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()

def errs(a, b):
    delta = np.asarray(a) - np.asarray(b)
    return {"max_abs": float(np.max(np.abs(delta))), "rmse": float(np.sqrt(np.mean(delta**2))),
            "n_above_1e-4": int(np.sum(np.abs(delta) >= 1e-4))}

def q_from_power(p):
    return (p[:, 1] - p[:, 0]) / p.sum(axis=1)

def three_tap(chan, delay, freqs):
    """Frozen Hann window, compare complex linear IFFT interpolation to exact tap times."""
    times = delay[:, None] + 1e-9 * np.arange(3)[None, :]
    dt = 1.0 / (NFFT * (freqs[1] - freqs[0]))
    loc = times / dt
    i0 = np.floor(loc).astype(int)
    weight = (loc - i0)[..., None]
    weighted = chan * frozen.WINDOW[None, :, None]
    cir = ifft(weighted, n=NFFT, axis=1, workers=1) * len(freqs)
    rows = np.arange(len(chan))[:, None]
    sample = cir[rows, i0] * (1.0 - weight) + cir[rows, i0+1] * weight
    exact = len(freqs) / NFFT * np.einsum(
        "ntf,nfr->ntr", np.exp(2j * np.pi * times[..., None] * (freqs - freqs[0])),
        weighted, optimize=True)
    return q_from_power((np.abs(sample)**2).sum(axis=1)), q_from_power((np.abs(exact)**2).sum(axis=1))

def main():
    frozen._verify_file(ZIP, frozen.CORRIDOR_SHA256)
    frozen._verify_file(STATIC, frozen.FROZEN_SHA256["forward_replay_inputs/poses.csv"])
    poses = pd.read_csv(STATIC, float_precision="round_trip")
    states, q_legacy = frozen._sweep_reference(ZIP, poses)
    with ZipFile(ZIP) as archive:
        base = "02_simulation/results/"
        h = np.load(BytesIO(archive.read(base + "H_LoS.npy")), allow_pickle=False)
        f = np.load(BytesIO(archive.read(base + "frequencies_hz.npy")), allow_pickle=False)
    for path in BANKS:
        with np.load(path, allow_pickle=False) as bank:
            np.testing.assert_array_equal(bank["freqs_hz"], f)
    assert np.array_equal(f, frozen.FREQUENCIES_HZ)
    chan_archive = h[poses.pose_id.to_numpy(dtype=int), :, :, 0]
    rt_dist = np.linalg.norm(
        np.c_[states[:, :2], np.full(len(states), frozen.TAG_HEIGHT_M)] - frozen.RT_ANCHOR, axis=1)
    tau = rt_dist / frozen.C0
    q_3_grid, q_3_exact = three_tap(chan_archive, tau, f)
    forward = frozen.load_forward(ZIP, THREE_ZONE, bank257=BANKS)
    q_ffd = forward.bank.q_map(states)
    ffd_chan = np.concatenate([forward.bank._channel_tx0(states[i:i+128], frozen.RT_ANCHOR)
                               for i in range(0, len(states), 128)])
    q_ffd3_grid, q_ffd3_exact = three_tap(ffd_chan, tau, f)
    data = {
        "question_id": "F6_ANCHOR_ROT_FEASIBILITY_20261213",
        "role": "IMPLEMENTER",
        "scope": "Static archived LoS diagnostic. Reference-grid evidence only. No new RT trace or experiment verdict.",
        "started_or_recorded_utc": datetime.now(timezone.utc).isoformat(),
        "pose_count": len(states), "unique_xy_count": len(np.unique(states[:, :2], axis=0)),
        "input_sha256": {str(p): digest(p) for p in [ZIP, STATIC, *BANKS, ROOT / "meas_ffd_forward.py"]},
        "governance_sha256": {name: digest(GOV / name) for name in ["COMMON_CONTRACT.md", "ROLE_IMPLEMENTER.md"]},
        "frequency_hz": {"frozen_first": f[0], "frozen_center": f[len(f)//2], "frozen_last": f[-1],
                         "requested_first": FREQ_REQUESTED[0], "requested_center": FREQ_REQUESTED[len(f)//2],
                         "requested_last": FREQ_REQUESTED[-1], "step": f[1]-f[0],
                         "frozen_minus_requested": float(f[0]-FREQ_REQUESTED[0])},
        "detector": {
            "legacy": {"window": "np.hanning", "fft_length": frozen.FFT_LEN,
                       "selection": "30% strongest RX leading tap", "tap_count": 1, "mapping": "TX0_swapped"},
            "proposed_diagnostic": {"window": "legacy np.hanning for comparability", "fft_length": NFFT,
                                    "tap_times_ns_relative_to_los": [0, 1, 2], "mapping": "TX0_swapped",
                                    "interp": "linear on complex 2048-IFFT; exact fractional-time DFT control"},
        },
        "checks": {
            "frozen_ffd_legacy_vs_archive_legacy": errs(q_ffd, q_legacy),
            "archive_3tap_interp_vs_archive_legacy": errs(q_3_grid, q_legacy),
            "archive_3tap_exact_vs_archive_legacy": errs(q_3_exact, q_legacy),
            "ffd_3tap_interp_vs_ffd_legacy": errs(q_ffd3_grid, q_ffd),
            "ffd_3tap_exact_vs_ffd_legacy": errs(q_ffd3_exact, q_ffd),
            "ffd_3tap_exact_vs_archive_3tap_exact": errs(q_ffd3_exact, q_3_exact),
        }
    }
    (OUTPUT / "PRE_GATE_STATIC_LOS.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: data[k] for k in ("scope", "pose_count", "frequency_hz", "checks")}, indent=2))

if __name__ == "__main__":
    main()
