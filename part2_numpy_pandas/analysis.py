# %% Load, profile and log quality issues
from pathlib import Path
import re
from difflib import get_close_matches
import numpy as np
import pandas as pd

DATA_DIR = Path("data")
RAW = {name:pd.read_csv(DATA_DIR/f"{name}.csv", dtype=str, keep_default_na=False) for name in ("establishments","inspections","violations","violation_codes")}
for name, frame in RAW.items():
    print(f"\n{name}: shape={frame.shape}")
    print(frame.head())
    frame.info()
    print(frame.describe(include="all"))

raw_e, raw_i, raw_v, raw_c = (RAW[n].copy() for n in ("establishments","inspections","violations","violation_codes"))

def key_text(value):
    return re.sub(r"[^a-z0-9]+", "", str(value).strip().lower())

boroughs = ["Harbor Heights","Old Quarter","Northfield","Southgate","Westbrook"]
borough_prefix = {"Harbor Heights":"021","Old Quarter":"022","Northfield":"023","Southgate":"024","Westbrook":"025"}
cuisines = ["Afghan","American","Armenian","Bagels/Breakfast","Bakery","Barbecue","Basque","Burgers","Caribbean","Chinese","Coffee/Tea","Eastern European","Ethiopian","French","Fried Chicken","Greek","Ice Cream/Dessert","Indian","Italian","Japanese","Juice/Smoothies","Korean","Latin American","Mediterranean","Mexican","Middle Eastern","Peruvian","Pizza","Sandwiches/Deli","Seafood","Soul Food","Spanish","Sushi/Raw Bar","Thai","Vegetarian/Healthy","Vietnamese"]
borough_alias = {key_text(x):x for x in boroughs}
borough_alias.update({"harbourheights":"Harbor Heights","harborhts":"Harbor Heights","oldqtr":"Old Quarter","nfield":"Northfield","sgate":"Southgate","wbrook":"Westbrook"})
cuisine_alias = {key_text(x):x for x in cuisines}
cuisine_alias.update({"bagels":"Bagels/Breakfast","breakfast":"Bagels/Breakfast","coffee":"Coffee/Tea","teacoffee":"Coffee/Tea","cafecoffeetea":"Coffee/Tea","delisandwiches":"Sandwiches/Deli","sandwiches":"Sandwiches/Deli","chickenfried":"Fried Chicken","desserts":"Ice Cream/Dessert","icecream":"Ice Cream/Dessert","smoothies":"Juice/Smoothies","juice":"Juice/Smoothies","latin":"Latin American","eeuropean":"Eastern European","vegetarian":"Vegetarian/Healthy","healthy":"Vegetarian/Healthy","sushi":"Sushi/Raw Bar"})
for raw in raw_e.borough.unique():
    k=key_text(raw)
    if k and k not in borough_alias:
        target=[key_text(x) for x in boroughs]
        match=get_close_matches(k,target,n=1,cutoff=.78)
        if match: borough_alias[k]=boroughs[target.index(match[0])]
for raw in raw_e.cuisine.unique():
    k=key_text(raw)
    if k and k not in cuisine_alias:
        target=[key_text(x) for x in cuisines]
        match=get_close_matches(k,target,n=1,cutoff=.80)
        if match: cuisine_alias[k]=cuisines[target.index(match[0])]

def clean_zip(value):
    value=str(value).strip().upper().replace("O","0")
    if not value or value=="00000": return pd.NA
    match=re.fullmatch(r"(\d{5})(?:-\d{4})?",value)
    if match: return match.group(1)
    if re.fullmatch(r"\d{4}",value): return "0"+value
    if re.fullmatch(r"\d{9}",value): return value[:5]
    return pd.NA

e=raw_e.copy()
e["est_id"]=pd.to_numeric(e.est_id,errors="coerce").astype("Int64")
e["name"]=e.name.str.strip().str.replace(r"\s+"," ",regex=True)
e["borough"]=e.borough.map(lambda x: borough_alias.get(key_text(x),"Unknown") if key_text(x)!="missing" else "Unknown")
e["cuisine"]=e.cuisine.map(lambda x: cuisine_alias.get(key_text(x),"Unknown"))
e["zip_code"]=e.zip_code.map(clean_zip).astype("string")
e["zip_borough_mismatch"]=e.apply(lambda r: bool(pd.notna(r.zip_code) and r.borough in borough_prefix and not r.zip_code.startswith(borough_prefix[r.borough])),axis=1)
e["group_outlets"]=pd.to_numeric(e.group_outlets,errors="coerce").astype("Int64")
e["size_band"]=np.select([e.group_outlets.eq(1).fillna(False).to_numpy(dtype=bool),e.group_outlets.between(2,5).fillna(False).to_numpy(dtype=bool),e.group_outlets.ge(6).fillna(False).to_numpy(dtype=bool)],["Independent","Small group","Chain"],default="Unknown")
e["permit_date"]=pd.to_datetime(e.permit_date.replace("",pd.NA),format="%Y-%m-%d",errors="coerce")

