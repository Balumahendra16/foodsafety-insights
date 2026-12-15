# Part 1 — Python foundations and data structures

## Run

Use Python 3 and install the one non-standard dependency:

```powershell
python -m pip install -r requirements.txt
python analysis.py
```

Run from this folder so `data/` resolves correctly. `analysis.ipynb` contains the same work in titled cells and can be opened in Colab after uploading this folder's contents. The four original CSVs are included here.

## Source and design

The data is the synthetic, project-supplied Riverton dataset. It is generated example data, not a sample of actual businesses. Tables are read as text first (`dtype=str`, `keep_default_na=False`) so ZIP codes and literal text survive loading. The reusable loader checks required columns and returns a list of dictionaries; `code_lookup` is a dictionary keyed by violation code.

After loading, this part uses Python functions, lists, dictionaries, tuples, sets, counters, and loops for the cleaning and analysis. Pandas is only used to read CSVs and convert them to records. Every part has its own data copy and can run without another part.

## Cleaning decisions and measured results

| Field | Repaired | Failed before later reconciliation | Decision |
|---|---:|---:|---|
| Borough | 1,957 | 57 | Normalize aliases and close one-letter misspellings; unresolved or blank values become `Unknown`. |
| Cuisine | 1,695 | 50 | Map to the 36 canonical labels; unresolved or blank values become `Unknown`. |
| ZIP code | 331 | 117 | Trim ZIP+4 and formatting mistakes, preserve five-character text and leading zeroes; reject blank/`00000` and retain as missing. |
| Inspection date | 15,480 | 55 | Parse six explicit formats; reject the 55 `1900` placeholder visits and any unparseable date. Slash dates are month/day/year. |
| Score | 327 | 696 | Normalize parseable text; treat blank, negative, fractional, nonnumeric, and >100 scores as untrusted and reconcile from citation points. |
| Grade | 8,721 | 595 | Normalize case and pending labels (`Z`, `P`, and “Grade Pending”); keep pending distinct from missing and derive blank grades only where visit rules permit. |

The “failed” count is the initial field-cleaning result, not automatically a dropped-row count. In particular, score failures are reconciled against violation points, and missing grades can be derived from visit type and score. A pre-permit visit is `N`; an initial cycle score of 14 or more is `Pending`; an unresolved score remains unscored. ZIP-prefix conflicts are retained as a flag: 94 were found, and no borough or ZIP was guessed from the conflict.

Dates accepted are ISO `YYYY-MM-DD`, year-first `YYYY/MM/DD`, month-first `M/D/YYYY`, `DD-Mon-YYYY`, `Month d, YYYY`, and compact `YYYYMMDD`. The placeholder date `1900-01-01` (including its source-format equivalent) means “not yet inspected” and is removed before analysis.

| Removed or reconciled item | Count |
|---|---:|
| Duplicate inspection IDs | 444 |
| Placeholder inspection rows | 55 |
| Inspections with no establishment in the register | 11 |
| Duplicate `(est_id, date, type)` visits recorded under a second ID | 190 |
| Citation rows tied to duplicate visit IDs | 649 |
| All citation rows whose visit was removed or absent | 703 |
| Original orphan violation keys | 25 |
| Plausible recorded scores that differed from complete point sums | 244 |
| Untrusted scores repaired from complete point sums | 930 |
| Untrusted scores still unresolved because a code's points are unknown | 10 |

For visits with full lookup coverage, the sum of violation-code points is authoritative; this repairs untrusted scores and replaces plausible scores that disagree. The code `99Z` is not assigned invented points. Its 249 retained citations are labeled `UNK`; when a visit has an untrusted score and an unknown-code citation, that visit stays unscored.

The cleaning leaves 7,600 establishments, 31,739 inspections, and 101,701 linked violation rows. The register retains the `Unknown` bucket and all canonical borough/cuisine labels. The exact counts and printed cleaning report are reproduced by `analysis.py`.

## Data structures, logic, and outcomes

- Cleaned rows stay as a mutable list of dictionaries so each record remains readable and fields can be repaired in place. Visit identity uses immutable tuples `(est_id, date, type)`; sets make uniqueness and membership checks direct. Dictionaries map IDs and codes to records, count codes, and build the nested borough → grade → count table. These structures are mutable except for the tuple keys.
- Set operations find 3 establishments never inspected, 926 establishments with a closure, 887 both closed and later reopened, and 39 closed without a recorded reopening.
- A dictionary counter ranks citations; the top ten are T01 (7,715), M01 (7,320), C02 (5,833), H03 (5,025), M05 (4,962), H01 (4,907), M04 (4,535), P03 (4,384), T02 (4,252), and C01 (4,130). Their category and criticality are printed with the result.
- `grade_from_score` uses A = 0–13, B = 14–27, C = 28–100, and returns `None` for a missing score. Risk labels use closure first, then pre-permit, then missing score, then High (28+), Elevated (14–27), Watch (0–13 with at least three critical citations), and Low (0–13 with fewer than three critical citations). The Watch branch is explicitly handled even though the generated point rules produced no Watch cases.
- Resulting risk labels: Low 19,322; Elevated 7,224; High 2,278; Pre-permit 1,887; Closed 1,021; Unscored 7.
- The hand trace in the notebook takes a 10-point visit with three critical citations through the nested branch to `Watch`. A scope example shows local names, outer names, `NameError` outside a function, and `UnboundLocalError` when a global is reassigned without `global`. The name scan uses character and word iteration, indexed `range()`, plus a terminating `while` loop with meaningful `continue` and `break`.
- The reusable counting helper is checked against `Counter` with an `assert`, so the refactor is shown to preserve the result.

## AI assistance

AI assistance was used to help implement and review the code and draft this README. The code was run against the included files; the submitting student should review it and be able to explain each rule and data structure.
