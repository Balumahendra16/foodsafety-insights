# Part 3 — Visualization, EDA, and business thinking

## Run

```powershell
python -m pip install -r requirements.txt
python analysis.py
```

Run from this folder. The standalone notebook uses only this folder's raw data, sets a fixed seed of 42, and saves eight titled PNGs in `charts/`. It also writes CSV tables for profile missingness, seasonality, small-sample comparisons, mix adjustment, correlations, the inspection funnel, and the back-test.

## Profile and cleaning

All records are synthetic, supplied by the project, and describe no real businesses. The script reads raw text safely, standardizes spellings and types, parses the six documented date formats, drops 1900 placeholders, exact and same-visit duplicates, and orphan keys, and joins code attributes. It reconciles scores from known violation points, retains unknown codes in an explicit bucket, and flags rather than “fixes” ZIP/borough conflicts. The merged cleaned visit table has 31,739 rows and 29 columns.

| Column / feature | Missing | Percent | Why it remains missing |
|---|---:|---:|---|
| Reconciled score | 10 | 0.03% | Unknown code points leave no defensible score. |
| Recorded score | 696 | 2.19% | Source score absent/untrusted; derived score is recorded separately. |
| Days since previous visit | 7,597 | 23.94% | No earlier visit exists for the establishment. |
| Previous initial score | 18,031 | 56.81% | First initial visit or non-initial visit; history uses only cycle-initial visits. |
| Earlier poor initial count | 10,451 | 32.93% | Defined only for cycle-initial rows. |
| Repeat-offender flag | 10,451 | 32.93% | Structural for re-inspection and pre-permit rows. |

For scoreable initial visits (`n=21,279`), score mean = 13.388, median = 10, mode = 0, skew = 1.500. Since mean > median > mode, scores have a pronounced right tail. The score IQR is 4–19, giving Tukey fences −18.5 and 41.5 and 848 outliers; these are kept because a reconciled high score can represent a real poor inspection. Initial violation counts average 3.405, median 3, mode 1, skew 1.489; Q1=1 and Q3=5 give fences −5 and 11 and 586 outliers, also retained.

## Chart interpretations

1. [Score distribution](charts/01_score_distribution.png). The score distribution is concentrated in low scores but has a long right tail; the A/B/C cut points make the operational bands visible. The mean (13.39) sits above the median (10), and the IQR rule flags 848 high-tail visits, so the tail deserves follow-up rather than automatic deletion. A histogram fits a numeric score distribution and makes the thresholds easy to locate.

2. [Seasonality](charts/02_seasonality.png). Mean initial score rises in June–August: summer averages 15.28 versus 12.71 for the rest of the year. Citations per visit rise most for pests (+0.142), temperature control (+0.137), facility and maintenance (+0.087), and food source/labelling (+0.052). A month-by-month line with a 95% confidence band suits ordered time values and shows uncertainty around each mean; the within-year pattern is descriptive, not proof of a seasonal cause.

3. [Borough × cuisine heatmap](charts/03_borough_cuisine_heatmap.png). Cells with fewer than 30 initial visits are masked. Among cells that meet that threshold, Old Quarter / Seafood is highest (mean 21.08, n=62); a raw top-ten table without a minimum-n rule instead places Westbrook / Afghan first (25.0, n=2). The heatmap suits two categorical dimensions and the color scale compares cell means, while masking prevents tiny cells from looking equally reliable.

4. [Criticality by category and most-cited codes](charts/04_citations_categories_codes.png). Facility and maintenance has 22,538 citations but 1,698 are marked critical; temperature control has 17,261 citations and 14,184 critical. T01 (temperature control) is the most-cited individual code (7,715), followed by M01 (facility/maintenance, 7,320); the 249 `UNK` citations have unknown criticality. Paired category bars separate volume from criticality, while a ranked code bar chart makes the most frequent individual issues readable.

5. [Business size](charts/05_business_size.png). Independent businesses have a higher mean initial score (13.96) than small groups (12.34) and chains (11.32), while the distributions overlap. This is a descriptive association across businesses with different cuisine and visit mixes, not evidence that outlet count causes an inspection outcome. Box plots fit the categorical comparison because they show spread and medians as well as group differences.

6. [Previous versus current initial score](charts/06_previous_vs_current.png). Prior initial score is positively associated with current score (Pearson r≈0.294), but there is substantial variation around the diagonal. Prior history can help triage in this generated dataset, yet a prior score does not determine the next result. A scatter plot suits two numeric measures and shows both the relationship and its dispersion.

7. [Cuisine funnel plot](charts/07_cuisine_funnel.png). The limits are city mean ±1.96 × city score standard deviation / √n for each cuisine's initial-visit sample size. Six cuisines lie above the approximate funnel (Barbecue, Eastern European, Fried Chicken, Sandwiches/Deli, Seafood, Sushi/Raw Bar), seven lie below (Bagels/Breakfast, Bakery, Coffee/Tea, Ice Cream/Dessert, Indian, Juice/Smoothies, Vegetarian/Healthy), and 23 are within. This is a funnel plot because the reference band narrows as sample size grows; being outside it is a screening signal, not a causal or formal multiple-comparison finding.

8. [Correlation heatmap](charts/08_correlation_heatmap.png). The largest absolute correlations are score with violation count (r=0.970) and score with critical count (r=0.963); both are largely mechanical because the score is defined from citation points. A more informative history association is previous initial score with earlier poor initial count (r=0.593), though it is still observational. A heatmap is a compact way to inspect direction and strength across the requested numeric fields; correlation does not establish causation.

