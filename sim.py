"""sim.py - rule-execution experiment for the ERP-BIM revision.

Detection is NOT assumed. Each architecture is a function that receives only the
columns it holds (FIELDS[arch]); it executes deterministic rules on those columns;
flags compete for a review capacity that is identical across architectures; a
review confirms a flag iff the line carries ground-truth exposure.
"""
import numpy as np, pandas as pd

BASE = dict(
    n_contracts=60, periods=24, lines_per_cp=7,          # ~10,080 lines per replicate
    p_dup=0.010, p_unsup=0.006, p_qty=0.015, p_rate=0.008, p_timing=0.015,
    p_chg=0.008, p_dwa=0.005, p_qty_rate_overlap=0.15,
    dup_exact_share=0.35, qty_over_cap_share=0.25, chg_pending_share=0.50,
    p_stored_legit=0.08, p_escal_legit=0.05, p_approved_rev=0.04, p_doc_unlinked=0.02,
    p_equal_install=0.30, p_post_lag=0.10, meas_sd=0.01,
    p_xwalk_missing=0.10, p_one_to_many=0.05, alloc_sd=0.10, p_stale_model=0.03,
    capacity=0.10, qty_tol=0.03, rate_tol=0.005, prog_tol=0.10,
)

TYPES = ['E01', 'E02', 'E03', 'E04', 'E05', 'E06', 'E07']

INV = ['line_id', 'contract', 'period', 'vendor_id', 'invoice_id', 'invoice_amount', 'pay_item', 'item_type']
FIELDS = {
    'Document review': INV + ['supporting_document'],
    'ERP three-way match': INV + ['invoice_quantity', 'invoice_rate', 'authorized_contract_rate',
                                  'authorized_quantity', 'cum_invoiced_qty', 'co_ref', 'change_order_status',
                                  'receipt_quantity'],
    'BIM-enabled quantity control': ['line_id', 'contract', 'period', 'invoice_amount', 'pay_item', 'item_type',
                                     'invoice_quantity', 'authorized_quantity', 'xwalk_ok', 'field_qty',
                                     'field_posted', 'eticket_qty', 'inspection_accepted', 'billed_pct',
                                     'progress_pct', 'model_revised'],
}
FIELDS['ERP-BIM digital thread'] = sorted((set().union(*FIELDS.values()) - {'supporting_document'}) |
                                          {'doc_linked', 'payment_rule', 'stored_allowed', 'eticket_ref', 'sov_equal'})
ARCH = list(FIELDS)


