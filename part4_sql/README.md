# Part 4 — SQL and the commissioner briefing

## Run

Python's standard `sqlite3` is used; install Pandas for CSV loading and cross-checks:

```powershell
python -m pip install -r requirements.txt
python analysis.py
```

Run from this folder. `analysis.ipynb` performs the same steps. The verified engine was SQLite 3.55.0. `schema.sql` drops and recreates the four tables; `analysis.py` enables foreign keys, loads the local CSVs, executes each query in `queries.sql`, prints every query result, and compares selected SQL values with Pandas. No external database or service is needed.

## Cleaned data and schema decisions

The source is the project-supplied synthetic dataset. The committed data tables were prepared from the raw CSVs using the documented rules: normalize canonical borough/cuisine labels, parse dates, remove placeholders, duplicate visits and orphan references, reconcile score when all point values are known, and retain unknown violation codes as `UNK`. There are 7,600 establishments, 31,739 inspections, 101,701 violations, and 27 lookup rows (26 source codes plus `UNK`). Ten inspection scores remain null because the point total cannot be established for a visit with an unknown code and untrusted recorded score.

The schema uses integer primary keys for establishments, visits, and citations, plus a text code primary key for the lookup. Foreign keys connect visits to establishments and citations to both visits and codes. `UNK` keeps unknown source citations valid without inventing criticality or points; `critical_known` distinguishes unknown criticality from non-critical. CHECK constraints validate canonical boroughs, date parts, bands, nonnegative counts/points, score limits, booleans, and ZIP length. Indexes are present on each foreign key. Dates are stored as ISO text plus integer year/month columns, avoiding date-function dependence.

## Joins and query design

- Q09 uses `INNER JOIN` across all four tables because each detail row needs a visit, register entry, citation, and code definition.
- Q10 uses a `LEFT JOIN` anti-join because the purpose is to retain every establishment and select rows with no matching inspection.
- Q11 uses `RIGHT JOIN` so every establishment remains in the result; the 2025/type predicates are in `ON`, preserving unmatched register rows. SQLite 3.39+ is required for this spelling.
- Q12 shows join fan-out: each visit repeats once per citation, so `COUNT(*)` counts joined citation rows rather than visits. `COUNT(DISTINCT inspection_id)` fixes the visit count.
- Q13–Q14 use CTEs to name repeat-offender steps; Q14 chains history, closure, and watch-list CTEs.
- Q15 applies `ROW_NUMBER()` per borough and filters in the outer query because window results are not available to the same SELECT's `WHERE`; five visits minimum reduces one-off noise.
- Q16 compares `RANK` (leaves gaps after ties) with `DENSE_RANK` (does not); Q17 uses `NTILE(4)`; Q18 specifies a `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` running frame; Q19 uses `LAG` for the prior visit score.
- Q05 and Q07 use `100.0 *` for percentages so integer division cannot truncate fractional percentages.

## Cross-checks

| Measure | Pandas | SQLite | Match |
|---|---:|---:|---|
| Cycle / Initial visit rows | 21,288 | 21,288 | Yes |
| Mean Cycle / Initial score | 13.387988 | 13.387988 | Yes |
| Establishments with 2+ C-level initial visits | 513 | 513 | Yes |

## SQLite and MySQL notes

| Feature | SQLite used and verified | MySQL 8 equivalent / status |
|---|---|---|
| Date handling | ISO text plus integer year/month; no engine-specific date functions | Same stored fields; no date-function translation needed. |
| Percentages | `100.0 * numerator / denominator` preserves fractional values | Same expression; avoids integer division. |
| RIGHT JOIN | Supported by verified SQLite 3.55.0 (requires 3.39+) | Supported by MySQL 8; equivalent swapped `LEFT JOIN` is possible. |
| Foreign keys | `PRAGMA foreign_keys=ON` enabled before loading; `foreign_key_check` empty | Use InnoDB; foreign-key enforcement is on by default. |
| CTEs and windows | Verified SQLite 3.55.0; minimum SQLite 3.25+ | MySQL 8 supports the used CTE and window constructs. |
| Reserved words and grouping | `inspection_year`, `inspection_month`; every selected non-aggregate is grouped | Same identifiers/grouping are intended to satisfy MySQL strict mode. |

Only SQLite was executed. MySQL portability was reviewed from the SQL constructs but was not run against a MySQL server.

## Transparent priority rule

Q20 ranks all establishments by the average of their latest two scoreable `Cycle / Initial` visits, plus 10 points if the establishment has ever had a recorded closure. It returns the top 20 with rank, recent-visit count, component values, and total priority score. The closure bonus is an explicit judgement choice, and this rule is not the back-tested Part 3 score; it should be used as a review queue, not an automatic enforcement decision. Establishments with no initial history receive a zero baseline before any closure bonus, which is a limitation of this simple rule.

## Commissioner briefing

