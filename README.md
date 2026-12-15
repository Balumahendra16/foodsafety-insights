# FoodSafety Insights: Restaurant Inspection Intelligence

This project works through a food-safety analysis from raw records to a commissioner briefing. Each part is self-contained and has its own data, notebook, Python script, dependencies, and instructions.

The data is synthetic and was supplied with the project materials. The fictional city, businesses, boroughs, streets, and ZIP codes are generated examples; no results describe real restaurants or places. The provided dataset README says it was generated with seed 42 and modeled on the kinds of fields and data-quality problems found in public inspection data. No external data or API was used.

## Parts

- [Part 1: Python foundations and data structures](part1_python_foundations/README.md)
- [Part 2: NumPy and Pandas data wrangling](part2_numpy_pandas/README.md)
- [Part 3: Visualization, EDA, and business thinking](part3_visualization_eda/README.md)
- [Part 4: SQL and the commissioner briefing](part4_sql/README.md)

Run each part from its own folder. Each folder includes an `analysis.ipynb`, a matching `analysis.py`, a local `data/` directory, and a `requirements.txt`. Part 4 also includes `schema.sql` and `queries.sql`.

## AI assistance disclosure

AI assistance was used to help implement and review code, summarize results, and draft documentation. The notebooks and scripts were run against the supplied CSVs and the written claims were checked against their generated outputs. The person submitting this work should review the code and be ready to explain the cleaning choices, formulas, queries, and limitations.
