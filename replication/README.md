# Replication package: screening 62 city indicators over two years

This package holds the data, the simulation engine and the analysis scripts behind
*Screening 62 City Indicators for Two-Year Comparison: A Feasibility Framework, with
Evidence from Alexandria*. Every number printed in the paper comes from a file in `data/`
or from a computation over one, and the engine that produced those files is here, so the
experiments can be run again rather than taken on trust.

## Run it

```
python3 run_all.py
```

About five minutes on one core. It runs the engine in `sim/`, compares three of the
regenerated outputs with the copies shipped in `data/`, then runs the analysis scripts and
prints the numbers the paper reports beside the values they recompute. It closes by summing
the three panel counts, 5,570 Brazilian municipalities, 203 global cities and 27 Egyptian
governorates, against the paper's 5,800 units.

Narrower runs:

```
python3 run_all.py --engine     # engine only, about two minutes
python3 run_all.py --analysis   # analysis only, a few minutes; reads data/ and does not simulate
python3 run_all.py --long       # also the long run: the eight recovery methods, about eleven minutes
```

Dependencies: Python 3.8 or later with `numpy`, `pandas`, `scipy` (hierarchical clustering in
`nested_arms.py` and `nested_check.py`), `openpyxl` (reading the workbooks) and `scikit-learn`
(the M4 arm of `analysis/recovery_methods.py`, iterative imputation over each indicator's
city-by-year panel; without it that script falls back to a hand-written iterated
conditional-mean imputer and says so). Nothing is downloaded and nothing is written outside
the package.

## Contents

```
data/       the inputs the paper reads and the stored outputs it quotes
sim/        the simulation engine and its seeds
analysis/   the scripts that turn data/ into the paper's printed values
docs/       conference-version-notes.md, what the ten-page version leaves out
run_all.py  the single entry point
```

`docs/conference-version-notes.md` lists the material that is in the full paper but not in the
ten-page conference version: the values it reports, what it establishes, and the section or
table where the full paper makes the argument. It paraphrases, so the file carries no text of
the paper itself.

### data/

| file | what it is |
| --- | --- |
| `CPI_Alexandria_2014_2024_final_FINAL-f3699cd4.xlsx` | the Alexandria screening: 62 indicators, two years, expected error, tolerance, gap band, rung, method, inside/outside flag, score and the recorded reason per cell. Sheet `القيم النهائية` |
| `CPI_Alexandria_2014_2024_final_FINAL-a09a0787.xlsx` | the earlier cut of the same workbook, kept so the effect of the last cleaning pass can be traced |
| `CPI_62_V2_Ladder_v5-1ee71d2f.xlsx` | the documentation ladder: rung, declared maximum lag, definitional status per indicator. Sheet `V2_ladder_62` |
| `UNHabitat_CPI_global_base_2016.xlsx` | the 2016 global CPI base used for the cross-city comparison |
| `UNHabitat_global_city_panel_1990_2019.xlsx` | the city panel behind the transfer tests |
| `egypt_series_62.xlsx` | the Egyptian series for the 62 indicators |
| `egypt_panel_27x11.xlsx` | the 27-governorate, eleven-indicator Egyptian panel behind the Egypt column of Table 2: `Wide_27x11` the panel with a value and a year per indicator, `Long_all_values` every value with its source, page and match flag, `Notes` the reconstruction, including the three proxy or derived values |
| `recovery_test_real_data.xlsx` | the real-data recovery test: bounded and unbounded shares, correlations |
| `CPI_reports_inventory_full_2026-12-14-5ebc51fb.xlsx` | the report inventory behind the documentation counts |
| `mnar.json` | Table 22 and its bounds check |
| `bias_sensitivity.json` | Table 21, four bias strengths |
| `family_membership_62.json` | the recovered behaviour families, indicator by indicator |
| `family_leakage.json` | the nested-assignment check on those families |
| `transfer_test.json`, `transfer_sensitivity.json` | the transfer tests of section 5 |
| `global_layer.json` | the global layer comparison |
| `egypt_unemployment.json` | the Egyptian unemployment series and its treatment |
| `alexandria_block_masking_series.csv` | the nine Alexandria series behind Table 10, one row per documented year with a `source` column, 107 values in all. Derived from `Master_sheet_v662h.xlsx`, sheet `Master` (see "The series behind Table 10" below). Every row is marked `workbook:Master` |
| `brazil_municipal_panel_2010_2022.xlsx` | the Brazilian municipal panel behind Table 2's Brazil column and section 3: 5,570 municipalities, eight indicators, 2010 and 2022. Sheets `panel` (the values), `counts` (coverage per indicator and year), `provenance` (every indicator-year traced to its SIDRA table, variable, category and API URL), `definitions` (the definition of each indicator in each year, including the two breaks the paper notes), `printed_values` (the eleven figures the script checks) and `readme` |