1. **Overall:** The cleaned database contains 31,739 visits; 21,288 are cycle-initial, with a mean score of 13.39 across scoreable visits. Lower is safer, and source grades are not a substitute for the point score because high initial scores can remain Pending.
2. **Where risk concentrates:** In cuisines with at least 100 initial visits, Seafood averages 18.40 (n=613), Sushi/Raw Bar 17.64 (n=545), and Fried Chicken 17.21 (n=1,022). These are screening signals from fictional data; do not turn them into cuisine-based enforcement rules.
3. **Season:** June–August averages 15.28 versus 12.71 in the other months. Pest and temperature citations rise by 0.142 and 0.137 per visit in summer; review seasonal refrigeration and pest-prevention support.
4. **Useful predictor:** Prior initial history has a moderate relationship with current score; the 2025 holdout shows own mean history captures 39.3% of C visits in the top 20%, versus 21.3% with seeded random selection. Counts of citations correlate strongly with score partly because they define it.
5. **Action:** Use the Q20 list as a transparent human-reviewed queue: latest two initial scores plus a stated closure bonus. Validate the 10-point bonus with operational policy before using it for resource allocation.
6. **Follow-up gap:** Of 7,999 initial visits at 14+ with a full 60-day window, 7,153 were revisited in time and 5,341 of those reached A band. Review the 846 without a qualifying 60-day reinspection, while accounting for coverage and censoring.
7. **What we are not saying:** The highest cuisine means are not a claim about actual businesses, and borough or cuisine averages do not identify unsafe owners. Small-sample cells and differences in business mix change rankings.
8. **Limitation:** This is synthetic data over four years; some codes have unknown points, and recorded history and follow-up are incomplete. The queries show a repeatable analytical workflow, not a causal or real-world risk model.

## AI assistance

AI assistance was used to help implement and review the SQL/Python workflow and draft this README. The SQL outputs were generated from the included cleaned tables; the submitting student should review and be able to explain the schema, each query, and the stated dialect limits.

## Query text and output

The complete SQL text and actual SQLite output for each query follow. Query outputs below are generated by the included `analysis.py` run against `data/`.

### Q01 | Clean table row counts

```sql
-- Q01 | Clean table row counts
SELECT 'establishments' AS table_name, COUNT(*) AS row_count FROM establishments
UNION ALL SELECT 'inspections', COUNT(*) FROM inspections
UNION ALL SELECT 'violations', COUNT(*) FROM violations
UNION ALL SELECT 'violation_codes', COUNT(*) FROM violation_codes;
```
**SQLite output:**

| table_name | row_count |
| --- | --- |
| establishments | 7600 |
| inspections | 31739 |
| violations | 101701 |
| violation_codes | 27 |

### Q02 | Worst initial visits

```sql
-- Q02 | Worst initial visits
SELECT i.inspection_id, e.name AS establishment, e.borough, i.inspection_date,
       i.score AS inspection_score, i.grade
FROM inspections AS i
JOIN establishments AS e ON e.est_id = i.est_id
WHERE i.inspection_type = 'Cycle / Initial' AND i.score IS NOT NULL
ORDER BY i.score DESC, i.inspection_date DESC
LIMIT 10;
```
**SQLite output:**

| inspection_id | establishment | borough | inspection_date | inspection_score | grade |
| --- | --- | --- | --- | --- | --- |
| 4012356 | Sunny Basil Cafe | Southgate | 2023-07-23 | 76 | Pending |
| 4021945 | Salt Fork | Northfield | 2024-09-28 | 73 | Pending |
| 4011723 | Smoky Cellar | Harbor Heights | 2023-06-22 | 73 | Pending |
| 4003856 | Cedar Ladle Eatery | Southgate | 2022-06-03 | 73 | Pending |
| 4013585 | Urban Terrace Bistro | Northfield | 2023-09-12 | 72 | Pending |
| 4011495 | Humble Pantry Kitchen | Southgate | 2023-06-11 | 72 | Pending |
| 4030297 | Gentle Heron & Co | Old Quarter | 2025-10-14 | 71 | Pending |
| 4022130 | Urban Anchor Bistro | Old Quarter | 2024-10-07 | 71 | Pending |
| 4014052 | Hidden Acorn Bistro | Southgate | 2023-09-30 | 71 | Pending |
| 4012249 | Coral Corner Bistro | Harbor Heights | 2023-07-18 | 71 | Pending |

### Q03 | Distinct grade labels by visit type

```sql
-- Q03 | Distinct grade labels by visit type
SELECT DISTINCT inspection_type, grade AS reported_grade
FROM inspections
ORDER BY inspection_type, reported_grade;
```
**SQLite output:**

| inspection_type | reported_grade |
| --- | --- |
| Cycle / Initial | A |
| Cycle / Initial | Pending |
| Cycle / Re-inspection | A |
| Cycle / Re-inspection | B |
| Cycle / Re-inspection | C |
| Pre-permit / Initial | N |

### Q04 | Ten most-cited codes with lookup attributes

```sql
-- Q04 | Ten most-cited codes with lookup attributes
SELECT v.violation_code, c.category, c.is_critical AS critical_flag,
       COUNT(*) AS citation_count
FROM violations AS v
JOIN violation_codes AS c ON c.violation_code = v.violation_code
GROUP BY v.violation_code, c.category, c.is_critical
ORDER BY citation_count DESC, v.violation_code
LIMIT 10;
```
**SQLite output:**

| violation_code | category | critical_flag | citation_count |
| --- | --- | --- | --- |
| T01 | Temperature control | 1 | 7715 |
| M01 | Facility and maintenance | 0 | 7320 |
| C02 | Cross-contamination | 1 | 5833 |
| H03 | Personal hygiene | 0 | 5025 |
| M05 | Facility and maintenance | 0 | 4962 |
| H01 | Personal hygiene | 1 | 4907 |
| M04 | Facility and maintenance | 0 | 4535 |
| P03 | Pests | 0 | 4384 |
| T02 | Temperature control | 1 | 4252 |
| C01 | Cross-contamination | 1 | 4130 |