# %% Vectorized cleaning and measured quality log
type_map={"cycle/initial":"Cycle / Initial","cycle/re-inspection":"Cycle / Re-inspection","pre-permit/initial":"Pre-permit / Initial"}
action_map={"violations cited":"Violations cited","no violations cited":"No violations cited","closed by doh":"Closed by DOH","re-opened by doh":"Re-opened by DOH","reopened by doh":"Re-opened by DOH","establishment not yet inspected":"Establishment not yet inspected"}
def parse_dates(series):
    source=series.astype(str).str.strip()
    parsed=pd.Series(pd.NaT,index=source.index,dtype="datetime64[ns]")
    for fmt in ("%Y-%m-%d","%Y/%m/%d","%m/%d/%Y","%d-%b-%Y","%B %d, %Y","%Y%m%d"):
        remaining=parsed.isna() & source.ne("")
        parsed.loc[remaining]=pd.to_datetime(source.loc[remaining],format=fmt,errors="coerce")
    return parsed

i=raw_i.copy()
i["inspection_id"]=pd.to_numeric(i.inspection_id,errors="coerce").astype("Int64")
i["est_id"]=pd.to_numeric(i.est_id,errors="coerce").astype("Int64")
i["inspection_date_raw"]=i.inspection_date
i["inspection_date"]=parse_dates(i.inspection_date)
i["type_key"]=i.inspection_type.str.strip().str.lower().str.replace(r"\s+","",regex=True)
i["inspection_type"]=i.type_key.map(type_map)
i["action"]=i.action.str.strip().str.lower().str.replace(r"\s+"," ",regex=True).map(action_map)
i["recorded_score"]=pd.to_numeric(i.score.str.strip(),errors="coerce")
valid_score=i.recorded_score.between(0,100) & i.recorded_score.mod(1).eq(0)
i["recorded_score"]=i.recorded_score.where(valid_score)
grade_key=i.grade.str.strip().str.lower().str.replace(r"\s+"," ",regex=True)
i["grade"]=grade_key.map({"a":"A","b":"B","c":"C","z":"Pending","p":"Pending","grade pending":"Pending","n":"N","not yet graded":"N"})
i["inspection_id_duplicate"]=i.duplicated("inspection_id",keep="first")
drop_id=int(i.inspection_id_duplicate.sum())
i=i.loc[~i.inspection_id_duplicate].copy()
placeholder=i.inspection_date.eq(pd.Timestamp("1900-01-01")) | i.action.eq("Establishment not yet inspected")
drop_placeholder=int(placeholder.sum())
i=i.loc[~placeholder].copy()
orphan_est=~i.est_id.isin(set(e.est_id.dropna().astype(int)))
drop_orphan_est=int(orphan_est.sum())
i=i.loc[~orphan_est].copy()
same_visit=i.duplicated(["est_id","inspection_date","inspection_type"],keep="first")
drop_same_visit=int(same_visit.sum())
duplicate_visit_ids=set(i.loc[same_visit,"inspection_id"].dropna().astype(int))
i=i.loc[~same_visit].copy()
i["inspection_type"]=i.inspection_type.fillna("Unknown")
i["action"]=i.action.fillna("Unknown")
i["year"]=i.inspection_date.dt.year.astype("Int64")
i["month"]=i.inspection_date.dt.month.astype("Int64")

