"""coverage.py - deterministic evidence-coverage analysis on the SAME inventories used by sim.py.

A rule r is fully supported by architecture a when every evidence field in Req(r) is held by a
(strict criterion, eq. 1). Graded coverage is the mean share of required fields held (eq. 2).
Holdings are derived from sim.FIELDS, so coverage and execution cannot drift apart.
"""
import itertools, sim

ALIAS = {'doc_linked': 'supporting_document'}          # machine link and paper document carry the same evidence
LABEL = {
    'vendor_id': 'vendor identifier', 'invoice_id': 'invoice number', 'invoice_amount': 'invoice amount',
    'pay_item': 'contract pay item', 'eticket_ref': 'e-ticket reference on invoice line', 'payment_rule': 'contract payment rule',
    'supporting_document': 'supporting document', 'invoice_quantity': 'invoiced quantity',
    'field_qty': 'accepted installed quantity', 'xwalk_ok': 'object-pay-item crosswalk',
    'authorized_contract_rate': 'authorized unit rate', 'stored_allowed': 'stored-material provision',
    'eticket_qty': 'e-ticket delivered quantity', 'inspection_accepted': 'inspection acceptance',
    'invoice_rate': 'invoiced unit rate', 'change_order_status': 'change-order status',
    'billed_pct': 'billed share of item value', 'progress_pct': 'verified physical progress',
    'sov_equal': 'schedule-of-values instalment rule', 'co_ref': 'change-order reference',
    'model_revised': 'model revision status',
}
RULES = {
    'E01': ('Duplicate billing', ['vendor_id', 'invoice_id', 'invoice_amount', 'pay_item', 'eticket_ref', 'sov_equal']),
    'E02': ('Unsupported charge', ['invoice_amount', 'supporting_document']),
    'E03': ('Quantity overbilling', ['invoice_quantity', 'field_qty', 'xwalk_ok', 'authorized_contract_rate',
                                     'payment_rule', 'stored_allowed', 'eticket_qty', 'inspection_accepted']),
    'E04': ('Unit-rate mismatch', ['invoice_quantity', 'invoice_rate', 'authorized_contract_rate', 'change_order_status']),
    'E05': ('Billing ahead of progress', ['billed_pct', 'progress_pct', 'xwalk_ok', 'payment_rule', 'sov_equal']),
    'E06': ('Unapproved change', ['invoice_quantity', 'change_order_status', 'co_ref', 'model_revised', 'xwalk_ok']),
    'E07': ('Delivery without acceptance', ['invoice_quantity', 'eticket_qty', 'field_qty', 'inspection_accepted', 'xwalk_ok']),
}
ALLF = sorted({f for _, req in RULES.values() for f in req})
LEGACY = ['Document review', 'ERP three-way match', 'BIM-enabled quantity control']


def holdings(arch):
    return {ALIAS.get(f, f) for f in sim.FIELDS[arch]} & set(ALLF)


def covered(H, r): return set(RULES[r][1]) <= set(H)
def coverage(H): return [r for r in RULES if covered(H, r)]
def graded(H): return sum(len(set(RULES[r][1]) & set(H)) / len(RULES[r][1]) for r in RULES) / len(RULES)
def missing(H, r): return sorted(set(RULES[r][1]) - set(H))


def marginal(H):
    base = len(coverage(H)); out = {}
    for f in ALLF:
        if f not in H:
            g = len(coverage(set(H) | {f})) - base
            if g > 0: out[f] = g
    return out


def greedy_path(H):
    H = set(H); path = []
    while len(coverage(H)) < len(RULES):
        best = None
        for f in ALLF:
            if f in H: continue
            g = len(coverage(H | {f})) - len(coverage(H))
            # tie-break: field that completes the most required-field slots of uncovered rules
            slots = sum(f in RULES[r][1] for r in RULES if not covered(H, r))
            key = (g, slots, f)
            if best is None or key > best[0]: best = (key, f)
        H.add(best[1]); path.append((best[1], best[0][0]))
    return path


def analyse():
    R = {'arch': {}, 'unions': {}}
    for a in sim.ARCH:
        H = holdings(a)
        R['arch'][a] = dict(fields=len(H), rules=coverage(H), n=len(coverage(H)), graded=graded(H),
                            missing={r: missing(H, r) for r in RULES if not covered(H, r)},
                            marginal=marginal(H), to_full=len(set(ALLF) - H))
    for k in (2, 3):
        for combo in itertools.combinations(LEGACY, k):
            H = set().union(*(holdings(a) for a in combo))
            R['unions'][' + '.join(combo)] = dict(rules=coverage(H), n=len(coverage(H)),
                                                  uncovered={r: missing(H, r) for r in RULES if not covered(H, r)})
    held_by = {f: [a for a in LEGACY if f in holdings(a)] for f in ALLF}
    R['held_by_no_legacy'] = [f for f, v in held_by.items() if not v]
    R['held_by'] = held_by
    return R


if __name__ == '__main__':
    import json
    R = analyse()
    for a, v in R['arch'].items():
        print(f"{a:30s} fields {v['fields']:2d}  strict {v['n']}/7 {v['rules']}  graded {v['graded']:.3f}")
        print('     missing fields to full coverage:', v['to_full'], ' single-field gains:', v['marginal'])
    for k, v in R['unions'].items(): print(f"  {k:70s} {v['n']}/7 uncovered={v['uncovered']}")
    print('held by no legacy architecture:', R['held_by_no_legacy'])