### Q05 | Cuisine score and C-band share (only cuisines with at least 100 initial visits)

```sql
-- Q05 | Cuisine score and C-band share (only cuisines with at least 100 initial visits)
SELECT e.cuisine, COUNT(*) AS initial_visits,
       ROUND(AVG(i.score), 2) AS mean_score,
       ROUND(100.0 * SUM(CASE WHEN i.score >= 28 THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_C_band
FROM inspections AS i
JOIN establishments AS e ON e.est_id = i.est_id
WHERE i.inspection_type = 'Cycle / Initial' AND i.score IS NOT NULL
GROUP BY e.cuisine
HAVING COUNT(*) >= 100
ORDER BY mean_score DESC, initial_visits DESC;
```
**SQLite output:**

| cuisine | initial_visits | mean_score | pct_C_band |
| --- | --- | --- | --- |
| Seafood | 613 | 18.4 | 23.98 |
| Sushi/Raw Bar | 545 | 17.64 | 22.2 |
| Fried Chicken | 1022 | 17.21 | 19.67 |
| Unknown | 143 | 16.85 | 21.68 |
| Barbecue | 247 | 16.33 | 20.24 |
| Eastern European | 163 | 15.56 | 16.56 |
| Peruvian | 107 | 15.16 | 14.02 |
| Caribbean | 347 | 14.58 | 16.14 |
| Sandwiches/Deli | 1494 | 14.55 | 14.73 |
| Soul Food | 270 | 14.34 | 13.33 |
| Mediterranean | 444 | 14.05 | 13.96 |
| Pizza | 1676 | 13.68 | 12.53 |
| Vietnamese | 252 | 13.47 | 9.92 |
| Greek | 264 | 13.44 | 10.61 |
| Spanish | 178 | 13.44 | 8.43 |
| Thai | 526 | 13.42 | 12.36 |
| Mexican | 1006 | 13.32 | 11.83 |
| Ethiopian | 105 | 13.3 | 10.48 |
| American | 2296 | 13.29 | 11.93 |
| Chinese | 1547 | 13.27 | 12.54 |
| Japanese | 453 | 13.22 | 12.8 |
| Italian | 640 | 13.12 | 10.78 |
| French | 161 | 13.01 | 11.18 |
| Burgers | 1037 | 12.93 | 10.99 |
| Korean | 375 | 12.66 | 12.53 |
| Latin American | 469 | 12.59 | 10.87 |
| Middle Eastern | 485 | 12.42 | 9.07 |
| Indian | 493 | 12.18 | 9.13 |
| Bagels/Breakfast | 460 | 11.92 | 9.78 |
| Vegetarian/Healthy | 278 | 11.71 | 11.15 |
| Ice Cream/Dessert | 366 | 11.23 | 9.29 |
| Bakery | 767 | 10.38 | 7.69 |
| Juice/Smoothies | 503 | 10.19 | 6.36 |
| Coffee/Tea | 1455 | 9.63 | 5.22 |

### Q06 | Score bands by named borough

```sql
-- Q06 | Score bands by named borough
SELECT e.borough,
       SUM(CASE WHEN i.score BETWEEN 0 AND 13 THEN 1 ELSE 0 END) AS A_band,
       SUM(CASE WHEN i.score BETWEEN 14 AND 27 THEN 1 ELSE 0 END) AS B_band,
       SUM(CASE WHEN i.score >= 28 THEN 1 ELSE 0 END) AS C_band,
       COUNT(i.score) AS scored_initial_visits
FROM inspections AS i
JOIN establishments AS e ON e.est_id = i.est_id
WHERE i.inspection_type = 'Cycle / Initial' AND i.score IS NOT NULL
GROUP BY e.borough
ORDER BY e.borough;
```
**SQLite output:**

| borough | A_band | B_band | C_band | scored_initial_visits |
| --- | --- | --- | --- | --- |
| Harbor Heights | 3081 | 1367 | 652 | 5100 |
| Northfield | 2817 | 1258 | 567 | 4642 |
| Old Quarter | 2366 | 952 | 415 | 3733 |
| Southgate | 2610 | 1227 | 556 | 4393 |
| Unknown | 100 | 43 | 25 | 168 |
| Westbrook | 2032 | 785 | 426 | 3243 |

### Q07 | Seasonality by month

```sql
-- Q07 | Seasonality by month
SELECT i.inspection_month AS month_number, COUNT(*) AS initial_visits,
       ROUND(AVG(i.score), 2) AS mean_score,
       ROUND(100.0 * SUM(CASE WHEN i.score >= 14 THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_score_14_plus
FROM inspections AS i
WHERE i.inspection_type = 'Cycle / Initial' AND i.score IS NOT NULL
GROUP BY i.inspection_month
ORDER BY i.inspection_month;
```
**SQLite output:**

