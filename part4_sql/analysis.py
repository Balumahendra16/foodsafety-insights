# %% Load cleaned tables and create SQLite schema
from pathlib import Path
import re
import sqlite3
import pandas as pd

DATA_DIR=Path("data")
schema=Path("schema.sql").read_text(encoding="utf-8")
query_source=Path("queries.sql").read_text(encoding="utf-8")
print("SQLite version:",sqlite3.sqlite_version)
tables={name:pd.read_csv(DATA_DIR/f"{name}.csv",dtype=str,keep_default_na=False) for name in ("establishments","inspections","violations","violation_codes")}
for name,frame in tables.items(): print(f"{name}: rows={len(frame):,}, columns={list(frame.columns)}")

conn=sqlite3.connect(":memory:")
conn.execute("PRAGMA foreign_keys = ON")
assert conn.execute("PRAGMA foreign_keys").fetchone()[0]==1
conn.executescript(schema)

def nullable(value):
    if value=="": return None
    return value

def bool_int(value):
    if str(value).strip().lower() in ("true","1"): return 1
    if str(value).strip().lower() in ("false","0"): return 0
    return value

spec={
    "establishments":(["est_id","name","address","borough","zip_code","cuisine","group_outlets","size_band","permit_date","zip_borough_mismatch"],{"zip_borough_mismatch"}),
    "violation_codes":(["violation_code","description","category","is_critical","points"],set()),
    "inspections":(["inspection_id","est_id","date","year","month","inspection_type","action","score","recorded_score","recomputed_score","score_source","grade","grade_was_missing","risk_label","violation_count","critical_count"],{"grade_was_missing"}),
    "violations":(["violation_id","inspection_id","violation_code","category","is_critical","points","critical_known","unknown_code_flag"],{"critical_known","unknown_code_flag"}),
}
rename={"date":"inspection_date","year":"inspection_year","month":"inspection_month"}
for table,(source_columns,bool_columns) in spec.items():
    frame=tables[table]
    columns=[rename.get(column,column) for column in source_columns]
    placeholders=", ".join("?" for _ in columns)
    target_columns=", ".join(columns)
    rows=[]
    for record in frame[source_columns].itertuples(index=False,name=None):
        values=[]
        for column,value in zip(source_columns,record):
            values.append(bool_int(value) if column in bool_columns else nullable(value))
        rows.append(tuple(values))
    conn.executemany(f"INSERT INTO {table} ({target_columns}) VALUES ({placeholders})",rows)
    conn.commit()

counts={name:conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0] for name in spec}
print("Loaded table counts:",counts)
fk_issues=conn.execute("PRAGMA foreign_key_check").fetchall()
print("Foreign-key violations:",fk_issues)
assert not fk_issues

# %% Execute every saved SQL query and print its text result
query_blocks=[block.strip() for block in re.split(r"(?=-- Q\d{2} \|)",query_source) if block.strip()]
query_results={}
for block in query_blocks:
    first=block.splitlines()[0]
    label=first[3:].strip()
    cursor=conn.execute(block)
    columns=[column[0] for column in cursor.description]
    rows=cursor.fetchall()
    frame=pd.DataFrame(rows,columns=columns)
    query_results[label]=frame
    print(f"\n{label} | rows={len(frame)}")
    print(frame.to_string(index=False) if len(frame) else "(no rows)")

# %% SQL/Pandas cross-check
ins=tables["inspections"].copy()
ins["score_num"]=pd.to_numeric(ins.score,errors="coerce")
initial=ins.loc[ins.inspection_type.eq("Cycle / Initial")].copy()
pandas_initial_count=int(len(initial))
pandas_mean=float(initial.score_num.mean())
initial_scores=initial.loc[initial.score_num.notna()].copy()
pandas_repeat=int((initial_scores.groupby("est_id").score_num.apply(lambda values:int(values.ge(28).sum())).ge(2)).sum())
sql_initial_count=conn.execute("SELECT COUNT(*) FROM inspections WHERE inspection_type = 'Cycle / Initial'").fetchone()[0]
sql_mean=conn.execute("SELECT AVG(score) FROM inspections WHERE inspection_type = 'Cycle / Initial'").fetchone()[0]
sql_repeat=conn.execute("SELECT COUNT(*) FROM (SELECT est_id FROM inspections WHERE inspection_type = 'Cycle / Initial' AND score IS NOT NULL GROUP BY est_id HAVING SUM(CASE WHEN score >= 28 THEN 1 ELSE 0 END) >= 2)").fetchone()[0]
crosscheck=pd.DataFrame([
    {"measure":"Cycle / Initial visit rows","Pandas":pandas_initial_count,"SQLite":sql_initial_count,"agree":pandas_initial_count==sql_initial_count},
    {"measure":"Mean score, Cycle / Initial","Pandas":round(pandas_mean,6),"SQLite":round(sql_mean,6),"agree":abs(pandas_mean-sql_mean)<1e-9},
    {"measure":"Repeat-offender establishments (2+ C-level initials)","Pandas":pandas_repeat,"SQLite":sql_repeat,"agree":pandas_repeat==sql_repeat},
])
print("\nPandas / SQLite cross-check:\n",crosscheck.to_string(index=False))
assert crosscheck.agree.all()

# %% Dialect notes
print("SQLite uses integer year/month columns and ISO text dates, avoiding date-function differences. 100.0 * keeps percentages non-integer in both engines. RIGHT JOIN requires SQLite 3.39+; SQLite here is 3.55.0, while MySQL 8 supports it. Foreign keys are enabled with PRAGMA in SQLite and are enforced by InnoDB in MySQL. CTEs and the requested window functions need SQLite 3.25+ or MySQL 8+; MySQL date arithmetic would use DATE_ADD if introduced, but no query here needs it. MySQL strict GROUP BY rules are met by grouping every selected non-aggregate column. Reserved date words are avoided by using inspection_year and inspection_month.")
