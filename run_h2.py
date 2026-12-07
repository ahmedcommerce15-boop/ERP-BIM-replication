"""run_h2.py - H2 test: decomposition of the thread's dollar gain over ERP by exception type.
Unconstrained capacity (isolates rule reach), same seeds as Table 9 (40000+i), 100 replicates."""
import pandas as pd, numpy as np, sim
from run_mc import run
T = sim.TYPES; PHYS = ['E03', 'E05', 'E06', 'E07']
if __name__ == '__main__':
    df = run(sim.BASE, 'reach', 100, caps=[1.0], seed0=40000)
    df.to_csv('outputs/reach.csv', index=False)
    th = df[df.arch == 'ERP-BIM digital thread'].set_index('seed'); er = df[df.arch == 'ERP three-way match'].set_index('seed')
    gain = pd.DataFrame({t: (th['dr_' + t].fillna(0) - er['dr_' + t].fillna(0)) * th['gx_' + t] for t in T})
    share = gain.div(gain.sum(axis=1), axis=0)
    share['physical_financial'] = share[PHYS].sum(axis=1)
    out = pd.DataFrame({'mean': share.mean(), 'hw': 1.96 * share.std(ddof=1) / np.sqrt(len(share))})
    out.to_csv('outputs/h2_gain_share.csv'); print(out.round(3))