| month_number | initial_visits | mean_score | pct_score_14_plus |
| --- | --- | --- | --- |
| 1 | 1545 | 12.39 | 35.4 |
| 2 | 1563 | 12.1 | 35.38 |
| 3 | 1802 | 12.3 | 35.29 |
| 4 | 1709 | 12.44 | 36.04 |
| 5 | 1768 | 12.38 | 35.75 |
| 6 | 1779 | 15.31 | 44.13 |
| 7 | 1946 | 15.22 | 43.53 |
| 8 | 1925 | 15.31 | 45.71 |
| 9 | 2035 | 14.97 | 44.42 |
| 10 | 1979 | 12.69 | 36.48 |
| 11 | 1814 | 12 | 34.67 |
| 12 | 1414 | 12.62 | 36.92 |

### Q08 | Critical and non-critical citations by category

```sql
-- Q08 | Critical and non-critical citations by category
SELECT c.category,
       SUM(CASE WHEN c.is_critical = 1 AND v.critical_known = 1 THEN 1 ELSE 0 END) AS critical_citations,
       SUM(CASE WHEN c.is_critical = 0 AND v.critical_known = 1 THEN 1 ELSE 0 END) AS noncritical_citations,
       SUM(CASE WHEN v.critical_known = 0 THEN 1 ELSE 0 END) AS unknown_criticality
FROM violations AS v
JOIN violation_codes AS c ON c.violation_code = v.violation_code
GROUP BY c.category
ORDER BY critical_citations + noncritical_citations DESC;
```
**SQLite output:**

| category | critical_citations | noncritical_citations | unknown_criticality |
| --- | --- | --- | --- |
| Facility and maintenance | 1698 | 20840 | 0 |
| Temperature control | 14196 | 3065 | 0 |
| Personal hygiene | 8979 | 5025 | 0 |
| Cross-contamination | 9963 | 4001 | 0 |
| Pests | 7493 | 4384 | 0 |
| Food source and labelling | 4415 | 7189 | 0 |
| Documentation | 0 | 8575 | 0 |
| Chemicals | 1629 | 0 | 0 |
| Unknown | 0 | 0 | 249 |

### Q09 | Four-table citation detail (INNER JOIN is correct because each output row requires all four records)

```sql
-- Q09 | Four-table citation detail (INNER JOIN is correct because each output row requires all four records)
SELECT i.inspection_id, e.name AS establishment, e.borough, i.inspection_date,
       v.violation_code, c.description, c.category, c.is_critical
FROM inspections AS i
INNER JOIN establishments AS e ON e.est_id = i.est_id
INNER JOIN violations AS v ON v.inspection_id = i.inspection_id
INNER JOIN violation_codes AS c ON c.violation_code = v.violation_code
ORDER BY i.inspection_date DESC, i.inspection_id, v.violation_id
LIMIT 12;
```
**SQLite output:**

| inspection_id | establishment | borough | inspection_date | violation_code | description | category | is_critical |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4031737 | Sleepy Ridge Cafe | Old Quarter | 2025-12-31 | D01 | Permit or grade card not posted | Documentation | 0 |
| 4031737 | Sleepy Ridge Cafe | Old Quarter | 2025-12-31 | T01 | Cold food held above safe temperature | Temperature control | 1 |
| 4031737 | Sleepy Ridge Cafe | Old Quarter | 2025-12-31 | C03 | Cutting boards or utensils not clean | Cross-contamination | 0 |
| 4031739 | Gentle Fork & Co | Harbor Heights | 2025-12-31 | T04 | Thermometer missing or not calibrated | Temperature control | 0 |
| 4031739 | Gentle Fork & Co | Harbor Heights | 2025-12-31 | F04 | Date marking absent on prepared food | Food source and labelling | 0 |
| 4031741 | PrimeWrap | Southgate | 2025-12-31 | P02 | Evidence of cockroaches or flies | Pests | 1 |
| 4031741 | PrimeWrap | Southgate | 2025-12-31 | T02 | Hot food held below safe temperature | Temperature control | 1 |
| 4031741 | PrimeWrap | Southgate | 2025-12-31 | C03 | Cutting boards or utensils not clean | Cross-contamination | 0 |
| 4031742 | Evening Crown | Westbrook | 2025-12-31 | H03 | Hair restraint or clean outer garments lacking | Personal hygiene | 0 |
| 4031743 | Misty Garden | Southgate | 2025-12-31 | H01 | Hand-wash station lacks soap or towels | Personal hygiene | 1 |
| 4031744 | Copper Cellar | Southgate | 2025-12-31 | P03 | Pest entry points not sealed | Pests | 0 |
| 4031744 | Copper Cellar | Southgate | 2025-12-31 | C01 | Raw and ready-to-eat food stored together | Cross-contamination | 1 |

### Q10 | Establishments never inspected (LEFT anti-join retains register rows without a match)

```sql
-- Q10 | Establishments never inspected (LEFT anti-join retains register rows without a match)
SELECT e.est_id, e.name AS establishment, e.borough
FROM establishments AS e
LEFT JOIN inspections AS i ON i.est_id = e.est_id
WHERE i.inspection_id IS NULL
ORDER BY e.est_id;
```
**SQLite output:**

| est_id | establishment | borough |
| --- | --- | --- |
| 18824282 | Old Cinder & Co | Northfield |
| 81710051 | Twin Ridge Bistro | Southgate |
| 98176959 | Cozy Acorn Cafe | Northfield |

### Q11 | Establishments with no 2025 initial visit (RIGHT JOIN keeps every establishment)