def generate(seed, P=BASE):
    rng = np.random.default_rng(seed)
    C, T, L = P['n_contracts'], P['periods'], P['lines_per_cp']
    n = C * T * L
    d = pd.DataFrame({'contract': np.repeat(np.arange(C), T * L),
                      'period': np.tile(np.repeat(np.arange(T), L), C)})
    d['vendor_id'] = d.contract * 10 + rng.integers(0, 4, n)
    d['pay_item'] = d.contract * 100 + rng.integers(0, 40, n)
    u = rng.random(n)
    d['item_type'] = np.select([u < .70, u < .85, u < .95], ['unit', 'milestone', 'lump'], 'mob')
    d.loc[(d.item_type == 'mob') & (d.period > 2), 'item_type'] = 'unit'
    d['payment_rule'] = d.item_type
    d['stored_allowed'] = rng.random(C)[d.contract] < 0.85
    # unit-price economics
    q = rng.lognormal(4.0, 1.0, n); r = rng.lognormal(5.5, 0.9, n)
    d['authorized_contract_rate'] = r
    d['q_acc'] = q                                                    # true accepted installed qty
    d['cum_prior_qty'] = q * rng.uniform(0.0, 0.5, n)
    d['authorized_quantity'] = d.cum_prior_qty + q * rng.uniform(2.5, 4.0, n)   # headroom > any injected extra
    d['invoice_quantity'] = q.copy(); d['invoice_rate'] = r.copy()
    # LS / milestone / mobilization economics (value, % billed vs % progress)
    v = rng.lognormal(10.8, 1.0, n)
    prog = rng.uniform(0.05, 0.6, n)
    d['progress_pct'] = prog; d['billed_pct'] = prog
    d['sov_equal'] = (d.item_type == 'lump') & (rng.random(n) < P['p_equal_install'])
    d.loc[d.item_type == 'milestone', ['progress_pct', 'billed_pct']] = 1.0
    d.loc[d.item_type == 'mob', 'billed_pct'] = 1.0                   # legit front-loaded
    d.loc[d.item_type == 'mob', 'progress_pct'] = rng.uniform(0.02, 0.2, (d.item_type == 'mob').sum())
    d['ls_value'] = v
    d['entitled'] = np.where(d.item_type == 'unit', q * r,
                     np.where(d.item_type == 'lump', v * prog, v * np.where(d.item_type == 'mob', 1.0, 1.0)))
    # equal-installment lump sums: identical amounts every period for the same pay item
    eq = d.sov_equal.values
    d.loc[eq, 'entitled'] = d.loc[eq].groupby('pay_item').ls_value.transform('first') * 0.08
    d.loc[eq, 'billed_pct'] = d.loc[eq, 'progress_pct']
    d['stored_qty'] = 0.0; d['eticket_qty'] = q.copy(); d['inspection_accepted'] = True
    d['co_ref'] = False; d['change_order_status'] = 'none'; d['model_revised'] = False
    d['supporting_document'] = True; d['doc_linked'] = True
    for t in TYPES: d['x_' + t] = 0.0
    unit = (d.item_type == 'unit').values
    nonq = d.item_type.isin(['lump', 'milestone']).values

    d['legit'] = False

    def pick(mask, p):
        return (mask & (rng.random(n) < p) & ~d[['x_' + t for t in TYPES]].gt(0).any(axis=1).values
                & ~d.legit.values)

    # ---- legitimate differences (must NOT be exposure) ----
    sl = unit & (rng.random(n) < P['p_stored_legit']) & d.stored_allowed.values
    s = d.loc[sl, 'q_acc'] * rng.uniform(0.1, 0.5, sl.sum())
    d.loc[sl, 'stored_qty'] = s; d.loc[sl, 'invoice_quantity'] += s; d.loc[sl, 'eticket_qty'] += s
    d.loc[sl, 'entitled'] += s * d.loc[sl, 'authorized_contract_rate']
    el = unit & ~sl & (rng.random(n) < P['p_escal_legit'])
    f = rng.uniform(1.02, 1.08, el.sum())
    d.loc[el, 'invoice_rate'] *= f; d.loc[el, 'entitled'] *= f
    d.loc[el, ['co_ref']] = True; d.loc[el, 'change_order_status'] = 'approved'
    ar = unit & ~sl & ~el & (rng.random(n) < P['p_approved_rev'])
    d.loc[ar, 'model_revised'] = True; d.loc[ar, 'co_ref'] = True; d.loc[ar, 'change_order_status'] = 'approved'
    d.loc[rng.random(n) < P['p_doc_unlinked'], 'doc_linked'] = False   # doc exists, link missing
    d['legit'] = sl | el | ar
    d['invoice_amount'] = np.where(unit, d.invoice_quantity * d.invoice_rate, d.ls_value * d.billed_pct)
    d.loc[eq, 'invoice_amount'] = d.loc[eq, 'entitled']
    d.loc[~unit, 'entitled'] = np.where(d.loc[~unit, 'sov_equal'], d.loc[~unit, 'entitled'],
                                        d.loc[~unit, 'invoice_amount'])

    # ---- injected exceptions (ground truth exposure attributed by component) ----
    m = pick(unit, P['p_qty']); k = m.sum()
    extra = d.loc[m, 'q_acc'] * rng.uniform(0.05, 0.6, k)
    over_cap = rng.random(k) < P['qty_over_cap_share']
    d.loc[m, 'invoice_quantity'] += extra.values
    capq = d.loc[m, 'cum_prior_qty'] + d.loc[m, 'q_acc']
    d.loc[m, 'authorized_quantity'] = np.where(over_cap, capq + 0.5 * extra.values, d.loc[m, 'authorized_quantity'])
    d.loc[m, 'x_E03'] = extra.values * d.loc[m, 'authorized_contract_rate']
    both = m.copy(); both[m] = rng.random(k) < P['p_qty_rate_overlap']
    m2 = pick(unit, P['p_rate']) | both
    d.loc[m2, 'invoice_rate'] = d.loc[m2, 'authorized_contract_rate'] * rng.uniform(1.03, 1.25, m2.sum())
    d.loc[m2, 'x_E04'] = d.loc[m2, 'invoice_quantity'] * (d.loc[m2, 'invoice_rate'] - d.loc[m2, 'authorized_contract_rate'])
    m = pick(nonq & ~d.sov_equal.values, P['p_timing'])
    gap = rng.uniform(0.15, 0.5, m.sum())
    d.loc[m & (d.item_type == 'milestone').values, 'progress_pct'] = rng.uniform(0.4, 0.85, (m & (d.item_type == 'milestone').values).sum())
    d.loc[m & (d.item_type == 'lump').values, 'billed_pct'] = np.minimum(1, d.loc[m & (d.item_type == 'lump').values, 'progress_pct'] + gap[(d.loc[m, 'item_type'] == 'lump').values])
    mm = m & (d.item_type == 'milestone').values
    d.loc[m, 'x_E05'] = d.loc[m, 'ls_value'] * (d.loc[m, 'billed_pct'] - d.loc[m, 'progress_pct'])
    d.loc[mm, 'x_E05'] = d.loc[mm, 'ls_value']        # milestone billed before acceptance: full value unearned
    m = pick(unit, P['p_chg']); k = m.sum()
    ex = d.loc[m, 'q_acc'] * rng.uniform(0.1, 0.4, k)
    pend = rng.random(k) < P['chg_pending_share']
    d.loc[m, 'invoice_quantity'] += ex.values; d.loc[m, 'eticket_qty'] += ex.values
    idx = d.index[m]
    d.loc[idx[pend], 'co_ref'] = True; d.loc[idx[pend], 'change_order_status'] = 'pending'
    d.loc[idx[~pend], 'model_revised'] = True                     # field-directed, no CO at all
    d.loc[m, 'q_acc'] += ex.values                               # work IS installed, not authorized
    d.loc[m, 'x_E06'] = ex.values * d.loc[m, 'authorized_contract_rate']
    m = pick(unit & d.stored_allowed.values, P['p_dwa'])
    s = d.loc[m, 'q_acc'] * rng.uniform(0.2, 0.6, m.sum())
    d.loc[m, 'stored_qty'] = s; d.loc[m, 'invoice_quantity'] += s; d.loc[m, 'eticket_qty'] += s
    d.loc[m, 'inspection_accepted'] = False
    d.loc[m, 'x_E07'] = s * d.loc[m, 'authorized_contract_rate']
    m = pick(nonq & ~d.sov_equal.values, P['p_unsup'] * 2.5)   # misc charge without backup (non-quantity items)
    d.loc[m, 'supporting_document'] = False; d.loc[m, 'doc_linked'] = False
    d.loc[m, 'x_E02'] = d.loc[m, 'invoice_amount']
    d['invoice_amount'] = np.where(unit, d.invoice_quantity * d.invoice_rate, d.invoice_amount)
    d.loc[nonq, 'invoice_amount'] = np.where(d.loc[nonq, 'sov_equal'], d.loc[nonq, 'invoice_amount'],
                                             d.loc[nonq, 'ls_value'] * d.loc[nonq, 'billed_pct'])
    d.loc[d.x_E05 > 0, 'entitled'] = d.loc[d.x_E05 > 0, 'invoice_amount'] - d.loc[d.x_E05 > 0, 'x_E05']
    d.loc[d.x_E02 > 0, 'entitled'] = 0.0
    d['cum_invoiced_qty'] = d.cum_prior_qty + d.invoice_quantity
    d['receipt_quantity'] = d.invoice_quantity                  # goods receipt keyed from invoice (no information)
    d['eticket_ref'] = np.where(unit, np.arange(n), -1)
    d['invoice_id'] = np.arange(n).astype(str)
    d['line_id'] = np.arange(n)

    # ---- duplicates appended as new lines ----
    src = d[(d.period < T - 3) & (rng.random(n) < P['p_dup'])].copy()
    src = src[(src[['x_' + t for t in TYPES]].sum(axis=1) == 0)]
    exact = rng.random(len(src)) < P['dup_exact_share']
    src['period'] = src.period + rng.integers(1, 4, len(src))
    src['invoice_id'] = np.where(exact, src.invoice_id, src.invoice_id + '-R')
    rnd = (rng.random(len(src)) < 0.2) & ~exact
    src.loc[rnd, 'invoice_amount'] = (src.loc[rnd, 'invoice_amount'] * 1.004).round(-1)
    for t in TYPES: src['x_' + t] = 0.0
    src['x_E01'] = src.invoice_amount; src['entitled'] = 0.0
    src['line_id'] = np.arange(n, n + len(src))
    d = pd.concat([d, src], ignore_index=True)

    # ---- field evidence with real-world imperfections ----
    N = len(d)
    d['field_qty'] = d.q_acc * (1 + rng.normal(0, P['meas_sd'], N))
    d['field_posted'] = rng.random(N) >= P['p_post_lag']
    d['xwalk_ok'] = rng.random(N) >= P['p_xwalk_missing']
    otm = rng.random(N) < P['p_one_to_many']
    d.loc[otm, 'field_qty'] *= (1 + rng.normal(0, P['alloc_sd'], otm.sum()))
    stale = rng.random(N) < P['p_stale_model']
    d.loc[stale, 'model_revised'] = False
    d['exposure'] = d[['x_' + t for t in TYPES]].sum(axis=1)
    d['true_exc'] = d.exposure > 1e-6
    return d


