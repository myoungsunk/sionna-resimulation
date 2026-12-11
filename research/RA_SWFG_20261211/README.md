# Track B v3 Joint-Residual Bounded RA-SWFG

The seed-0 campaign uses the 96 paired conditions and three score windows (30, 40 and 140 s). The [campaign configuration](track_b.yaml) pins the Track A certificate, Track B v2 delivery and input manifest. The runner checks the old traces against the packet IDs and timestamps and recomputes B1_v2 score parity within 1e-12. It inherits the development-route LORO fits from the checksum-verified v2 fold receipts.

The frontend evaluates range and polarization at the same DR prediction with the v2 physical guards. The range factor uses raw slant range plus the frozen timing offset, a 0.10 m sigma floor and Huber loss. The source provides gyro angle increments in radians, with bias in radians per second.

B1_v3 solves the joint Cauchy objective at nominal polarization variance. The other candidates run Cauchy Pass 1 at the previous window's effective variance and estimate the new variance from exact Pass 1 residuals. The MAD scale uses the median absolute residual. The correlation estimate uses adjacent admitted frame IDs, with at least 10 pairs. Pass 2 uses the estimated variance with a sigma cap of 0.20 or 0.15. B3_v3 uses the GNC-GM schedule in Pass 2. The position-profiled Range+DR Hessian is formed at the Pass 1 joint solution to detect degeneracy. Its separate Schur boundary excludes polarization factors.

LM limits each proposed increment to 3° in heading and 0.02°/s in shared bias and scores backtracking with exact predictions. SourceFFD Jacobians can be reused within 2.5 mm and 0.0625° while the tap and dominant antenna port are unchanged. Both passes start with exact linearizations. The latest covariance uses an exact undamped final Hessian. The Schur prior absorbs only factors incident to the outgoing pose, using first-estimate Jacobians and final robust weights. The CSV keeps the historical prior-residual lag statistic and adds a separate posterior-residual lag statistic.

## Running the checks and campaign

```powershell
python -B -m unittest discover -s research/RA_SWFG_20261211 -p 'test_*.py'
python -B -m research.RA_SWFG_20261211.preflight --inputs PAIRED_INPUTS_JSON --reflect REFLECT_ROOT --out PREFLIGHT_DIR
python -B -m research.RA_SWFG_20261211.run --inputs PAIRED_INPUTS_JSON --reflect REFLECT_ROOT --track-a TRACK_A_OUT --preflight PREFLIGHT_JSON --track-b-v2 V2_OUT --b0-certificate B0_OUT --physical-variances TRACKA_LORO_JSON --out deliverables_track_b_v3 --workers 4
```

Set BLAS to one thread per condition worker. For a staged execution, pass the same committed source lock to preflight and the runner. Preflight checks both mounts and the RF/DR/GT inputs. The delivery records numerical audit status, paired results, performance gates and checksums. A seed-0 pass authorizes expansion and still requires a separate five-seed assessment.
