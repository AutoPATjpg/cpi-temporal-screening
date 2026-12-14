# CPI indicator screening - replication package

Replication package for a four-rule screening protocol for composite indicators, applied to the
City Prosperity Index: 62 indicators for one city over two years, as set out in *Screening 62 City
Indicators for Two-Year Comparison: A Feasibility Framework, with Evidence from Alexandria*. The package holds the data, the
simulation engine and the analysis scripts, so the experiments behind the reported numbers can be
run again rather than taken on trust. The text of the paper is not distributed here.

Everything is in [`replication/`](replication/):

- `run_all.py` - the single entry point for the whole package
- `data/` - the inputs and the stored outputs the reported numbers are read from
- `sim/` - the simulation engine, its calibration files and the stored 120-city base
- `analysis/` - the scripts that turn `data/` into the reported values
- `README.md` - the full description of the package, file by file

## Requirements

Python 3.8 or later with `numpy`, `pandas`, `scipy` and `openpyxl`. One input, the published global
base workbook, is an old-format Excel file (pre-2007 `.xls`) carrying an `.xlsx` extension, so
`xlrd` is needed as well as `openpyxl`. Nothing is downloaded and nothing is written outside the
package.

## Run

```
cd replication
python3 run_all.py
```

About three minutes on one core. It runs the engine in `sim/`, compares three of the regenerated
outputs with the copies shipped in `data/`, then runs the analysis scripts and prints the reported
numbers beside the values they recompute.

Narrower runs:

```
python3 run_all.py --engine     # engine only, about two minutes
python3 run_all.py --analysis   # analysis only, seconds; reads data/ and does not simulate
```

`run_all.py` prints `MATCH` only when a regenerated file equals its shipped copy value for value:
`sim/mnar_table.json` against `data/mnar.json`, `sim/fam62.json` against
`data/family_membership_62.json`, and `sim/bias_sensitivity.json` against
`data/bias_sensitivity.json`.

## Citation

If you use this package, cite the paper:

> Screening 62 City Indicators for Two-Year Comparison: A Feasibility Framework, with Evidence
> from Alexandria. ICCAE-18, 2026.
