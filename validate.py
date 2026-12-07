"""validate.py - gates that must pass before any result is used."""
import numpy as np, sim
B = sim.BASE; ok = {}
d = sim.generate(11)

# V1 exposure identity: billed - entitled == sum of components; no exposure on legitimate lines
x = d[['x_' + t for t in sim.TYPES]]
ok['V1a components non-negative'] = bool((x.values >= -1e-9).all())
ok['V1b invoice - entitlement == exposure'] = bool(np.allclose(d.invoice_amount - d.entitled, d.exposure, rtol=1e-9, atol=1e-6))
ok['V1c legitimate differences carry zero exposure'] = bool((d.loc[d.legit & ~d.true_exc, 'exposure'] == 0).all())
ok['V1d overlap counted once (qty+rate lines)'] = bool(((d.x_E03 > 0) & (d.x_E04 > 0)).sum() > 0 and
                                                       np.allclose(d.exposure, x.sum(axis=1)))

# V2 information sets: no legacy architecture can read ground truth or another layer's fields
truth = {'exposure', 'true_exc', 'entitled', 'q_acc', 'legit'} | {'x_' + t for t in sim.TYPES}
ok['V2a no architecture reads ground truth'] = all(not (set(f) & truth) for f in sim.FIELDS.values())
ok['V2b ERP holds no field evidence'] = not ({'field_qty', 'eticket_qty', 'progress_pct', 'model_revised'} & set(sim.FIELDS['ERP three-way match']))
ok['V2c BIM control holds no rates, keys or CO status'] = not ({'invoice_rate', 'authorized_contract_rate', 'invoice_id', 'vendor_id', 'change_order_status'} & set(sim.FIELDS['BIM-enabled quantity control']))

# V3 rule correctness: no noise, unlimited capacity -> thread finds everything, nothing false
clean = dict(B, meas_sd=0, p_xwalk_missing=0, p_one_to_many=0, p_stale_model=0, p_post_lag=0, p_doc_unlinked=0)
dc = sim.generate(12, clean)
r, L = sim.evaluate(dc, 'ERP-BIM digital thread', clean, capacity=1.0, return_lines=True)
miss = dc[(dc.exposure - L['det']) > 1e-6]
documented = (miss.x_E01 > 0) & (miss.item_type != 'unit')     # altered-id / rounded duplicates of non-ticket items
ok['V3 noise-free thread: every miss is a documented rule limit; precision>=0.99'] = bool(documented.all()) and r['precision'] >= 0.99
print('   V3 detail $-recall', round(r['dollar_recall'], 4), 'precision', round(r['precision'], 4), 'misses', len(miss), 'all documented', bool(documented.all()))

# V4 negative control A: no exceptions at all -> zero exposure, every flag is a false positive
none = dict(B, **{k: 0 for k in ['p_dup', 'p_unsup', 'p_qty', 'p_rate', 'p_timing', 'p_chg', 'p_dwa']})
dn = sim.generate(13, none)
fp = {a: sim.evaluate(dn, a, none, capacity=1.0)['false_pos_reviews'] for a in sim.ARCH}
ok['V4 negative control A: zero exposure generated'] = dn.exposure.sum() == 0
print('   V4 false positives with no exceptions present:', fp)

# V5 negative control B: only ERP-detectable exceptions -> thread gains nothing over ERP
erp_only = dict(none, p_rate=0.01, p_dup=0.01, dup_exact_share=1.0, p_qty=0.01, qty_over_cap_share=1.0)
de = sim.generate(14, erp_only)
re_, rt_ = (sim.evaluate(de, a, erp_only, capacity=1.0)['dollar_recall'] for a in ['ERP three-way match', 'ERP-BIM digital thread'])
ok['V5 negative control B: thread - ERP $-recall < 0.02'] = (rt_ - re_) < 0.02
print('   V5 detail ERP', round(re_, 4), 'thread', round(rt_, 4))

# V6 determinism
ok['V6 same seed -> identical results'] = sim.evaluate(sim.generate(15), 'ERP-BIM digital thread') == sim.evaluate(sim.generate(15), 'ERP-BIM digital thread')

# V7 more review capacity never reduces dollars detected
mono = True
for a in sim.ARCH:
    v = [sim.evaluate(d, a, capacity=c)['detected'] for c in (0.005, 0.01, 0.02, 0.05, 0.1, 0.3)]
    mono &= all(v[i + 1] >= v[i] - 1e-6 for i in range(len(v) - 1))
ok['V7 detection monotone in capacity'] = mono

# V8 ERP catches quantity overbilling only through the authorized-quantity cap
e3 = d[d.x_E03 > 0]; capflag = (e3.cum_invoiced_qty > e3.authorized_quantity).mean()
ok['V8 ERP E03 reach = over-cap share (0.25 +/- 0.08)'] = abs(capflag - B['qty_over_cap_share']) < 0.08
print('   V8 detail share of E03 lines above cap', round(capflag, 3))

for k, v in ok.items(): print(('PASS ' if v else 'FAIL ') + k)
print('OVERALL:', 'PROCEED' if all(ok.values()) else 'STOP')

# ---- coverage gates (same inventories as execution) ----
import coverage as CV
okc = {}
Rc = CV.analyse()
okc['C1 thread holds the union of required fields (7/7 true by construction, reported as such)'] = CV.holdings('ERP-BIM digital thread') >= set(CV.ALLF)
okc['C2 adding a field never reduces coverage'] = all(len(CV.coverage(CV.holdings(a) | {f})) >= len(CV.coverage(CV.holdings(a))) for a in sim.ARCH for f in CV.ALLF)
okc['C3 every required field is held by at least one architecture'] = all(any(f in CV.holdings(a) for a in sim.ARCH) for f in CV.ALLF)
okc['C4 legacy architectures separate on graded coverage'] = len({round(Rc['arch'][a]['graded'], 3) for a in CV.LEGACY}) == 3
for k, v in okc.items(): print(('PASS ' if v else 'FAIL ') + k)
print('COVERAGE OVERALL:', 'PROCEED' if all(okc.values()) else 'STOP')