# ---------------- rules: each function sees ONLY its architecture's columns ----------------
def _dup_exact(v):
    return v.duplicated(['vendor_id', 'invoice_id'], keep='first')


def _dup_fuzzy(v):
    key = v[['vendor_id', 'pay_item']].astype(str).agg('|'.join, axis=1) + '|' + (v.invoice_amount / 100).round().astype(str)
    return key.duplicated(keep='first')


def _z(v): return pd.Series(0.0, v.index)


def rules_doc(v, P):        # applied only to the manually sampled lines (see evaluate)
    h = {t: _z(v) for t in TYPES}
    h['E02'][~v.supporting_document] = v.invoice_amount
    h['E01'][_dup_exact(v)] = v.invoice_amount
    return h


def rules_erp(v, P):
    h = {t: _z(v) for t in TYPES}; u = v.item_type == 'unit'
    dx = _dup_exact(v); h['E01'][dx] = v.invoice_amount
    fz = _dup_fuzzy(v) & ~dx; h['E01'][fz] = v.invoice_amount
    r = u & (v.invoice_rate > v.authorized_contract_rate * (1 + P['rate_tol'])) & ~(v.change_order_status == 'approved')
    h['E04'][r] = (v.invoice_quantity * (v.invoice_rate - v.authorized_contract_rate))[r]
    c = u & (v.cum_invoiced_qty > v.authorized_quantity)
    h['E03'][c] = ((v.cum_invoiced_qty - v.authorized_quantity) * v.authorized_contract_rate)[c]
    p = v.change_order_status == 'pending'; h['E06'][p] = v.invoice_amount[p] * 0.3
    return h


