"""Entry point for the DRSD-EKF replay and archived-input checks."""

from pathlib import Path
import sys


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'research/DRSD_EKF_20261211'))

if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] not in ('run', 'verify'):
        sys.exit('usage: drsd_ekf.py {run,verify} ...')
    action = sys.argv.pop(1)
    if action == 'run':
        from run_track_a import main
    else:
        from check_archives import main
    sys.exit(main())