c=raw_c.copy()
c["violation_code"]=c.violation_code.str.strip().str.upper()
c["points"]=pd.to_numeric(c.points,errors="coerce").astype(int)
c["is_critical"]=pd.to_numeric(c.is_critical,errors="coerce").fillna(0).astype(int)
c=pd.concat([c,pd.DataFrame([{"violation_code":"UNK","description":"Unknown source code; points not inferable","category":"Unknown","is_critical":0,"points":0}])],ignore_index=True)
v=raw_v.copy()
v["violation_id"]=pd.to_numeric(v.violation_id,errors="coerce").astype("Int64")
v["inspection_id"]=pd.to_numeric(v.inspection_id,errors="coerce").astype("Int64")
v["violation_code_raw"]=v.violation_code
v["violation_code"]=v.violation_code.str.strip().str.upper()
v["unknown_code_flag"]=~v.violation_code.isin(set(raw_c.violation_code))
v.loc[v.unknown_code_flag,"violation_code"]="UNK"
v=v.drop_duplicates("violation_id",keep="first")
valid_visit_ids=set(i.inspection_id.dropna().astype(int))
drop_orphan_violations=int((~v.inspection_id.isin(valid_visit_ids)).sum())
v=v.loc[v.inspection_id.isin(valid_visit_ids)].copy()
v=v.merge(c[["violation_code","description","category","is_critical","points"]],on="violation_code",how="left",validate="many_to_one")
v["critical_known"]=~v.unknown_code_flag
v["critical_count_row"]=v.is_critical.where(v.critical_known,0)
points_by_visit=v.groupby("inspection_id").points.sum()
unknown_by_visit=v.groupby("inspection_id").unknown_code_flag.any()
i["recomputed_score"]=i.inspection_id.map(points_by_visit).fillna(0)
i["has_unknown_code"]=i.inspection_id.map(unknown_by_visit).fillna(False).astype(bool)
i["score_disagrees"]=i.recorded_score.notna() & i.recorded_score.ne(i.recomputed_score) & ~i.has_unknown_code
i["score_untrusted"]=i.recorded_score.isna()
i["score"]=i.recomputed_score
i.loc[i.has_unknown_code & i.recorded_score.notna(),"score"]=i.loc[i.has_unknown_code & i.recorded_score.notna(),"recorded_score"]
i.loc[i.has_unknown_code & i.recorded_score.isna(),"score"]=np.nan
i["score_source"]=np.select([(i.has_unknown_code & i.recorded_score.notna()).to_numpy(dtype=bool),(i.has_unknown_code & i.recorded_score.isna()).to_numpy(dtype=bool),i.score_untrusted.to_numpy(dtype=bool),i.score_disagrees.to_numpy(dtype=bool)],["recorded_with_unknown_code","unscored_unknown_code","recomputed_untrusted","recomputed_mismatch"],default="recomputed_or_verified")
i["violation_count"]=i.inspection_id.map(v.groupby("inspection_id").size()).fillna(0).astype(int)
i["critical_count"]=i.inspection_id.map(v.groupby("inspection_id").critical_count_row.sum()).fillna(0).astype(int)
i["score_band"]=np.select([i.score.between(0,13).fillna(False).to_numpy(dtype=bool),i.score.between(14,27).fillna(False).to_numpy(dtype=bool),i.score.ge(28).fillna(False).to_numpy(dtype=bool)],["A","B","C"],default="Unscored")
grade_was_missing=i.grade.isna()
derived=i.score_band.replace({"Unscored":"Missing"})
derived=derived.mask(i.inspection_type.eq("Cycle / Initial") & i.score.ge(14),"Pending")
derived=derived.mask(i.inspection_type.eq("Pre-permit / Initial"),"N")
i["grade_was_missing"]=grade_was_missing
i["grade"]=i.grade.fillna(derived)
i["risk_label"]=np.select([i.action.eq("Closed by DOH").to_numpy(dtype=bool),i.inspection_type.eq("Pre-permit / Initial").to_numpy(dtype=bool),i.score.isna().to_numpy(dtype=bool),i.score.ge(28).fillna(False).to_numpy(dtype=bool),i.score.ge(14).fillna(False).to_numpy(dtype=bool),i.critical_count.ge(3).to_numpy(dtype=bool)],["Closed","Pre-permit","Unscored","High risk","Elevated risk","Watch"],default="Low risk")