def rules_bim(v, P):
    h = {t: _z(v) for t in TYPES}; ok = v.xwalk_ok; u = v.item_type == 'unit'
    q = ok & u & (v.invoice_quantity > v.field_qty * (1 + P['qty_tol']))
    h['E03'][q] = ((v.invoice_quantity - v.field_qty) * v.invoice_amount / v.invoice_quantity)[q]
    t = ok & ~u & (v.billed_pct > v.progress_pct + P['prog_tol'])
    h['E05'][t] = ((v.billed_pct - v.progress_pct) * v.invoice_amount / v.billed_pct.clip(lower=1e-9))[t]
    w = ok & u & (v.eticket_qty > v.field_qty * (1 + P['qty_tol'])) & ~v.inspection_accepted
    h['E07'][w] = ((v.eticket_qty - v.field_qty) * v.invoice_amount / v.invoice_quantity)[w]
    mr = ok & u & v.model_revised; h['E06'][mr] = v.invoice_amount[mr] * 0.2
    return h


def rules_thread(v, P):
    h = {t: _z(v) for t in TYPES}; ok = v.xwalk_ok; u = v.item_type == 'unit'
    dx = _dup_exact(v)
    tk = v[u & (v.eticket_ref >= 0)].duplicated(['eticket_ref'], keep='first').reindex(v.index, fill_value=False)
    fz = _dup_fuzzy(v) & ~u & ~v.sov_equal
    d1 = dx | tk | fz; h['E01'][d1] = v.invoice_amount
    h['E02'][~v.doc_linked] = v.invoice_amount
    r = u & (v.invoice_rate > v.authorized_contract_rate * (1 + P['rate_tol'])) & ~(v.change_order_status == 'approved')
    h['E04'][r] = (v.invoice_quantity * (v.invoice_rate - v.authorized_contract_rate))[r]
    c = u & (v.cum_invoiced_qty > v.authorized_quantity)
    h['E03'][c] = ((v.cum_invoiced_qty - v.authorized_quantity) * v.authorized_contract_rate)[c]
    # entitlement under the payment rule: approved stored material = delivered & accepted & allowed
    stored_ok = v.stored_allowed & v.inspection_accepted
    allowed_q = v.field_qty + np.where(stored_ok, (v.eticket_qty - v.field_qty).clip(lower=0), 0)
    q = ok & u & (v.invoice_quantity > allowed_q * (1 + P['qty_tol']))
    h['E03'][q] = np.maximum(h['E03'][q], ((v.invoice_quantity - allowed_q) * v.authorized_contract_rate)[q])
    w = ok & u & (v.eticket_qty > v.field_qty * (1 + P['qty_tol'])) & ~v.inspection_accepted
    h['E07'][w] = ((v.eticket_qty - v.field_qty) * v.authorized_contract_rate)[w]
    t = ok & v.payment_rule.isin(['lump', 'milestone']) & ~v.sov_equal & (v.billed_pct > v.progress_pct + P['prog_tol'])
    h['E05'][t] = ((v.billed_pct - v.progress_pct) * v.invoice_amount / v.billed_pct.clip(lower=1e-9))[t]
    p = v.change_order_status == 'pending'; h['E06'][p] = v.invoice_amount[p] * 0.3
    mr = ok & u & v.model_revised & ~(v.change_order_status == 'approved')
    h['E06'][mr] = np.maximum(h['E06'][mr], (v.invoice_amount * 0.2)[mr])
    return h


