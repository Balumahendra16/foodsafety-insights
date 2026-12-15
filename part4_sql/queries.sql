-- Q01 | Clean table row counts
SELECT 'establishments' AS table_name, COUNT(*) AS row_count FROM establishments
UNION ALL SELECT 'inspections', COUNT(*) FROM inspections
UNION ALL SELECT 'violations', COUNT(*) FROM violations
UNION ALL SELECT 'violation_codes', COUNT(*) FROM violation_codes;

-- Q02 | Worst initial visits
SELECT i.inspection_id, e.name AS establishment, e.borough, i.inspection_date,
       i.score AS inspection_score, i.grade
FROM inspections AS i
JOIN establishments AS e ON e.est_id = i.est_id
WHERE i.inspection_type = 'Cycle / Initial' AND i.score IS NOT NULL
ORDER BY i.score DESC, i.inspection_date DESC
LIMIT 10;

-- Q03 | Distinct grade labels by visit type
SELECT DISTINCT inspection_type, grade AS reported_grade
FROM inspections
ORDER BY inspection_type, reported_grade;

-- Q04 | Ten most-cited codes with lookup attributes
SELECT v.violation_code, c.category, c.is_critical AS critical_flag,
       COUNT(*) AS citation_count
FROM violations AS v
JOIN violation_codes AS c ON c.violation_code = v.violation_code
GROUP BY v.violation_code, c.category, c.is_critical
ORDER BY citation_count DESC, v.violation_code
LIMIT 10;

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

-- Q07 | Seasonality by month
SELECT i.inspection_month AS month_number, COUNT(*) AS initial_visits,
       ROUND(AVG(i.score), 2) AS mean_score,
       ROUND(100.0 * SUM(CASE WHEN i.score >= 14 THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_score_14_plus
FROM inspections AS i
WHERE i.inspection_type = 'Cycle / Initial' AND i.score IS NOT NULL
GROUP BY i.inspection_month
ORDER BY i.inspection_month;

-- Q08 | Critical and non-critical citations by category
SELECT c.category,
       SUM(CASE WHEN c.is_critical = 1 AND v.critical_known = 1 THEN 1 ELSE 0 END) AS critical_citations,
       SUM(CASE WHEN c.is_critical = 0 AND v.critical_known = 1 THEN 1 ELSE 0 END) AS noncritical_citations,
       SUM(CASE WHEN v.critical_known = 0 THEN 1 ELSE 0 END) AS unknown_criticality
FROM violations AS v
JOIN violation_codes AS c ON c.violation_code = v.violation_code
GROUP BY c.category
ORDER BY critical_citations + noncritical_citations DESC;

-- Q09 | Four-table citation detail (INNER JOIN is correct because each output row requires all four records)
SELECT i.inspection_id, e.name AS establishment, e.borough, i.inspection_date,
       v.violation_code, c.description, c.category, c.is_critical
FROM inspections AS i
INNER JOIN establishments AS e ON e.est_id = i.est_id
INNER JOIN violations AS v ON v.inspection_id = i.inspection_id
INNER JOIN violation_codes AS c ON c.violation_code = v.violation_code
ORDER BY i.inspection_date DESC, i.inspection_id, v.violation_id
LIMIT 12;

-- Q10 | Establishments never inspected (LEFT anti-join retains register rows without a match)
SELECT e.est_id, e.name AS establishment, e.borough
FROM establishments AS e
LEFT JOIN inspections AS i ON i.est_id = e.est_id
WHERE i.inspection_id IS NULL
ORDER BY e.est_id;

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
