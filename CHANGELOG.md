# CHANGELOG

## v2.19 — 2026-12-06
- REMOVED build_resp.js (builds the response letter to the journal; not part of the reproduction
  and not referenced in the manuscript).
- NEW codecheck.yml (CODECHECK metadata and output manifest) and LICENSE (CC BY 4.0).
- README.md: file table updated.
- Earlier development history removed from this file; it is not needed for reproduction.
- All scripts listed in the manuscript (sim.py, coverage.py, validate.py, run_*.py,
  make_results.py, build_xlsx.py, build_ms.js, doclib.js): UNCHANGED.
- mc_base.csv and the seven sens_*.csv files regenerated with the unchanged scripts. The v2.18 files
  had been written by an earlier version of sim.py and lacked seven columns (gx_E01 to gx_E07, gross
  exposure by exception type) that the current scripts write. All 25 shared columns are identical
  (maximum absolute difference 0.0). Full clean rerun on 2026-12-06 (Python 3, numpy 2.5.3,
  pandas 3.0.5, two cores, about 40 minutes): validate.py PROCEED; outputs/results.json,
  outputs/reach.csv, outputs/h2_gain_share.csv and base_lines.csv byte-identical to v2.18.
- Numbers in the manuscript: UNCHANGED.

## v2.18 — 2026-11-24
- make_results.py: all work moved into main() under `if __name__ == '__main__':` so the
  multiprocessing pool also runs on Windows (spawn start method). Outputs byte-identical.
