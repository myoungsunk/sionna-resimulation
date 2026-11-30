"""Observation-model swap: keep the native FFD range channel, replace the polarization channel by a block s_fn.
s_fn(states, case) -> (s (n,), J (n,3) = [ds/dx, ds/dy, ds/dpsi]).  H[:,1,3] (gyro bias) = 0.
(Reconstructed for this session; validated by reproducing the stored SWB-RAW per-seed results.)"""
import numpy as np


class _Swapped:
    def __init__(self, base, s_fn):
        self.base, self.s_fn = base, s_fn

    def batch(self, states, spec, **kw):
        out = self.base.batch(states, spec, **kw)
        h, H = out[0].copy(), out[1].copy()
        s, J = self.s_fn(np.asarray(states, float), None)
        h[:, 1] = s; H[:, 1, :3] = J; H[:, 1, 3] = 0.
        return (h, H) + tuple(out[2:])

    def __getattr__(self, k):
        return getattr(self.base, k)


def swap_env(env, s_fn):
    e = dict(env); e["model"] = _Swapped(env["model"], s_fn); return e