issues=[
    ("establishments","borough spelling/case/aliases",int(raw_e.borough.nunique()-1),"canonical map; missing/Missing -> Unknown"),
    ("establishments","cuisine spelling/case/synonyms",int(raw_e.cuisine.nunique()-1),"map 36 canonical cuisines; blanks -> Unknown"),
    ("establishments","ZIP format repair candidates",int(raw_e.zip_code.map(lambda x:clean_zip(x)!=(x.strip() if x.strip() else None)).sum()),"repair ZIP+4, O/0 and lost leading zero"),
    ("establishments","invalid or blank ZIP",int(e.zip_code.isna().sum()),"retain as missing; no geographic imputation"),
    ("establishments","ZIP prefix conflicts with borough",int(e.zip_borough_mismatch.sum()),"retain and flag; do not infer a correction"),
    ("establishments","blank permit_date",int(raw_e.permit_date.eq("").sum()),"preserve as missing; not used in score analysis"),
    ("inspections","mixed date formats",int((raw_i.inspection_date.str.fullmatch(r"\d{4}-\d{2}-\d{2}")==False).sum()),"parse six explicit formats; M/D/YYYY is month-first"),
    ("inspections","placeholder 1900 / not-yet-inspected rows",int((raw_i.inspection_date.isin(["1900-01-01","01/01/1900"])).sum()),"remove placeholder rows"),
    ("inspections","duplicate inspection IDs",drop_id,"keep first row per canonical numeric ID"),
    ("inspections","same est/date/type under another ID",drop_same_visit,"keep first tuple; remove the second ID's violations"),
    ("inspections","orphan establishment IDs",int((~raw_i.est_id.isin(set(raw_e.est_id))).sum()),"drop visit absent from register"),
    ("inspections","inspection type case/slash variants",int(raw_i.inspection_type.nunique()-3),"standardize to three canonical types"),
    ("inspections","action capitalization/space variants",int(raw_i.action.nunique()-5),"standardize the action labels"),
    ("inspections","blank/text/negative/fractional/>100 scores",int(i.score_untrusted.sum()),"recompute where all codes are known"),
    ("inspections","plausible score differs from points",int(i.score_disagrees.sum()),"point sum wins when lookup coverage is complete"),
    ("inspections","missing/inconsistent/pending grades",int(raw_i.grade.nunique()-5),"normalize pending/N; derive blank grade and retain flag"),
    ("violations","orphan inspection IDs",int((~raw_v.inspection_id.isin(set(raw_i.inspection_id))).sum()),"drop after visit cleaning"),
    ("violations","duplicate violation IDs",int(raw_v.duplicated("violation_id").sum()),"drop duplicate ID if present; none expected"),
    ("violations","code case/spacing variants",int((raw_v.violation_code!=raw_v.violation_code.str.strip().str.upper()).sum()),"strip and uppercase"),
    ("violations","unknown code 99Z",int((~raw_v.violation_code.str.strip().str.upper().isin(set(raw_c.violation_code))).sum()),"preserve as UNK with unknown points/criticality"),
    ("violations","blank/unrecognized critical flags",int((~raw_v.critical_flag.str.strip().str.lower().isin(["critical","not critical","y","n"])).sum()),"lookup table is authoritative; unknown remains unknown"),
]
quality_log=pd.DataFrame(issues,columns=["table","issue","rows_affected","planned_handling"])
quality_log.to_csv("quality_log.csv",index=False)
print("\nMeasured data-quality log:")
print(quality_log.to_string(index=False))
print(f"\nRemoved inspection rows: IDs={drop_id}; placeholders={drop_placeholder}; orphan establishments={drop_orphan_est}; same visit/new ID={drop_same_visit}")
print(f"Removed orphan/duplicate-visit violation rows after visit cleaning: {drop_orphan_violations}; unknown-code citations retained={int(v.unknown_code_flag.sum())}")
print(f"Untrusted recorded scores={int(i.score_untrusted.sum())}; plausible disagreements repaired={int(i.score_disagrees.sum())}; score rows repaired={int(i.score_source.isin(['recomputed_untrusted','recomputed_mismatch']).sum())}")

# %% Missing values and validated joins
missing_rows=[]
for table,frame in (("establishments",e),("inspections",i),("violations",v),("violation_codes",c)):
    for column in frame.columns:
        count=int(frame[column].isna().sum())
        if count:
            missing_rows.append({"table":table,"column":column,"missing":count,"percent":100*count/len(frame)})
missingness=pd.DataFrame(missing_rows)
missingness.to_csv("missingness.csv",index=False)
print("\nMissingness after cleaning (structural gaps remain visible):")
print(missingness.to_string(index=False))

before=len(i)
visits=i.merge(e[["est_id","name","borough","cuisine","group_outlets","size_band"]],on="est_id",how="left",validate="many_to_one")
assert len(visits)==before
print(f"Inspection/register LEFT JOIN: {len(i):,} visits in, {len(visits):,} rows out; no rows lost or multiplied (many_to_one).")
violations_with_codes=v.merge(c[["violation_code","description","category","is_critical","points"]],on="violation_code",how="left",validate="many_to_one",suffixes=("","_lookup"))
assert len(violations_with_codes)==len(v)
uninspected=e.loc[~e.est_id.isin(set(i.est_id))].copy()
print("Establishments never inspected (anti-join):",len(uninspected))