## Follow-up funnel and fairness checks

The 60-day pipeline uses only initial visits with a full 60-day opportunity before the dataset ends. Conversion percentages are relative to the prior stage.

| Stage | Visits | From prior stage |
|---|---:|---:|
| Initial with full 60-day window | 20,520 | 100.0% |
| Score ≥14 | 7,999 | 39.0% |
| Re-inspected within 60 days | 7,153 | 89.4% |
| First re-inspection score ≤13 | 5,341 | 74.7% |

The largest drop is the threshold from all initial visits to score 14+: 12,521 visits. Most above-threshold visits with a complete follow-up window are reinspected within 60 days, and about three quarters of those reinspections reach the A band. Omitting the 60-day eligibility rule would treat late-window visits as failures to follow up even though they had less time to be reinspected.

Raw borough/cuisine cell ranking illustrates small-sample instability: Westbrook / Afghan has mean 25.0 from only 2 visits; after requiring at least 30 visits it drops out, and Old Quarter / Seafood (21.08, n=62) becomes the highest displayed cell. The heatmap masks cells below 30, and the minimum-sample list is a descriptive filter rather than a guarantee of precision.

For borough mix adjustment, each initial visit is assigned the citywide mean for its cuisine × size cell, with the citywide mean used for rare cells; those expected scores are averaged within borough using each borough's observed mix. Across the five named boroughs, the observed mean range is 0.785 points (12.837–13.622) and the expected-from-mix range is 0.382 (13.266–13.648), about 48.7% of the observed range. This arithmetic measures how much the range contracts under this composition standardization; it does not establish why borough scores differ.

We will not publish a borough/cuisine league table as a statement about the quality of real businesses: the dataset is fictional, tiny cells are unstable, and rankings change with a minimum-sample rule. We will not use these averages to stigmatize owners or residents or infer inherent risk from cuisine labels. We will not treat violation count or critical count as independent evidence in a model of score, because the score is built from those citations. We will not claim that season, size, borough, or a history marker causes the outcome.

## Transparent back-test

Rank establishments from 2022–2024 initial visits by their own mean score, cuisine mean, outlet count, and a seeded random order (seed 42); break ties with the same seeded random key. Evaluate each establishment's first 2025 initial visit. The target cohort is 5,254 establishments; 1,051 (top 20%) are selected. The base rate is 614 C-level visits (11.7%) and 1,902 visits scoring 14+ (36.2%).

| Ranking | C visits captured in top 20% | C capture | 14+ visits captured | 14+ capture |
|---|---:|---:|---:|---:|
| Own mean history | 241 / 614 | 39.3% | 573 / 1,902 | 30.1% |
| Cuisine mean | 183 / 614 | 29.8% | 455 / 1,902 | 23.9% |
| Outlet count | 92 / 614 | 15.0% | 337 / 1,902 | 17.7% |
| Seeded random | 131 / 614 | 21.3% | 406 / 1,902 | 21.3% |

Own history captures the most target visits in this single holdout, ahead of the random baseline. Limits: this is one fictional city and one 2025 evaluation cohort; establishments have uneven histories, and the seeded tie break gives one reproducible realization rather than an average over all ties. The back-test is a prioritization check, not a causal estimate or a learned model.

## Briefing for the policy team

1. **Overall:** 21,279 scoreable initial inspections average 13.39, with a median of 10; 848 scores exceed the IQR fences and remain in the analysis as possible genuine high-risk visits.
2. **Where to look:** Above the sample-size funnel, Seafood averages 18.40 across 613 visits, Sushi/Raw Bar 17.64 across 545, and Fried Chicken 17.21 across 1,022. Use these as review prompts, not cuisine-based enforcement rules; most cuisine means fall inside the reference band.
3. **Summer operations:** June–August mean score is 15.28 versus 12.71 in other months. Pest and temperature-control citations rise by 0.142 and 0.137 per visit, respectively, supporting a seasonal check of refrigeration, cooling, and pest prevention.
4. **What predicts a repeat problem:** The strongest useful history signal in the requested matrix is previous initial score versus earlier poor initial visits (r=0.593). The score's correlations with total and critical citations (0.970 and 0.963) are largely mechanical and should not be presented as independent predictors.
5. **Who to prioritize:** In the held-out 2025 cohort, ranking by own mean history captures 39.3% of C visits and 30.1% of visits scoring 14+ in the top 20%, compared with 21.3% and 21.3% under the seeded random ranking. Use a transparent history-based list to guide a human review of visit timing and support needs.
6. **Follow-up:** Of 7,999 eligible initial visits scoring 14+, 7,153 (89.4%) were reinspected within 60 days; 5,341 (74.7% of those reinspections) reached A band. Focus review on why 846 eligible visits lack a qualifying 60-day reinspection in the table.
7. **Do not over-read rankings:** Raw tiny cells can dominate (Westbrook / Afghan is 25.0 from n=2); after n≥30, Old Quarter / Seafood leads at 21.08 from n=62. Publish sample sizes and uncertainty and avoid public league tables.
8. **Limitation:** These are generated records over 2022–2025, with unknown points for some codes and incomplete histories. They can demonstrate a workflow, not support real-world policy or causal claims.

## AI assistance

AI assistance was used to help implement and review the analysis and draft this README. The submitting student should check the code and be able to explain each chart, comparison, ranking, and limitation.