```sql
-- Q11 | Establishments with no 2025 initial visit (RIGHT JOIN keeps every establishment)
-- The year/type conditions belong in ON so unmatched register rows remain visible.
SELECT e.est_id, e.name AS establishment, e.borough
FROM inspections AS i
RIGHT JOIN establishments AS e
  ON i.est_id = e.est_id
 AND i.inspection_year = 2025
 AND i.inspection_type = 'Cycle / Initial'
WHERE i.inspection_id IS NULL
ORDER BY e.est_id
LIMIT 10;
```
**SQLite output:**

| est_id | establishment | borough |
| --- | --- | --- |
| 10036941 | Merry Orchard & Co | Northfield |
| 10073388 | Merry Lantern | Harbor Heights |
| 10088105 | Humble Window Kitchen | Westbrook |
| 10088326 | Ivory Stove | Northfield |
| 10147867 | Willow Hearth | Harbor Heights |
| 10171740 | Grand Olive | Harbor Heights |
| 10198931 | Gentle Fig | Harbor Heights |
| 10280219 | Proper Basil | Southgate |
| 10280318 | Fresh Pantry Bistro | Old Quarter |
| 10321834 | BoldBites | Harbor Heights |

### Q12 | Fan-out example: joined citation rows inflate COUNT(*); COUNT(DISTINCT) fixes visit counts

```sql
-- Q12 | Fan-out example: joined citation rows inflate COUNT(*); COUNT(DISTINCT) fixes visit counts
SELECT e.borough, COUNT(*) AS joined_rows_not_visits,
       COUNT(DISTINCT i.inspection_id) AS distinct_initial_visits,
       COUNT(v.violation_id) AS citation_rows
FROM inspections AS i
JOIN establishments AS e ON e.est_id = i.est_id
LEFT JOIN violations AS v ON v.inspection_id = i.inspection_id
WHERE i.inspection_type = 'Cycle / Initial'
GROUP BY e.borough
ORDER BY e.borough;
```
**SQLite output:**

| borough | joined_rows_not_visits | distinct_initial_visits | citation_rows |
| --- | --- | --- | --- |
| Harbor Heights | 18353 | 5104 | 17679 |
| Northfield | 16421 | 4643 | 15802 |
| Old Quarter | 12733 | 3733 | 12226 |
| Southgate | 15832 | 4394 | 15288 |
| Unknown | 629 | 168 | 614 |
| Westbrook | 11408 | 3246 | 10934 |

### Q13 | Repeat offenders by borough: two or more C-level initial visits

```sql
-- Q13 | Repeat offenders by borough: two or more C-level initial visits
WITH repeat_establishments AS (
    SELECT e.est_id, e.borough,
           SUM(CASE WHEN i.score >= 28 THEN 1 ELSE 0 END) AS C_level_initials
    FROM establishments AS e
    JOIN inspections AS i ON i.est_id = e.est_id
    WHERE i.inspection_type = 'Cycle / Initial' AND i.score IS NOT NULL
    GROUP BY e.est_id, e.borough
    HAVING SUM(CASE WHEN i.score >= 28 THEN 1 ELSE 0 END) >= 2
)
SELECT borough, COUNT(*) AS repeat_offender_establishments
FROM repeat_establishments
GROUP BY borough
ORDER BY borough;
```
**SQLite output:**

| borough | repeat_offender_establishments |
| --- | --- |
| Harbor Heights | 126 |
| Northfield | 103 |
| Old Quarter | 77 |
| Southgate | 112 |
| Unknown | 6 |
| Westbrook | 89 |

### Q14 | Chained CTE watch list: repeated C-level visits plus a prior closure

```sql
-- Q14 | Chained CTE watch list: repeated C-level visits plus a prior closure
WITH c_level_history AS (
    SELECT est_id, COUNT(*) AS C_level_initials
    FROM inspections
    WHERE inspection_type = 'Cycle / Initial' AND score >= 28
    GROUP BY est_id
),
closures AS (
    SELECT DISTINCT est_id FROM inspections WHERE action = 'Closed by DOH'
),
watch_list AS (
    SELECT e.est_id, e.name, e.borough, h.C_level_initials,
           CASE WHEN cl.est_id IS NULL THEN 0 ELSE 1 END AS ever_closed
    FROM c_level_history AS h
    JOIN establishments AS e ON e.est_id = h.est_id
    LEFT JOIN closures AS cl ON cl.est_id = e.est_id
    WHERE h.C_level_initials >= 2
)
SELECT borough, COUNT(*) AS watch_list_count,
       SUM(CASE WHEN ever_closed = 1 THEN 1 ELSE 0 END) AS previously_closed
FROM watch_list
GROUP BY borough
ORDER BY borough;
```
**SQLite output:**

| borough | watch_list_count | previously_closed |
| --- | --- | --- |
| Harbor Heights | 126 | 73 |
| Northfield | 103 | 69 |
| Old Quarter | 77 | 52 |
| Southgate | 112 | 65 |
| Unknown | 6 | 4 |
| Westbrook | 89 | 55 |

### Q15 | Worst establishments within each borough; row_number filter is in the outer query

