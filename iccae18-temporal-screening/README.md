# Replication package - composite-indicator screening protocol (v10, 14 December 2026)

This package recomputes the Alexandria numbers that sections 4 and 6 report, and carries the
table data and the analysis scripts behind the paper. The text of the paper itself is not
included: no manuscript file and no manuscript-building script is distributed here, so the
package reproduces the numbers, not the typesetting.

## What is in here

    tables_src.py              the table data the paper reports (data literals)
    tables_practice_v10.py     the three tables on published practice (30 reports, 9 cross-country
                               cases, the documentation audit by country)
    refs_v10.py                the 75-entry reference list, in order of first appearance
    verify.py                  automated checks on the built PDFs
    analysis/final_numbers.py  recomputes every Alexandria number in sections 4 and 6
    analysis/v10b_numbers.py   same computation, kept as an independent copy
    analysis/stress_unmeasured_rungs.py  the section 6.4 stress test: the 53 cells on an
                               unmeasured rung carrying twice the carry-rung error
    analysis/bias_sensitivity.py  prints Table 21 from the fixed sensitivity runs
    analysis/family_leakage.py    the nested check behind section 4.5: the families
                               re-formed with each indicator removed
    analysis/mnar.py           prints Table 22 from the fixed runs of the masking that
                               follows performance, and the check on score bounds
    analysis/transfer_test.py  the section 6.5 transfer test: reads the UN-Habitat global
                               base, applies the mapping and the cleaning rule, and prints
                               Table 23, the family comparison and the abstention counts
    analysis/transfer_sensitivity.py  the three sensitivity variants of section 6.5
    analysis/global_layer.py   the section 6.5.5 global panel: coherence, within-city change,
                               leave-one-out stability and rank stability, from Panel_long
    analysis/egypt_unemployment.py  the section 6.5.4 series: means, rank correlations, the
                               Alexandria trajectory and the row-level total-between check
    data/egypt_series_62.xlsx  the Egyptian series workbook, unchanged
    data/egypt_unemployment.json  the section 6.5.4 numbers
    data/UNHabitat_global_city_panel_1990_2019.xlsx  the global panel, unchanged
    data/global_layer.json     the section 6.5.5 numbers
    data/transfer_test.json    the section 6.5 numbers Table 23 prints
    data/transfer_sensitivity.json  the three sensitivity variants
    data/UNHabitat_CPI_global_base_2016.xlsx  the global base of section 6.5, unchanged (an old-format
                               Excel workbook, see the note below)
    data/family_membership_62.json  the recovered families of section 4.4 by indicator code
    data/mnar.json             the runs behind Table 22 and the bounds check
    data/bias_sensitivity.json the three sensitivity runs behind Table 21, with the
                               crossover run the text cites
    data/                      the inputs behind the numbers

## Requirements

    python3 with python-docx (all three builders)
    openpyxl (the analysis scripts)
    LibreOffice (soffice) to convert docx to pdf

## Rebuild, in order

    cd replication_package
    python3 analysis/final_numbers.py
    python3 analysis/stress_unmeasured_rungs.py
    python3 analysis/bias_sensitivity.py
    python3 analysis/family_leakage.py
    python3 analysis/mnar.py
    python3 analysis/transfer_test.py
    python3 analysis/transfer_sensitivity.py
    python3 analysis/global_layer.py
    python3 analysis/egypt_unemployment.py

Each analysis script prints the values it recomputes and fails loudly if one does not come out.
`verify.py` is kept for completeness but it checks the built documents (page counts, reference
numbering, table captions, frozen numbers), and those documents are not distributed with this
package, so it has nothing to read here.

## What the checks cover

`verify.py` checks, mechanically:

  1. page counts: 37 / 9 / 8
  2. the reference list is [1]..[75] with no gap and no duplicate
  3. no citation points at a missing reference, every reference is cited at least once, and the
     numbering follows first appearance
  4. table captions run Table 1..Table 27 with no gap
  5. every one of the 30 report rows in Table 1 cites a reference that names that report
  6. the frozen numbers (46.9, 50.6, 3.7, 40.9, 43.1) are present in the full paper

## Reproducibility, seeds and replicate counts

Nothing in the analysis draws a random number except `analysis/transfer_test.py`: the analysis
scripts are deterministic and no seed is used or needed. The simulated values the tables report
are fixed in `tables_src.py` and `tables_practice_v10.py` as data. The replicate counts
behind those values are recorded in the table notes in the paper: 120 replicates per indicator for
the tolerance cells, 200 replicates per row for the design experiments, and 59,510 leave-one-out
decisions for the grouping comparison.