category_pivot=v.pivot_table(index="inspection_id",columns="category",values="violation_id",aggfunc="count",fill_value=0)
category_pivot=category_pivot.reindex(i.inspection_id,fill_value=0)
category_pivot.columns=[f"citations_{c}" for c in category_pivot.columns]
print("Long-to-wide category pivot shape:",category_pivot.shape,"(one row per cleaned visit)")

# %% History features and repeat-offender rule
visits=visits.sort_values(["est_id","inspection_date","inspection_id"]).copy()
visits["days_since_previous_visit"]=visits.groupby("est_id").inspection_date.diff().dt.days
initial_all=visits.loc[visits.inspection_type.eq("Cycle / Initial")].sort_values(["est_id","inspection_date","inspection_id"]).copy()
initial_all["previous_initial_score"]=initial_all.groupby("est_id").score.shift()
initial_all["earlier_poor_initials"]=initial_all.groupby("est_id").score.transform(lambda s:s.ge(14).fillna(False).shift(fill_value=False).cumsum())
initial_all["earlier_C_initials"]=initial_all.groupby("est_id").score.transform(lambda s:s.ge(28).fillna(False).shift(fill_value=False).cumsum())
initial_all["repeat_offender"]=initial_all.earlier_C_initials.ge(2)
visits=visits.merge(initial_all[["inspection_id","previous_initial_score","earlier_poor_initials","repeat_offender"]],on="inspection_id",how="left",validate="one_to_one")
ever_repeat=initial_all.groupby("est_id").score.apply(lambda s:int(s.ge(28).sum())).ge(2)
feature_missingness=pd.DataFrame([{"feature":"days_since_previous_visit","missing":int(visits.days_since_previous_visit.isna().sum()),"reason":"structural for each establishment's first recorded visit"},{"feature":"previous_initial_score","missing":int(visits.previous_initial_score.isna().sum()),"reason":"structural for non-initial visits and the first initial visit; no prior initial score exists"},{"feature":"earlier_poor_initials","missing":int(visits.earlier_poor_initials.isna().sum()),"reason":"structural on re-inspection/pre-permit rows because history flags are defined on cycle-initial rows"},{"feature":"repeat_offender","missing":int(visits.repeat_offender.isna().sum()),"reason":"structural on re-inspection/pre-permit rows because the as-of flag is defined on cycle-initial rows"}])
feature_missingness.to_csv("feature_missingness.csv",index=False)
print("\nStructural missingness after history features:\n",feature_missingness.to_string(index=False))
print(f"Repeat-offender definition: at least two prior/total initial scores >=28; establishments flagged={int(ever_repeat.sum())} of {e.est_id.nunique():,}.")
print("Previous-score fields use Cycle / Initial only; re-inspections are excluded so a quick follow-up does not overwrite the prior cycle history.")

# %% NumPy arrays and vectorized rules
scored_initial=initial_all.loc[initial_all.score.notna()].copy()
score_array=scored_initial.score.to_numpy(dtype=float)
violation_array=scored_initial.violation_count.to_numpy(dtype=np.int64)
critical_array=scored_initial.critical_count.to_numpy(dtype=np.int64)
month_array=scored_initial.month.to_numpy(dtype=np.int64)
for name,array in (("score",score_array),("violation_count",violation_array),("critical_count",critical_array),("month",month_array)):
    print(f"{name}: shape={array.shape}, dtype={array.dtype}")
print("10 largest scores:",np.sort(score_array)[-10:])
print("Every 5,000th score:",score_array[::5000])
print("Chosen sub-array scores[100:110]:",score_array[100:110])

conditions=[(score_array<=13),(score_array>=14)&(score_array<=27),(score_array>=28)]
bands=np.select(conditions,["A","B","C"],default="Unscored")
digitized=np.array(["A","B","C"])[np.digitize(score_array,[14,28])]
assert np.array_equal(bands,digitized)
critical_share=np.divide(critical_array,violation_array,out=np.zeros_like(critical_array,dtype=float),where=violation_array!=0)
score_min,score_max=score_array.min(),score_array.max()
score_minmax=(score_array-score_min)/(score_max-score_min) if score_max>score_min else np.zeros_like(score_array)
score_z=(score_array-score_array.mean())/score_array.std(ddof=0) if score_array.std(ddof=0)>0 else np.zeros_like(score_array)
p90=float(np.percentile(score_array,90))
worst10=score_array>=p90
print(f"A/B/C counts={dict(zip(*np.unique(bands,return_counts=True)))}; digitize agrees={np.array_equal(bands,digitized)}")
print(f"Critical share safe division: min={critical_share.min():.3f}, max={critical_share.max():.3f}; minmax range=({score_minmax.min():.1f},{score_minmax.max():.1f}); z mean={score_z.mean():.3f}")
print(f"90th percentile={p90:.1f}; worst-mask n={int(worst10.sum())} ({100*worst10.mean():.1f}%); business-size makeup:\n{scored_initial.loc[worst10,'size_band'].value_counts(normalize=True).round(3)}")