```sql
-- Q15 | Worst establishments within each borough; row_number filter is in the outer query
WITH establishment_means AS (
    SELECT e.est_id, e.name, e.borough, COUNT(i.score) AS visit_count, AVG(i.score) AS mean_score
    FROM establishments AS e
    JOIN inspections AS i ON i.est_id = e.est_id
    WHERE i.inspection_type = 'Cycle / Initial' AND i.score IS NOT NULL
    GROUP BY e.est_id, e.name, e.borough
    HAVING COUNT(i.score) >= 5
),
ranked AS (
    SELECT establishment_means.*,
           ROW_NUMBER() OVER (PARTITION BY borough ORDER BY mean_score DESC, est_id) AS borough_row
    FROM establishment_means
)
SELECT borough, est_id, name, visit_count, ROUND(mean_score,2) AS mean_score, borough_row
FROM ranked
WHERE borough_row <= 3
ORDER BY borough, borough_row;
```
**SQLite output:**

| borough | est_id | name | visit_count | mean_score | borough_row |
| --- | --- | --- | --- | --- | --- |
| Harbor Heights | 57382849 | Zesty Pantry Eatery | 5 | 39.6 | 1 |
| Harbor Heights | 62079381 | Zesty Cinder | 5 | 26.6 | 2 |
| Harbor Heights | 43019476 | Sweet Garden | 5 | 26.2 | 3 |
| Northfield | 36260027 | Smoky Key | 5 | 21.4 | 1 |
| Northfield | 92824817 | Zesty Lemon Bistro | 5 | 21.2 | 2 |
| Northfield | 49899143 | Twin Skillet | 5 | 20.6 | 3 |
| Old Quarter | 53477185 | Plain Griddle | 5 | 26.6 | 1 |
| Old Quarter | 13359365 | Jade Terrace Cafe | 5 | 25.4 | 2 |
| Old Quarter | 31817258 | Fair Corner House | 5 | 13.6 | 3 |
| Southgate | 13576036 | Wandering Bridge Cafe | 5 | 34 | 1 |
| Southgate | 33195867 | Red Orchard | 5 | 32.4 | 2 |
| Southgate | 61160964 | Noble Bison Bistro | 5 | 31.8 | 3 |
| Westbrook | 56153042 | Crimson Cart & Co | 5 | 39.4 | 1 |
| Westbrook | 34997697 | Wild Harbor Bistro | 5 | 29.4 | 2 |
| Westbrook | 56782230 | PrimeGrill | 5 | 29.2 | 3 |

### Q16 | RANK and DENSE_RANK show how tied cuisine means are treated

```sql
-- Q16 | RANK and DENSE_RANK show how tied cuisine means are treated
SELECT cuisine, visit_count, ROUND(mean_score,2) AS mean_score,
       RANK() OVER (ORDER BY mean_score DESC) AS rank_with_gaps,
       DENSE_RANK() OVER (ORDER BY mean_score DESC) AS dense_rank_no_gaps
FROM (
    SELECT e.cuisine, COUNT(i.score) AS visit_count, AVG(i.score) AS mean_score
    FROM establishments AS e
    JOIN inspections AS i ON i.est_id = e.est_id
    WHERE i.inspection_type = 'Cycle / Initial' AND i.score IS NOT NULL
    GROUP BY e.cuisine
    HAVING COUNT(i.score) >= 100
) AS cuisine_means
ORDER BY mean_score DESC, cuisine
LIMIT 15;
```
**SQLite output:**

| cuisine | visit_count | mean_score | rank_with_gaps | dense_rank_no_gaps |
| --- | --- | --- | --- | --- |
| Seafood | 613 | 18.4 | 1 | 1 |
| Sushi/Raw Bar | 545 | 17.64 | 2 | 2 |
| Fried Chicken | 1022 | 17.21 | 3 | 3 |
| Unknown | 143 | 16.85 | 4 | 4 |
| Barbecue | 247 | 16.33 | 5 | 5 |
| Eastern European | 163 | 15.56 | 6 | 6 |
| Peruvian | 107 | 15.16 | 7 | 7 |
| Caribbean | 347 | 14.58 | 8 | 8 |
| Sandwiches/Deli | 1494 | 14.55 | 9 | 9 |
| Soul Food | 270 | 14.34 | 10 | 10 |
| Mediterranean | 444 | 14.05 | 11 | 11 |
| Pizza | 1676 | 13.68 | 12 | 12 |
| Vietnamese | 252 | 13.47 | 13 | 13 |
| Greek | 264 | 13.44 | 15 | 15 |
| Spanish | 178 | 13.44 | 14 | 14 |

### Q17 | NTILE quartiles across establishments by average initial score

```sql
-- Q17 | NTILE quartiles across establishments by average initial score
WITH establishment_means AS (
    SELECT e.est_id, e.borough, AVG(i.score) AS mean_score, COUNT(i.score) AS visit_count
    FROM establishments AS e
    JOIN inspections AS i ON i.est_id = e.est_id
    WHERE i.inspection_type = 'Cycle / Initial' AND i.score IS NOT NULL
    GROUP BY e.est_id, e.borough
),
quartiles AS (
    SELECT establishment_means.*,
           NTILE(4) OVER (ORDER BY mean_score DESC, est_id) AS risk_quartile
    FROM establishment_means
)
SELECT risk_quartile, COUNT(*) AS establishments,
       ROUND(AVG(mean_score),2) AS avg_establishment_score
FROM quartiles
GROUP BY risk_quartile
ORDER BY risk_quartile;
```
**SQLite output:**

| risk_quartile | establishments | avg_establishment_score |
| --- | --- | --- |
| 1 | 1893 | 25.73 |
| 2 | 1893 | 13.87 |
| 3 | 1893 | 8.61 |
| 4 | 1892 | 3.45 |

