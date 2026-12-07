"""run_negctrl.py - negative control B at scale: only ERP-detectable exceptions, 100 replicates."""
import pandas as pd, numpy as np, sim
from run_mc import run
from multiprocessing import Pool
B = sim.BASE
none = dict(B, **{k: 0 for k in ['p_dup', 'p_unsup', 'p_qty', 'p_rate', 'p_timing', 'p_chg', 'p_dwa']})
erp_only = dict(none, p_rate=0.01, p_dup=0.01, dup_exact_share=1.0, p_qty=0.01, qty_over_cap_share=1.0)
def nlines(s): return len(sim.generate(s))
if __name__ == '__main__':
    df = run(erp_only, 'erp_only', 100, caps=[0.02, 0.05, 1.0], seed0=50000)
    df.to_csv('sens_negctrl.csv', index=False)
    with Pool() as p: L = p.map(nlines, range(20261121, 20261121 + 200))
    pd.Series(L, name='lines').to_csv('base_lines.csv', index=False)
    for c, g in df.groupby('capacity'):
        p_ = g.pivot(index='seed', columns='arch', values='dollar_recall'); d = p_['ERP-BIM digital thread'] - p_['ERP three-way match']
        q = g.pivot(index='seed', columns='arch', values='precision')
        print(c, 'ERP', round(p_['ERP three-way match'].mean(), 3), 'thread', round(p_['ERP-BIM digital thread'].mean(), 3),
              'diff', round(d.mean(), 4), '+/-', round(1.96 * d.std() / np.sqrt(len(d)), 4), 'prec ERP/thread', round(q['ERP three-way match'].mean(), 3), round(q['ERP-BIM digital thread'].mean(), 3))
    print('lines', np.mean(L), min(L), max(L))
