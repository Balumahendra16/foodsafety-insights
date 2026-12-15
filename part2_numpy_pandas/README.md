# Part 2 — NumPy and Pandas data wrangling

## Run

```powershell
python -m pip install -r requirements.txt
python analysis.py
```

Run from this folder. `analysis.ipynb` contains the same workflow in titled cells. The notebook and script use only this part's copy of the four raw CSVs. The run writes `quality_log.csv`, `missingness.csv`, and `feature_missingness.csv` here.

## Cleaning and measured quality log

The source is the synthetic dataset supplied with the project. All four CSVs are read as text before conversion. The script prints `head()`, `info()`, `describe()`, and `shape` for every raw table. `quality_log.csv` records the measured affected-row count and planned handling for 21 distinct quality issues, including spelling variants, ZIP repairs and invalid ZIPs, mixed dates, placeholders, duplicates, orphan keys, score defects, grade variants, unknown codes, and critical-flag variants.

| Table | Raw rows | Clean rows | Main row removals / changes |
|---|---:|---:|---|
| Establishments | 7,600 | 7,600 | 117 invalid ZIPs remain missing; 94 ZIP/borough conflicts are flagged, not inferred. |
| Inspections | 32,439 | 31,739 | 444 duplicate IDs, 55 placeholders, 11 orphan establishments, and 190 repeated visits under new IDs removed. |
| Violations | 102,404 | 101,701 | 703 citation rows tied to removed or absent visits removed; 249 unknown-code citations remain as `UNK`. |
| Violation codes | 26 | 27 | Add one explicit `UNK` lookup row so unknown source codes remain referentially valid. |

Inspection duplicates are handled in two ways: first by canonical inspection ID, then by the visit key `(est_id, parsed date, canonical type)` even if the second copy has a new ID. Violation rows from visits removed in either pass are removed before score aggregation. Dates are parsed with six explicit formats; slash dates are month-first; 1900 placeholder visits are dropped. Borough and cuisine are canonicalized, ZIPs remain text, and invalid score values are reconciled using the lookup point sum when all citation codes are known. There are 244 plausible recorded-score mismatches and 696 untrusted recorded scores; 930 score rows were repaired/recomputed, while 10 untrusted scores with unknown point values remain unscored.

The code lookup is authoritative for points and criticality. `99Z` is preserved as `UNK` with unknown criticality and no inferred points. Score bands are A = 0–13, B = 14–27, C = 28+, with a 100-point plausibility cap. Blank grades are flagged before derivation; pre-permit visits receive N, high-scoring cycle-initial visits remain Pending, and a truly unknown score is not filled with a fabricated grade.

## Missingness and features

| Table / feature | Missing | Percent | Treatment |
|---|---:|---:|---|
| Establishments: ZIP | 117 | 1.54% | Keep missing; no geographic guess. |
| Establishments: permit date | 153 | 2.01% | Keep missing; not used to infer risk. |
| Inspections: reconciled score | 10 | 0.03% | Unknown point coverage prevents a defensible score. |
| Inspections: recorded score | 696 | 2.19% | Preserved as a source field; derived score is a separate field. |
| Days since previous visit | 7,597 | 23.94% | Structural: first visit has no previous visit. |
| Previous initial score | 18,031 | 56.81% | Structural for non-initial visits and first initial visit. |
| Earlier poor initial count / repeat flag | 10,451 each | 32.93% | Structural on re-inspection and pre-permit rows; history flag is defined on cycle-initial rows. |

The inspection-to-establishment merge is a left join with `validate="many_to_one"`: it retains all 31,739 valid inspections and creates neither losses nor multiplication. Code attributes are attached to long-form citations with many-to-one validation. A set-difference anti-join finds 3 establishments with no inspection. The category pivot has 31,739 rows and one column per violation category.

History features are sorted by establishment and date. `days_since_previous_visit` uses `diff()` across all visit types; `previous_initial_score` and earlier-poor counts use only `Cycle / Initial` observations with `shift()`, so a quick re-inspection cannot replace the prior cycle baseline. A repeat offender is an establishment with at least two initial scores of 28 or more; this flags 513 of 7,600 establishments.

## NumPy and vector rules

For the 21,279 scoreable initial visits, the notebook converts score, violation count, critical count, and month to typed NumPy arrays and reports each shape/dtype, largest values, every 5,000th value, and a slice. It uses boolean masks, `np.select`, `np.digitize`, safe `np.divide`, normalization, z-scores, percentiles, and broadcast month-by-borough comparisons without row loops. The month × borough means are reshaped into quarterly means; borough averages are broadcast to express monthly deviations from each borough's own baseline.

Pandas groupby, pivot, merge, `shift`, and `diff` produce the summary tables and longitudinal features. The full 21-issue log, missingness reports, array samples, group summaries, and assertions are printed when the notebook or script runs.

## AI assistance

AI assistance was used to help implement and review the code and draft this README. The submitting student should review the transformations and be able to explain how missingness, joins, and historical features are handled.
