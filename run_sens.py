"""run_sens.py - sensitivity sweeps (100 replicates each, capacities 2% and 5%)."""
import pandas as pd, sim
from run_mc import run

B = sim.BASE
FIELD_TYPES = ['p_timing', 'p_chg', 'p_dwa']          # exception mechanisms that need field evidence


def mix(k):  # k scales field-dependent mechanisms; ERP-detectable ones fixed
    P = dict(B, **{p: B[p] * k for p in FIELD_TYPES})
    P['qty_over_cap_share'] = 1.0 if k == 0 else B['qty_over_cap_share']
    return P


SWEEPS = {
    'mix': [(f'mix_x{k}', mix(k)) for k in (0, 0.25, 0.5, 1, 2, 3)],
    'xwalk': [(f'xwalk_{m}', dict(B, p_xwalk_missing=m)) for m in (0, 0.1, 0.2, 0.3, 0.5)],
    'legit': [(f'legit_x{k}', dict(B, p_stored_legit=B['p_stored_legit'] * k, p_approved_rev=B['p_approved_rev'] * k,
                                   p_doc_unlinked=B['p_doc_unlinked'] * k, p_escal_legit=B['p_escal_legit'] * k))
              for k in (0, 1, 2, 3)],
    'prev': [(f'prev_x{k}', dict(B, **{p: B[p] * k for p in ['p_dup', 'p_unsup', 'p_qty', 'p_rate', 'p_timing', 'p_chg', 'p_dwa']}))
             for k in (0.5, 1, 2)],
    'noise': [(f'noise_{s}_{o}', dict(B, meas_sd=s, p_one_to_many=o, alloc_sd=0.10)) for s, o in ((0.01, 0.05), (0.03, 0.10), (0.05, 0.20))],
    'lag': [(f'lag_{p}', dict(B, p_post_lag=p)) for p in (0, 0.1, 0.3)],
}

if __name__ == '__main__':
    import sys
    names = sys.argv[1:] or list(SWEEPS)
    for nm in names:
        out = pd.concat([run(P, tag, 100, caps=[0.02, 0.05], seed0=30000) for tag, P in SWEEPS[nm]])
        out.to_csv(f'sens_{nm}.csv', index=False); print(nm, len(out), flush=True)
