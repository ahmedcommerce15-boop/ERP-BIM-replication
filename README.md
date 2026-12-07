# Supplementary Material S1 — ERP–BIM transaction-level control: coverage and rule execution

Reproduces every number in the revised manuscript
"Integrating ERP and BIM for Transaction-Level Infrastructure Cost Control:
Evidence Coverage and Rule Execution Under Equal Review Capacity".

All data are synthetic and regenerated exactly from fixed seeds. No agency savings
or real error prevalence is estimated.

## Files
| File | Role |
|---|---|
| sim.py | Data-generating process, architecture field inventories (FIELDS), rule functions, review queue, metrics |
| coverage.py | Deterministic strict/graded coverage on the same inventories (Tables 6–7) |
| validate.py | 12 verification gates (V1–V8, C1–C4); must end with PROCEED |
| run_mc.py | Base Monte Carlo: 200 replicates x 4 capacities -> mc_base.csv |
| run_sens.py | Six sensitivity sweeps, 100 replicates each -> sens_*.csv |
| run_negctrl.py | Negative control at scale (only ERP-detectable exceptions, 100 replicates) and base line counts -> sens_negctrl.csv, base_lines.csv |
| run_h2.py | H2 test: decomposition of the thread's gain over ERP by exception type (100 replicates, unconstrained capacity) -> outputs/reach.csv, outputs/h2_gain_share.csv |
| make_results.py | Builds outputs/results.json (every manuscript number) and outputs/reach.csv |
| build_xlsx.py | Builds outputs/S1_ERP_BIM_replication_Excel.xlsx, an Excel twin of coverage.py and the rule logic of sim.py (live formulas) |
| parameter_manifest.json | Base-case parameters (Table 4) |
| codecheck.yml | CODECHECK metadata and manifest of output files |
| LICENSE | CC BY 4.0 |
| build_ms.js, doclib.js | Regenerate the manuscript from results.json (Node + docx) |

## Reproduction (about 35 minutes on two cores; clean rerun 2,087 s, all 2,583 numbers reproduced)
```bash
pip install numpy pandas
python validate.py          # all PASS, OVERALL: PROCEED, COVERAGE OVERALL: PROCEED
python coverage.py          # Tables 6-7
python run_mc.py 200        # mc_base.csv
python run_sens.py          # sens_mix/xwalk/legit/prev/noise/lag.csv
python run_negctrl.py       # sens_negctrl.csv, base_lines.csv
python run_h2.py            # outputs/reach.csv, outputs/h2_gain_share.csv
python make_results.py      # outputs/results.json, outputs/reach.csv
node build_ms.js            # optional: rebuild manuscript from results.json
```
Seeds: base 20261121+i (i = 0..199); sensitivity 30000+i; unconstrained reach 40000+i;
negative control 50000+i; validation 11-15. Tested with Python 3.12, numpy 2.x, pandas 2.x.

## Excel twin (no Python needed)
outputs/S1_ERP_BIM_replication_Excel.xlsx re-implements coverage.py (Tables 6–7) and every rule
of the four architectures (sim.rules_doc/erp/bim/thread) as live formulas on the full seed-40000
ledger (10,182 lines, 377,156 formulas). Sheet Reach_Check compares Excel with
sim.evaluate(seed 40000, capacity = 100%): 40 of 40 measures identical (total difference 0).
Edit Parameters or Arch_Fields and all results update. The capacity-constrained review queue
(Table 8) is not re-implemented; its values are on sheet Python_Results.
Rebuild: python build_xlsx.py (needs /tmp ledger export; see top of script).
