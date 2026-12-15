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

About three minutes on one core. It runs the engine in `sim/`, compares three of the
regenerated outputs with the copies shipped in `data/`, then runs the analysis scripts and
prints the numbers the paper reports beside the values they recompute.

Narrower runs:

```
python3 run_all.py --engine     # engine only, about two minutes
python3 run_all.py --analysis   # analysis only, seconds; reads data/ and does not simulate
```

Dependencies: Python 3.8 or later with `numpy`, `pandas`, `scipy` (hierarchical clustering in
`nested_arms.py` and `nested_check.py`) and `openpyxl` (reading the workbooks). Nothing is
downloaded and nothing is written outside the package.

## Contents

```
data/       the inputs the paper reads and the stored outputs it quotes
sim/        the simulation engine and its seeds
analysis/   the scripts that turn data/ into the paper's printed values
run_all.py  the single entry point
```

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
| `recovered_series_fixture.csv` | the nine Alexandria series behind Table 10, one row per documented year with a `source` column. Fifteen of its values are **reconstructed, not read from the source workbook**: infant mortality 2005 and 2006, neonatal mortality 2014, 2016, 2017 and 2018, and the nine gross-governorate-product-per-capita values, 2013 to 2021. They are marked `placeholder`. See "The series fixture behind Table 10" below |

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
| `final_numbers.py` | the headline counts, composites and dimension levels from the final workbook |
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
| `reproduce_block_masking.py` | Table 10: block masking at a three- and five-year gap, the seven figures of each row against the printed ones, and the three family medians of section 4 (12.8, 18.7, 45.4), from `data/recovered_series_fixture.csv`, or from the master workbook with `--master` |

### The series fixture behind Table 10

Table 10 needs nine Alexandria series with their documented years. Eight are read from the
run's own printed output; the ninth is not printed anywhere, so the fixture carries
placeholder values for it. Fifteen values in `data/recovered_series_fixture.csv` are
reconstructed rather than read from the source workbook, and the `source` column marks
each one: infant mortality 2005 and 2006, neonatal mortality 2014, 2016, 2017 and 2018,
and the nine gross-governorate-product-per-capita values, 2013 to 2021. They are not the
workbook's values.

The point counts, the coverage shares, the refused set and the error on the refused points
do not depend on them: 63 and 48 points, 95.2 and 37.5 per cent, three and thirty refused,
19.2 and 12.8 per cent. The medians that run over accepted points do depend on them. The
family rule error at a five-year gap, 27.0, holds as long as both per-capita points carry
an error above 27.2 per cent, which is what the placeholders assume; the series is a
nominal product in current prices whose single-year carry error is already 24.1 per cent.

`python3 analysis/reproduce_block_masking.py --master <workbook>` replaces the fixture
with sheet `Master` of the Alexandria indicator database and reprints the same fourteen
figures from the real values, so the fixture can be retired without touching anything
else.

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
