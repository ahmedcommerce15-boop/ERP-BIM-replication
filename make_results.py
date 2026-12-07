"""make_results.py - every number cited in the manuscript -> outputs/results.json and outputs/*.csv."""
import json, os, numpy as np, pandas as pd, sim, coverage as CV
from run_mc import run

A = sim.ARCH; T = sim.TYPES


def ci(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    return dict(mean=float(x.mean()), hw=float(1.96 * x.std(ddof=1) / np.sqrt(len(x))), sd=float(x.std(ddof=1)), n=int(len(x)))


def main():
    os.makedirs('outputs', exist_ok=True)
    R = {'params': sim.BASE, 'fields': sim.FIELDS}
    # 1. coverage
    cv = CV.analyse()
    R['coverage'] = {a: dict(fields=v['fields'], n=v['n'], rules=v['rules'], graded=v['graded'], to_full=v['to_full'],
                             missing=v['missing'], marginal=v['marginal']) for a, v in cv['arch'].items()}
    R['unions'] = cv['unions']; R['held_by_no_legacy'] = cv['held_by_no_legacy']
    R['rules'] = {k: dict(name=v[0], fields=v[1]) for k, v in CV.RULES.items()}

    # 2. base Monte Carlo (200 replicates x 4 capacities)
    mc = pd.read_csv('mc_base.csv')
    mets = ['dollar_recall', 'recall', 'precision', 'false_pos_reviews', 'flag_reviews', 'flags', 'prepay_share',
            'mean_latency', 'p90_latency', 'residual', 'detected', 'gross_exposure'] + ['dr_' + t for t in T]
    R['base'] = {str(c): {a: {m: ci(g[g.arch == a][m]) for m in mets} for a in A} for c, g in mc.groupby('capacity')}
    R['gross_exposure'] = ci(mc.groupby('seed').gross_exposure.first())
    R['lines'] = None
    fals = {}
    for c, g in mc.groupby('capacity'):
        p = g.pivot(index='seed', columns='arch', values='dollar_recall')
        best = p[A[:3]].mean().idxmax(); d = p[A[3]] - p[best]
        e = dict(best_legacy=best, **ci(d), seeds_thread_behind=int((d < 0).sum()))
        e['ratio'] = e['mean'] / e['hw']
        for k in ['precision', 'mean_latency', 'false_pos_reviews']:
            q = g.pivot(index='seed', columns='arch', values=k); e['thread_minus_erp_' + k] = ci(q[A[3]] - q[A[1]])
        fals[str(c)] = e
    R['falsification'] = fals

    # 3. unconstrained reach (capacity = 100%): what each rule set can reach when review is not binding
    reach = run(sim.BASE, 'reach', 100, caps=[1.0], seed0=40000)
    reach.to_csv('outputs/reach.csv', index=False)
    R['reach'] = {a: {m: ci(reach[reach.arch == a][m]) for m in ['dollar_recall', 'precision', 'false_pos_reviews', 'flags'] + ['dr_' + t for t in T]} for a in A}

    # 4. sensitivity sweeps
    R['sens'] = {}
    for f in ['mix', 'xwalk', 'legit', 'prev', 'noise', 'lag', 'negctrl']:
        df = pd.read_csv(f'sens_{f}.csv')
        R['sens'][f] = {}
        for (tag, c), g in df.groupby(['scenario', 'capacity'], sort=False):
            p = g.pivot(index='seed', columns='arch', values='dollar_recall')
            R['sens'][f][f'{tag}|{c}'] = dict(
                **{a: {m: float(g[g.arch == a][m].mean()) for m in ['dollar_recall', 'precision', 'false_pos_reviews', 'mean_latency']} for a in A},
                diff_thread_erp=ci(p[A[3]] - p[A[1]]))

    # 5. a single replicate's line count and type composition, for the data description
    d = sim.generate(20261121)
    R['example'] = dict(lines=int(len(d)), exceptions=int(d.true_exc.sum()), invoiced=float(d.invoice_amount.sum()),
                        exposure=float(d.exposure.sum()),
                        by_type={t: dict(lines=int((d['x_' + t] > 0).sum()), dollars=float(d['x_' + t].sum())) for t in T},
                        legit=dict(stored=int((d.stored_qty > 0).sum() - (d.x_E07 > 0).sum()), lines=int(d.legit.sum()),
                                   doc_unlinked=int((~d.doc_linked & d.supporting_document).sum())),
                        item_mix=d.item_type.value_counts().to_dict())
    L = pd.read_csv('base_lines.csv').lines
    R['lines_base'] = dict(mean=float(L.mean()), min=int(L.min()), max=int(L.max()))
    h = pd.read_csv('outputs/h2_gain_share.csv', index_col=0)
    R['h2_gain_share'] = {k: dict(mean=float(v['mean']), hw=float(v['hw'])) for k, v in h.iterrows()}
    json.dump(R, open('outputs/results.json', 'w'), indent=1, default=float)
    print('wrote outputs/results.json')


if __name__ == '__main__':
    main()
