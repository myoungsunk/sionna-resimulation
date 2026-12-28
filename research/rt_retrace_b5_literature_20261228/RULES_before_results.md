# Rules fixed before results: RT re-tracing of stored s, and 33 against 257 frequencies (2026-12-28)
ALREADY SEEN: stored s of all drives (rt/s2), measured s, all filter results of sim_validation_20261228. NOT seen: any re-traced s, any s from 257 frequencies on a drive pose, any seed or ray-count change.
Not opened: the 192 validation routes. No CURRENT data.

## Sample
Seed 20261229 (numpy default_rng). Each of the eight drives: strata = distance |dx| < .8, .8-2, >= 2 m (dx along the corridor, zones of the station model) x four heading quadrants centred on 0, 90, 180, 270 deg. Five poses without replacement per stratum; a stratum with fewer takes all of them. Station sweep: five of the headings at each of the 22 stations. Only poses with a valid measured s. The list is written to results/sample.csv before the first trace.

## Same settings as the stored runs
sionna-rt 2.0.1, mitsuba 3.8.0, drjit 1.3.1, scene_f6, confirmed mounting, depth 3, 1e5 rays, seed 20260924, no diffraction, trace at 6.5 GHz, duplicates removed, Hann, 4x zero padding, first bin over .3 of the maximum.

## Tests
T1 REPRODUCTION, 33 frequencies: PASS if max |ds| <= 1e-3 on the sample. The same is then done for all 17,202 drive and 895 sweep poses (information, same limit).
T2 FREQUENCY, 257 (step 1.95 MHz) against 33 (step 15.6 MHz) from the SAME trace, so nothing else changes. NEGLIGIBLE if rms ds <= .020 in the whole sample AND in each distance zone, and 99 % of |ds| <= .070. (.070 = packet scatter of the measured s at rest; .020 = about a tenth of the measured drive residual.) Reported beside it: rms of measured minus RT s on the same poses, and the share of its square that ds could explain.
   Consequence for the filter: DR+range+s with RT s (world S1 x R0 of B0: white noise .070, station model and V refitted from the RT sweep with the same number of frequencies), all eight drives, same noise draws. NO CONSEQUENCE if the 8-drive mean heading changes by < .1 deg and no drive by >= .5 deg.
T3 SEED: seeds 1-5, everything else as stored. T4 RAYS: 1e4, 3e5, 1e6 at the stored seed (path cap 1e6). CONVERGED if rms ds <= .005 for every seed, and for 3e5 and 1e6. Reported apart from T2.
T5 BAND-CENTRE TRACE: the stored s of the drives trace once at 6.5 GHz; the full 257-frequency pipeline of the project (run_f6_rt.py) traces at 17 frequencies and interpolates. On the same sample: 17 traces + interpolation + 257 frequencies against one trace + 257. Same limits as T2.
If T2 is not negligible: say which part comes from paths later than the 64.1 ns window of 33 frequencies (they fold back) and which from the time grid of the bins (.486 against .499 ns), by repeating with a 16 times finer grid. Exploratory.
