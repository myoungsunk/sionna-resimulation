# Antenna figures for Paper 1 (AWPL), 2026-12-14

Raw data and script for the dual-LP antenna S-parameter figure and the 6.5 GHz radiation-pattern figure.

Regenerate:

```
python -I make_ant_figs.py raw figs
```

Needs numpy and matplotlib. The script reads `raw/ffd/*.ffd.xz` directly (no need to decompress).

## Port and polarization labels

- Chamber, antenna alone: port 1 = A = +45°, port 2 = B = −45°. Figures use these labels.
- Mounted on the robot: port 2 = +45°, port 1 = −45°. With the robot convention, port A is co-polarized with the anchor at ψ = 0.
- HFSS: `LP_p45.ffd` ↔ port A (+45°), `LP_m45.ffd` ↔ port B (−45°).

## Files

| Path | What | Used |
|---|---|---|
| `raw/s2p/LP_1.s2p` … `LP_8.s2p` | VNA 2-port S-parameters, samples #1–#8 (same antenna design), 3–11 GHz, RI format | yes; #8 drawn bold as representative |
| `raw/s2p/LP_9-1_faulty.s2p` | sample #9-1 | no, faulty sample |
| `raw/pattern/LP_*.txt` | measured patterns, columns freq, idx, θ (−90..90°, 1° step), amplitude dB, phase; 6.0–7.0 GHz, 11 points | yes, 6.5 GHz |
| `raw/ffd/LP_p45.ffd.xz`, `LP_m45.ffd.xz` | HFSS far field, θ 0..180 (181) outer × φ −180..180 (361) inner, 11 freqs, Re/Im Eθ, Eφ | yes, 6.5 GHz, Ludwig-3 co/cross |
| `figs/` | output PDFs/PNGs and `ant_fig_summary.json` | — |

### Pattern file mapping

`PORT1` = A, `PORT2` = B. `X` in a name = cross-pol. **The rotation numbers in the file names are swapped**: `LP_45_*` is rotation 315°, `LP_315_*` is rotation 45°.

| Panel | Co-pol file | Cross-pol file |
|---|---|---|
| A, rotation 45° | `LP_315_PORT1_PH=0_CO.txt` | `LP_315_PORT1_PH=90.txt` |
| A, rotation 315° | `LP_45_PORT1_PH=90_CO.txt` | `LP_45_PORT1_PH=0_X.txt` |
| B, rotation 45° | `LP_315_PORT2_PH=90_CO.txt` | `LP_315_PORT2_PH=0_X.txt` |
| B, rotation 315° | `LP_45_PORT2_PH=0_CO2.txt` | `LP_45_PORT2_PH=90_X.txt` |

Not used: `LP_45_PORT2_PH=0_X.txt` (same horn angle as the co-pol file `PH=0_CO2`; gives XPD 5.7 dB, inconsistent) and `LP_315_PORT2_PH=0_X2.txt`.

## Processing notes

- Each pattern curve is normalized to its own boresight co-pol value. Measured absolute gain is about 7.7 dB above HFSS realized gain (setup offset suspected), so absolute gain is not compared.
- HFSS cut plane per rotation: rotation 45° → φ = 135°, rotation 315° → φ = 45°. Chosen by summed co + cross RMS within |θ| ≤ 60° over the four panels (28.45 dB vs 34.51 dB for the opposite assignment). Co-pol alone barely separates the two (4.70 vs 3.87 dB); the cross-pol shape decides.
- Band shading in the S-parameter figure: 6.24–6.74 GHz.