### Q18 | Running monthly initial-visit total with an explicit ROWS frame

```sql
-- Q18 | Running monthly initial-visit total with an explicit ROWS frame
WITH month_counts AS (
    SELECT inspection_year, inspection_month, COUNT(*) AS initial_visits
    FROM inspections
    WHERE inspection_type = 'Cycle / Initial'
    GROUP BY inspection_year, inspection_month
)
SELECT inspection_year, inspection_month, initial_visits,
       SUM(initial_visits) OVER (
           ORDER BY inspection_year, inspection_month
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS running_total
FROM month_counts
ORDER BY inspection_year, inspection_month;
```
**SQLite output:**

| inspection_year | inspection_month | initial_visits | running_total |
| --- | --- | --- | --- |
| 2022 | 1 | 484 | 484 |
| 2022 | 2 | 497 | 981 |
| 2022 | 3 | 600 | 1581 |
| 2022 | 4 | 603 | 2184 |
| 2022 | 5 | 563 | 2747 |
| 2022 | 6 | 540 | 3287 |
| 2022 | 7 | 639 | 3926 |
| 2022 | 8 | 565 | 4491 |
| 2022 | 9 | 595 | 5086 |
| 2022 | 10 | 589 | 5675 |
| 2022 | 11 | 570 | 6245 |
| 2022 | 12 | 132 | 6377 |
| 2023 | 1 | 147 | 6524 |
| 2023 | 2 | 184 | 6708 |
| 2023 | 3 | 258 | 6966 |
| 2023 | 4 | 278 | 7244 |
| 2023 | 5 | 327 | 7571 |
| 2023 | 6 | 393 | 7964 |
| 2023 | 7 | 417 | 8381 |
| 2023 | 8 | 457 | 8838 |
| 2023 | 9 | 518 | 9356 |
| 2023 | 10 | 496 | 9852 |
| 2023 | 11 | 442 | 10294 |
| 2023 | 12 | 458 | 10752 |
| 2024 | 1 | 463 | 11215 |
| 2024 | 2 | 438 | 11653 |
| 2024 | 3 | 447 | 12100 |
| 2024 | 4 | 389 | 12489 |
| 2024 | 5 | 394 | 12883 |
| 2024 | 6 | 420 | 13303 |
| 2024 | 7 | 414 | 13717 |
| 2024 | 8 | 428 | 14145 |
| 2024 | 9 | 446 | 14591 |
| 2024 | 10 | 447 | 15038 |
| 2024 | 11 | 427 | 15465 |
| 2024 | 12 | 416 | 15881 |
| 2025 | 1 | 451 | 16332 |
| 2025 | 2 | 444 | 16776 |
| 2025 | 3 | 498 | 17274 |
| 2025 | 4 | 439 | 17713 |
| 2025 | 5 | 485 | 18198 |
| 2025 | 6 | 426 | 18624 |
| 2025 | 7 | 477 | 19101 |
| 2025 | 8 | 476 | 19577 |
| 2025 | 9 | 476 | 20053 |
| 2025 | 10 | 449 | 20502 |
| 2025 | 11 | 377 | 20879 |
| 2025 | 12 | 409 | 21288 |

### Q19 | LAG score change from the previous visit at the same establishment

```sql
-- Q19 | LAG score change from the previous visit at the same establishment
WITH visit_changes AS (
    SELECT est_id, inspection_id, inspection_date, inspection_type, score,
           LAG(score) OVER (PARTITION BY est_id ORDER BY inspection_date, inspection_id) AS previous_visit_score
    FROM inspections
    WHERE score IS NOT NULL
)
SELECT est_id, inspection_id, inspection_date, inspection_type, previous_visit_score, score,
       score - previous_visit_score AS score_change
FROM visit_changes
WHERE previous_visit_score IS NOT NULL
ORDER BY inspection_date DESC, est_id
LIMIT 20;
```
**SQLite output:**

| est_id | inspection_id | inspection_date | inspection_type | previous_visit_score | score | score_change |
| --- | --- | --- | --- | --- | --- | --- |
| 15262311 | 4031737 | 2025-12-31 | Cycle / Re-inspection | 37 | 10 | -27 |
| 16345683 | 4031738 | 2025-12-31 | Cycle / Initial | 4 | 0 | -4 |
| 18286363 | 4031739 | 2025-12-31 | Cycle / Initial | 9 | 4 | -5 |
| 28379247 | 4031740 | 2025-12-31 | Cycle / Initial | 0 | 0 | 0 |
| 30050578 | 4031741 | 2025-12-31 | Cycle / Initial | 8 | 15 | 7 |
| 34794991 | 4031742 | 2025-12-31 | Cycle / Re-inspection | 18 | 2 | -16 |
| 35583721 | 4031743 | 2025-12-31 | Cycle / Initial | 6 | 5 | -1 |
| 48491207 | 4031744 | 2025-12-31 | Cycle / Re-inspection | 34 | 43 | 9 |
| 57262634 | 4031745 | 2025-12-31 | Cycle / Re-inspection | 17 | 14 | -3 |
| 78121363 | 4031746 | 2025-12-31 | Cycle / Re-inspection | 23 | 6 | -17 |
| 78918580 | 4031747 | 2025-12-31 | Cycle / Initial | 4 | 38 | 34 |
| 79471047 | 4031748 | 2025-12-31 | Cycle / Initial | 0 | 11 | 11 |
| 81205895 | 4031749 | 2025-12-31 | Cycle / Initial | 6 | 25 | 19 |
| 91151691 | 4031750 | 2025-12-31 | Cycle / Re-inspection | 30 | 33 | 3 |
| 10406532 | 4031715 | 2025-12-30 | Cycle / Initial | 0 | 2 | 2 |
| 13206160 | 4031716 | 2025-12-30 | Cycle / Initial | 12 | 12 | 0 |
| 22721187 | 4031717 | 2025-12-30 | Cycle / Initial | 25 | 37 | 12 |
| 25947492 | 4031718 | 2025-12-30 | Cycle / Initial | 10 | 18 | 8 |
| 36679599 | 4031719 | 2025-12-30 | Cycle / Initial | 5 | 6 | 1 |
| 40012657 | 4031720 | 2025-12-30 | Cycle / Re-inspection | 18 | 32 | 14 |

