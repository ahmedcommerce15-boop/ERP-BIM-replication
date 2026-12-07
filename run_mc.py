"""run_mc.py - Monte Carlo over seeds; each replicate is one synthetic ledger evaluated by all architectures."""
import sys, json, numpy as np, pandas as pd, sim
from multiprocessing import Pool

CAPS = [0.01, 0.02, 0.05, 0.10]


def one(args):
    seed, P, caps, tag = args
    d = sim.generate(seed, P)
    rows = []
    for c in caps:
        for a in sim.ARCH:
            r = sim.evaluate(d, a, P, capacity=c); r.update(seed=seed, capacity=c, scenario=tag); rows.append(r)
    return rows


def run(P, tag, reps, caps=CAPS, seed0=20261121):
    with Pool() as pool:
        out = pool.map(one, [(seed0 + i, P, caps, tag) for i in range(reps)])
    return pd.DataFrame([r for rr in out for r in rr])


if __name__ == '__main__':
    reps = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    df = run(sim.BASE, 'base', reps)
    df.to_csv('mc_base.csv', index=False)
    print('rows', len(df))