### sim/

| script | what it produces |
| --- | --- |
| `sim2.py` | the calibrated synthetic city: family parameters, scoring rules and transforms, the series generator |
| `run_experiment.py` | the method tournament behind sections 4.2 and 4.3: 40 worlds, 184,209 decisions, written to `rows.json` |
| `trace.py` | the composite simulation behind Table 15: 120 replicates, five hidden shares, three arms, written to `trace_rows.json` |
| `mnar_trace.py`, `mnar_cells.py` | the masking that follows performance on the `trace.py` harness, and the per-cell bound check |
| `mnar_table.py` | compiles the two into `mnar_table.json`, the shape `data/mnar.json` holds |
| `fingerprint.py` | the behaviour fingerprints behind section 4.4, written to `fp.json` |
| `fam62.py` | the recovered families by indicator code, from `base120.pkl`, written to `fam62.json` |
| `v7_design.py` | the design and bias runs behind Tables 15, 16 and 21 |
| `sens_bias.py` | one bias strength per call, the runner behind Table 21 |
| `sens_bias_runs.py` | the four strengths the paper reports, written to `bias_sensitivity.json` |
| `nested_arms.py` | the recovery arms of Table 13, including the nested clustering |
| `nested_check.py` | the check that the recovered families survive the nested assignment |
| `calib.json`, `phi.json` | the calibration constants the engine reads |
| `base120.pkl` | the 120-city base the family and nested runs read (a stored intermediate, 10 MB) |

`base120.pkl` is a stored intermediate rather than something the package rebuilds: it is the
120-city draw that `fam62.py`, `nested_arms.py` and `nested_check.py` cluster, and shipping it
keeps those three runs identical from one machine to the next.

### analysis/

Each script reads `data/` and prints the numbers the paper reports next to the values it
recomputes, so a reader can check a sentence without rerunning the engine.

| script | what it checks |
| --- | --- |
| `final_numbers.py` | the headline counts, composites, dimension levels and number of scored indicators per dimension from the final workbook |
| `v10b_numbers.py` | the same over the cells the paper prints, with the composition effects |
| `stress_unmeasured_rungs.py` | what the composite does when unmeasured cells are dropped or carried |
| `bias_sensitivity.py` | Table 21 against `data/bias_sensitivity.json` |
| `family_leakage.py` | the nested-assignment check against `data/family_leakage.json` |
| `mnar.py` | Table 22 and the bounds check against `data/mnar.json` |
| `transfer_test.py`, `transfer_sensitivity.py` | the transfer tests and their sensitivity |
| `global_layer.py` | the global layer comparison |
| `egypt_unemployment.py` | the Egyptian unemployment treatment |
| `egypt_coherence.py` | the Egypt column of Table 2 in full: mean pairwise r, alpha, the first-component share, the leave-one-out minimum and the rank stability, from `data/egypt_panel_27x11.xlsx` |
| `inventory_counts.py` | the counts of section 2: thirty reports, eight countries, sixteen Saudi and fourteen international, none stating a rule, two measuring what a substitution did, from the inventory workbook |
| `recovery_real.py` | the real-data recovery test, every block against the workbook |
| `reproduce_block_masking.py` | Table 10: block masking at a three- and five-year gap, the seven figures of each row against the printed ones, and the three family medians of section 4 (12.8, 18.7, 45.4), from `data/alexandria_block_masking_series.csv`, or from the master workbook itself with `--master`, which also writes that file with `--dump-series` |
| `reproduce_table2_brazil.py` | Table 2's Brazil column and the figures of section 3 that come from the same panel: eleven values, alpha, the first component, the drop-one minimum, the cross-year correlation, the panel counts and the median rank movement, each against `printed_values` at its printed precision; exits non-zero on any mismatch |
| `brazil_winsorising.py` | the winsorising figures of section 3, the standardised maximum 9.52, the clipped maximum 2.89 and the rank correlation 0.997, and the dispersion figures of section 6.5.3 that come from the same composite: standard deviation, interquartile range and skewness in each year, the second and third largest municipalities and the count above three, with the 2010 panel printed beside the 2022 figures |
| `density_term.py` | the documentation-density term of section 6.6: the recovery error at each density and gap band, and what the density adds once the spread between the bracketing values is held fixed |
| `unit_split.py` | the unit of the split in the transfer test: coverage and median error when the held-out fifth is drawn by cluster and at random, global panel and Brazil, against the in-sample figures |
| `spread_gate.py` | the spread as a gate: coverage, median error and the gain over accepting every cell as the spread threshold moves, and what refusing cells on the spread does to the composite |
| `spread_band.py` | the band of section 6.6 and Table 30: the seven spread bands with their cell counts, median errors and the 80 and 95 per cent band widths, then the band fitted on four fifths of the cities and checked on the fifth, which reproduces 79.9 and 94.9 per cent and prints `SPREAD BAND REPRODUCED` |
| `recovery_methods.py` | the long run: eight recovery methods over the 8,406 interior cells of the basic-services panel, M1 to M5b, each with its coverage, median error and share within five points, and the panel rebuilt from the shipped predictions before anything is compared. About eleven minutes; run it with `run_all.py --long` |
| `mnar_test.py` | Documentation by year, level and spread; Little's MCAR test; and the observed interior and final-year medians (section 6.6). The edge results do not estimate a panel-wide median. |
| `families_test.py` | Relative-error comparison across families (Table 31), with zero targets excluded; normalized and raw spread checks, gap counts and the within-cap comparison. |