`analysis/final_numbers.py` reads the two workbooks in `data/` and recomputes, from them: the
acceptance record for 2014 and 2024, the six dimension scores, the two composites, the judged-cell
counts and tolerance medians, the common subset of indicators scored in both years, and the rung
counts. It needs no simulation: every number it produces is derived from the workbook columns.

`analysis/stress_unmeasured_rungs.py` reads the same workbook and runs the stress test of section
6.4: the 53 cells whose value comes from a recomposition of official components or a substitute at
another geographic level carry the error of the carry rung available for their series, so the script
doubles that error, drops every cell whose doubled error exceeds its tolerance, and recomputes the
composite and the dimension scores. It prints 7 cells leaving 2014 and 10 leaving 2024, composites
of 46.9 on 15 cells and 59.8 on 13, and governance in 2024 at 90.9 on a single cell, and it fails
loudly if any of those values does not come out.

`analysis/bias_sensitivity.py` prints Table 21 from `data/bias_sensitivity.json`, the fixed outputs
of the three runs that vary the size of the definitional bias, and checks each printed value.

`analysis/mnar.py` prints Table 22 from `data/mnar.json`: masking that follows performance, at
three strengths, against the random masking of Table 15, with the per-cell check that the result is
not an artefact of scores sitting at a bound.

`analysis/transfer_test.py` reads `data/UNHabitat_CPI_global_base_2016.xlsx`, keeps the 21
columns that match an indicator of the 62, applies the written cleaning rule of section 6.5 (a
country-level unit correction for physician density, a per-cent to ratio correction for equitable
enrolment, and bounds on five columns), scores each indicator by its percentile within the sample,
and masks 30 and 50 per cent of the eighteen core cells at random and by a weight that follows
performance. It prints Table 23 and writes `data/transfer_test.json`, which is the file the table
was built from. Unlike the rest of the package this script draws random numbers, so the seed and
the draw count are fixed in the script (40 draws per cell, seed 20261214); a rerun reproduces the
same table. `analysis/transfer_sensitivity.py` repeats the test without the internet column,
without the two zero values in turnout and in slums, and with the homicide bound at 30.

Section 6.5.2 to 6.5.4 (the Brazilian panel and the Egyptian two-year indicators) are not
recomputed by this package: the
SIDRA and CAPMAS extracts behind Tables 24 and 25 are not redistributed here, and the numbers are
carried from the section as written. What the package does reproduce is section 6.5.1, the
cross-sectional test on 221 cities, from the UN-Habitat base included in `data/`, and section
6.5.5, the global service panel, from the panel file included in `data/`, and the Egyptian
unemployment series of section 6.5.4, from the series workbook included in `data/`.

`analysis/family_leakage.py` prints the nested check behind section 4.5 from
`data/family_leakage.json`: the signature clustering re-formed with each of the 62 indicators
removed in turn, the share of indicators whose family changes, the share of decision cells whose
recommendation changes, and the regret of each arm under the full and the nested assignment.

## What is not in the package

The simulation engine that generated the values in the tables of section 4 is not part of this
release. Its outputs are fixed here as table data, and section 3 of the paper describes the design,
the calibration and the replicate counts. That includes the three sensitivity runs behind Table 21,
fixed in `data/bias_sensitivity.json`, and the four runs behind Table 22, fixed in
`data/mnar.json`. The global base behind section 6.5 is not a run of that engine: it is the
published UN-Habitat table, included unchanged as `data/UNHabitat_CPI_global_base_2016.xlsx`
(ArcGIS item 7623998f6c6848009c9cbee2415b5c47, downloaded 14 December 2026), and every number in
section 6.5 is recomputed from it by `analysis/transfer_test.py`. The file is an old-format Excel
workbook, in the pre-2007 `.xls` (BIFF) format, that carries the `.xlsx` extension; it is published
that way by UN-Habitat and is included here unchanged. `pandas.read_excel` reads it through `xlrd`,
so `xlrd` is needed as well as `openpyxl`, and Excel opens it unchanged. Nothing else is withheld: the
workbooks are the study's own files, and every external input is a published report or dataset
listed in the references.

## Note on the two Alexandria workbooks

`data/CPI_Alexandria_2014_2024_final_FINAL-f3699cd4.xlsx` is the file the paper's numbers are taken
from. `data/CPI_Alexandria_2014_2024_final_FINAL-a09a0787.xlsx` is an earlier copy of the same
file; the analysis scripts produce identical output on either.
