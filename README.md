# CPI indicator screening - replication package

This repository holds the replication package for a four-rule screening protocol for composite
indicators, applied to the City Prosperity Index. The package recomputes the Alexandria numbers
that sections 4 and 6 of the paper report, from the workbooks and the fixed table data. The text of
the paper itself is not included: no manuscript and no manuscript-building script is distributed
here.

Everything is in [`replication/`](replication/):

- `analysis/` - 13 scripts that recompute the reported numbers and the sensitivity runs
- `data/` - 16 input files: the workbooks, the published base tables and the fixed run outputs
- `tables_src.py`, `tables_practice_v10.py` - the table data the paper reports
- `refs_v10.py` - the 75-entry reference list, in order of first appearance
- `verify.py` - mechanical checks on the built documents (those documents are not in this package)
- `README.md` - the full description of the package, file by file

## Requirements

python3 with `openpyxl`, `pandas`, `numpy` and `scipy`. One input, the published global base
workbook, is an old-format Excel file (pre-2007 `.xls`) carrying an `.xlsx` extension, so `xlrd` is
needed as well as `openpyxl`.

## Run

```
cd replication
python3 analysis/final_numbers.py
python3 analysis/v10b_numbers.py
python3 analysis/stress_unmeasured_rungs.py
python3 analysis/bias_sensitivity.py
python3 analysis/family_leakage.py
python3 analysis/mnar.py
python3 analysis/transfer_test.py
python3 analysis/transfer_sensitivity.py
python3 analysis/global_layer.py
python3 analysis/egypt_unemployment.py
```

Each script prints the values it recomputes and fails loudly if one does not come out.

## What is not in the package

The paper text and the scripts that build the documents are not distributed here. The simulation
engine that generated the values of the tables in section 4 is not part of this release; its
outputs are fixed as table data. The SIDRA and CAPMAS extracts behind two of the cross-country
tables are not redistributed. Every external input that is included is a published report or
dataset, listed in the reference list.