To run just these two tests, use `python3 analysis/mnar_test.py` and `python3 analysis/families_test.py`.
Using `OPENBLAS_NUM_THREADS=1` can avoid thread overhead in the missingness test.

### The series behind Table 10

Table 10 needs nine Alexandria series with their documented years, 107 values in all. They
are read from `Master_sheet_v662h.xlsx`, sheet `Master` (149,137 rows), the Alexandria
indicator database: rows at city, governorate or modelled-city level whose place names
Alexandria, for the nine indicators of the design, taking the indicator, year, value and
unit columns, with the unit scaled for counts of persons and duplicate values within a year
collapsed by median, which is what the run did. The workbook is not shipped; it is the
project's master database.

`data/alexandria_block_masking_series.csv` is those nine series as the run read them, one
row per documented year with the `source` column marked `workbook:Master`.
`python3 analysis/reproduce_block_masking.py --master <workbook> --dump-series <file>`
rewrites it from the workbook, and the rewrite is identical to the shipped file, so a
holder of the workbook can check every value behind Table 10 with one flag.

The figures do not depend on any reconstructed value: all fourteen printed figures of
Table 10 reproduce from the workbook and from the shipped series alike.

### The Brazilian panel behind Table 2

Table 2's Brazil column and the Brazil figures of section 3 come from
`data/brazil_municipal_panel_2010_2022.xlsx`: 5,570 municipalities, eight indicators, the
2010 and 2022 censuses, joined on the municipality code. Its `provenance` sheet traces every
indicator-year to the SIDRA table, variable, category and API URL it was read from, and its
`definitions` sheet records the definition used in each year. Two of those definitions
change between the censuses, income from household to individual and the sanitation and
bathroom shares from households to persons; the paper's Table 1 note says so.

`python3 analysis/reproduce_table2_brazil.py` recomputes the eleven figures the paper
prints from that column and compares each with `printed_values` at its printed precision,
exiting non-zero if any differs. `python3 analysis/brazil_winsorising.py` recomputes the
three winsorising figures of section 3.

## What the engine reproduces exactly

`run_all.py` compares three regenerated files with the shipped ones and prints `MATCH` only
when they are equal value for value:

- `sim/mnar_table.json` against `data/mnar.json` (Table 22 and its bounds check)
- `sim/fam62.json` against `data/family_membership_62.json` (the recovered families)
- `sim/bias_sensitivity.json` against `data/bias_sensitivity.json` (Table 21)

The remaining engine outputs feed the analysis scripts directly and are checked there.

## Inputs

Every file the scripts read is in `data/`; no input is withheld, and the package runs with no
network access. One workbook used while preparing the UN-Habitat comparison, the raw 2016 CPI
file, is not part of the package because no reported number depends on it: the comparison
reads `UNHabitat_CPI_global_base_2016.xlsx` and the city panel instead.

## Citation

If you use this package, cite the paper:

> Screening 62 City Indicators for Two-Year Comparison: A Feasibility Framework, with Evidence
> from Alexandria. ICCAE-18, 2026.