RULES = {'ERP three-way match': rules_erp, 'BIM-enabled quantity control': rules_bim,
         'ERP-BIM digital thread': rules_thread}


def evaluate(d, arch, P=BASE, capacity=None, return_lines=False):
    cap = P['capacity'] if capacity is None else capacity
    v = d[FIELDS[arch]].sort_values(['period', 'line_id'])   # information set enforced structurally
    T = int(d.period.max()) + 1
    K = max(1, int(np.ceil(cap * len(d) / T)))   # identical reviews per period for every architecture
    reviewed_at = pd.Series(-1, d.index)
    fn = rules_doc if arch == 'Document review' else RULES[arch]
    hits = {t: x.reindex(d.index) for t, x in fn(v, P).items()}
    score = pd.concat(hits, axis=1).max(axis=1)
    if arch == 'Document review':
        for t in range(T):                       # reviewers read the K largest invoices of the period
            reviewed_at[d[d.period == t].invoice_amount.nlargest(K).index] = t
        flagged = (score > 0) & (reviewed_at >= 0)
    else:
        flagged = score > 0
        # field evidence not yet posted: the line re-enters the queue when posting arrives (next period)
        lag = ((~d.field_posted) & d.xwalk_ok).astype(int) if arch != 'ERP three-way match' else 0
        avail = d.period + lag
        backlog = pd.Series(dtype=float)
        for t in range(T + 6):
            new = score[flagged & (avail == t)]
            pool = pd.concat([backlog, new])
            if pool.empty: continue
            take = pool.nlargest(K).index
            reviewed_at[take] = t
            backlog = pool.drop(take)
    rev_flag = flagged & (reviewed_at >= 0)
    confirmed_line = rev_flag & d.true_exc
    det = sum(d['x_' + t].where(rev_flag & (hits[t] > 0), 0.0) for t in TYPES)   # component-level credit
    caught = det > 1e-6
    lat = (reviewed_at - d.period)[caught]
    tot = int(d.true_exc.sum())
    out = dict(arch=arch, flags=int(flagged.sum()), reviews=int((reviewed_at >= 0).sum()),
               flag_reviews=int(rev_flag.sum()), true_pos=int(caught.sum()),
               false_pos_reviews=int((rev_flag & ~d.true_exc).sum()),
               precision=int(confirmed_line.sum()) / max(1, int(rev_flag.sum())),
               recall=int(caught.sum()) / max(1, tot),
               dollar_recall=det.sum() / max(1e-9, d.exposure.sum()),
               gross_exposure=d.exposure.sum(), detected=det.sum(), residual=d.exposure.sum() - det.sum(),
               prepay_share=float((lat == 0).mean()) if len(lat) else np.nan,
               mean_latency=float(lat.mean()) if len(lat) else np.nan,
               p90_latency=float(lat.quantile(.9)) if len(lat) else np.nan)
    for t in TYPES:
        g = d['x_' + t].sum()
        out['dr_' + t] = d['x_' + t].where(rev_flag & (hits[t] > 0), 0.0).sum() / g if g > 0 else np.nan
        out['gx_' + t] = float(g)
    if return_lines:
        return out, dict(det=det, reviewed_at=reviewed_at, flagged=flagged, hits=hits)
    return out