### Q20 | Transparent inspector priority list: mean of last two initial scores +10 for any past closure

```sql
-- Q20 | Transparent inspector priority list: mean of last two initial scores +10 for any past closure
WITH recent_initials AS (
    SELECT est_id, score,
           ROW_NUMBER() OVER (PARTITION BY est_id ORDER BY inspection_date DESC, inspection_id DESC) AS recency_rank
    FROM inspections
    WHERE inspection_type = 'Cycle / Initial' AND score IS NOT NULL
),
last_two AS (
    SELECT est_id, AVG(score) AS avg_last_two, COUNT(*) AS recent_visits_used
    FROM recent_initials
    WHERE recency_rank <= 2
    GROUP BY est_id
),
closures AS (
    SELECT DISTINCT est_id FROM inspections WHERE action = 'Closed by DOH'
),
priority_scores AS (
    SELECT e.est_id, e.name, e.borough,
           COALESCE(l.avg_last_two,0) AS avg_last_two,
           COALESCE(l.recent_visits_used,0) AS recent_visits_used,
           CASE WHEN c.est_id IS NULL THEN 0 ELSE 10 END AS closure_bonus,
           COALESCE(l.avg_last_two,0) + CASE WHEN c.est_id IS NULL THEN 0 ELSE 10 END AS priority_score
    FROM establishments AS e
    LEFT JOIN last_two AS l ON l.est_id = e.est_id
    LEFT JOIN closures AS c ON c.est_id = e.est_id
),
ranked_priority AS (
    SELECT priority_scores.*,
           RANK() OVER (ORDER BY priority_score DESC, avg_last_two DESC, est_id) AS priority_rank
    FROM priority_scores
)
SELECT priority_rank, est_id, name, borough, recent_visits_used,
       ROUND(avg_last_two,2) AS avg_last_two, closure_bonus, ROUND(priority_score,2) AS priority_score
FROM ranked_priority
WHERE priority_rank <= 20
ORDER BY priority_rank;
```
**SQLite output:**

| priority_rank | est_id | name | borough | recent_visits_used | avg_last_two | closure_bonus | priority_score |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 28278315 | Golden Owl | Old Quarter | 2 | 65.5 | 10 | 75.5 |
| 2 | 47829552 | Salt Fork | Northfield | 2 | 64.5 | 10 | 74.5 |
| 3 | 76085793 | Windy Meadow Bistro | Harbor Heights | 2 | 64.5 | 10 | 74.5 |
| 4 | 52085333 | Wandering Dune | Old Quarter | 2 | 64 | 10 | 74 |
| 5 | 79458918 | Coral Crown | Old Quarter | 2 | 64 | 10 | 74 |
| 6 | 62872507 | Morning Cellar Cafe | Northfield | 2 | 63.5 | 10 | 73.5 |
| 7 | 30287661 | Iron Plum Bistro | Harbor Heights | 2 | 63 | 10 | 73 |
| 8 | 36176679 | Zesty Key | Northfield | 1 | 63 | 10 | 73 |
| 9 | 14526350 | Sleepy Cart | Northfield | 1 | 61 | 10 | 71 |
| 10 | 57382849 | Zesty Pantry Eatery | Harbor Heights | 2 | 60.5 | 10 | 70.5 |
| 11 | 60297387 | Harvest Lark House | Southgate | 2 | 60.5 | 10 | 70.5 |
| 12 | 75774851 | Crimson Cellar Kitchen | Harbor Heights | 2 | 60 | 10 | 70 |
| 13 | 80402163 | Evening Acorn Eatery | Westbrook | 2 | 59 | 10 | 69 |
| 14 | 50443882 | Green Pearl House | Westbrook | 1 | 58 | 10 | 68 |
| 15 | 95302175 | Sweet Terrace | Westbrook | 2 | 57.5 | 10 | 67.5 |
| 16 | 49156973 | Humble Pepper House | Harbor Heights | 1 | 67 | 0 | 67 |
| 17 | 22780476 | VELVET OWL HOUSE | Westbrook | 2 | 56.5 | 10 | 66.5 |
| 18 | 36994763 | PureWrap | Northfield | 2 | 56.5 | 10 | 66.5 |
| 19 | 86302787 | Lantern Ridge | Harbor Heights | 2 | 65 | 0 | 65 |
| 20 | 20487394 | Sweet Basil | Harbor Heights | 2 | 54.5 | 10 | 64.5 |