# %% Month-by-borough reshape and broadcasting
known=initial_all.loc[initial_all.borough.isin(boroughs) & initial_all.score.notna()].copy()
borough_codes=pd.Categorical(known.borough,categories=boroughs,ordered=True).codes
month_codes=known.month.to_numpy(dtype=int)-1
flat_index=month_codes*len(boroughs)+borough_codes
matrix_sum=np.bincount(flat_index,weights=known.score.to_numpy(dtype=float),minlength=12*len(boroughs)).reshape(12,len(boroughs))
matrix_count=np.bincount(flat_index,minlength=12*len(boroughs)).reshape(12,len(boroughs))
month_borough_mean=np.divide(matrix_sum,matrix_count,out=np.full_like(matrix_sum,np.nan),where=matrix_count>0)
borough_mean=np.divide(matrix_sum.sum(axis=0),matrix_count.sum(axis=0),out=np.zeros(len(boroughs)),where=matrix_count.sum(axis=0)>0)
relative_to_borough=month_borough_mean-borough_mean[None,:]
month_visit_share=np.divide(matrix_count,matrix_count.sum(axis=1,keepdims=True),out=np.zeros_like(matrix_count,dtype=float),where=matrix_count.sum(axis=1,keepdims=True)>0)
quarter_sum=matrix_sum.reshape(4,3,len(boroughs)).sum(axis=1)
quarter_n=matrix_count.reshape(4,3,len(boroughs)).sum(axis=1)
quarter_mean=np.divide(quarter_sum,quarter_n,out=np.full_like(quarter_sum,np.nan),where=quarter_n>0)
print("12 x 5 monthly mean matrix:\n",pd.DataFrame(month_borough_mean,index=range(1,13),columns=boroughs).round(2))
print("Quarter means from reshape:\n",pd.DataFrame(quarter_mean,index=["Q1","Q2","Q3","Q4"],columns=boroughs).round(2))
print("Month relative to each borough mean (broadcast), first 3 months:\n",pd.DataFrame(relative_to_borough[:3],index=[1,2,3],columns=boroughs).round(2))
print("Borough share of monthly visits, first 3 months:\n",pd.DataFrame(month_visit_share[:3],index=[1,2,3],columns=boroughs).round(3))

# %% Aggregations and interpretation support
def aggregate_initial(data, group):
    d=data.loc[data.inspection_type.eq("Cycle / Initial") & data.score.notna()].copy()
    d["A_band"]=d.score.le(13)
    d["C_band"]=d.score.ge(28)
    d["closed_visit"]=d.action.eq("Closed by DOH")
    return d.groupby(group,dropna=False).agg(n_inspections=("score","count"),n_establishments=("est_id","nunique"),mean_score=("score","mean"),median_score=("score","median"),pct_A=("A_band",lambda x:100*x.mean()),pct_C=("C_band",lambda x:100*x.mean()),mean_critical_per_visit=("critical_count","mean"),closure_rate_pct=("closed_visit",lambda x:100*x.mean())).sort_values("mean_score",ascending=False).round(2)

print("\nBy borough:\n",aggregate_initial(visits,"borough"))
print("\nBy cuisine (small groups remain visible with n):\n",aggregate_initial(visits,"cuisine"))
print("\nBy size band:\n",aggregate_initial(visits,"size_band"))
print("\nBorough x size pivot (mean score):\n",visits.loc[visits.inspection_type.eq("Cycle / Initial") & visits.score.notna()].pivot_table(index="borough",columns="size_band",values="score",aggfunc="mean").round(2))
print("\nBorough x grade crosstab:\n",pd.crosstab(visits.borough,visits.grade))
print("\nViolation-category share:\n",v.category.value_counts(normalize=True).round(3))
print("Seasonality note: June-August means are compared with other months; the month-by-borough matrix uses only the five named boroughs and broadcasts each borough's own mean before comparison.")
