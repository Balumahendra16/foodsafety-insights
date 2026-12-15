# %% Load and clean the standalone Part 3 data
from pathlib import Path
import re
from difflib import get_close_matches
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

DATA_DIR=Path("data")
CHART_DIR=Path("charts")
CHART_DIR.mkdir(exist_ok=True)
SEED=42
raw={name:pd.read_csv(DATA_DIR/f"{name}.csv",dtype=str,keep_default_na=False) for name in ("establishments","inspections","violations","violation_codes")}
raw_e,raw_i,raw_v,raw_c=(raw[n].copy() for n in ("establishments","inspections","violations","violation_codes"))
print("Raw row counts:",{name:len(frame) for name,frame in raw.items()})

def key_text(value): return re.sub(r"[^a-z0-9]+","",str(value).strip().lower())
boroughs=["Harbor Heights","Old Quarter","Northfield","Southgate","Westbrook"]
prefix={"Harbor Heights":"021","Old Quarter":"022","Northfield":"023","Southgate":"024","Westbrook":"025"}
cuisines=["Afghan","American","Armenian","Bagels/Breakfast","Bakery","Barbecue","Basque","Burgers","Caribbean","Chinese","Coffee/Tea","Eastern European","Ethiopian","French","Fried Chicken","Greek","Ice Cream/Dessert","Indian","Italian","Japanese","Juice/Smoothies","Korean","Latin American","Mediterranean","Mexican","Middle Eastern","Peruvian","Pizza","Sandwiches/Deli","Seafood","Soul Food","Spanish","Sushi/Raw Bar","Thai","Vegetarian/Healthy","Vietnamese"]
ba={key_text(x):x for x in boroughs}; ba.update({"harbourheights":"Harbor Heights","harborhts":"Harbor Heights","oldqtr":"Old Quarter","nfield":"Northfield","sgate":"Southgate","wbrook":"Westbrook"})
ca={key_text(x):x for x in cuisines}; ca.update({"bagels":"Bagels/Breakfast","breakfast":"Bagels/Breakfast","coffee":"Coffee/Tea","teacoffee":"Coffee/Tea","cafecoffeetea":"Coffee/Tea","delisandwiches":"Sandwiches/Deli","sandwiches":"Sandwiches/Deli","chickenfried":"Fried Chicken","desserts":"Ice Cream/Dessert","icecream":"Ice Cream/Dessert","smoothies":"Juice/Smoothies","juice":"Juice/Smoothies","latin":"Latin American","eeuropean":"Eastern European","vegetarian":"Vegetarian/Healthy","healthy":"Vegetarian/Healthy","sushi":"Sushi/Raw Bar"})
for value in raw_e.borough.unique():
    k=key_text(value)
    if k and k not in ba:
        options=[key_text(x) for x in boroughs]; found=get_close_matches(k,options,n=1,cutoff=.78)
        if found: ba[k]=boroughs[options.index(found[0])]
for value in raw_e.cuisine.unique():
    k=key_text(value)
    if k and k not in ca:
        options=[key_text(x) for x in cuisines]; found=get_close_matches(k,options,n=1,cutoff=.80)
        if found: ca[k]=cuisines[options.index(found[0])]

def clean_zip(value):
    value=str(value).strip().upper().replace("O","0")
    if not value or value=="00000": return pd.NA
    found=re.fullmatch(r"(\d{5})(?:-\d{4})?",value)
    if found: return found.group(1)
    if re.fullmatch(r"\d{4}",value): return "0"+value
    if re.fullmatch(r"\d{9}",value): return value[:5]
    return pd.NA

e=raw_e.copy()
e["est_id"]=pd.to_numeric(e.est_id,errors="coerce").astype("Int64")
e["name"]=e.name.str.strip().str.replace(r"\s+"," ",regex=True)
e["borough"]=e.borough.map(lambda x:ba.get(key_text(x),"Unknown") if key_text(x)!="missing" else "Unknown")
e["cuisine"]=e.cuisine.map(lambda x:ca.get(key_text(x),"Unknown"))
e["zip_code"]=e.zip_code.map(clean_zip).astype("string")
e["zip_borough_mismatch"]=e.apply(lambda r:bool(pd.notna(r.zip_code) and r.borough in prefix and not r.zip_code.startswith(prefix[r.borough])),axis=1)
e["group_outlets"]=pd.to_numeric(e.group_outlets,errors="coerce").astype("Int64")
e["size_band"]=np.select([e.group_outlets.eq(1),e.group_outlets.between(2,5),e.group_outlets.ge(6)],["Independent","Small group","Chain"],default="Unknown")

def parse_dates(s):
    txt=s.astype(str).str.strip(); out=pd.Series(pd.NaT,index=s.index,dtype="datetime64[ns]")
    for fmt in ("%Y-%m-%d","%Y/%m/%d","%m/%d/%Y","%d-%b-%Y","%B %d, %Y","%Y%m%d"):
        mask=out.isna() & txt.ne("")
        out.loc[mask]=pd.to_datetime(txt.loc[mask],format=fmt,errors="coerce")
    return out
type_map={"cycle/initial":"Cycle / Initial","cycle/re-inspection":"Cycle / Re-inspection","pre-permit/initial":"Pre-permit / Initial"}
action_map={"violations cited":"Violations cited","no violations cited":"No violations cited","closed by doh":"Closed by DOH","re-opened by doh":"Re-opened by DOH","reopened by doh":"Re-opened by DOH","establishment not yet inspected":"Establishment not yet inspected"}
i=raw_i.copy()
i["inspection_id"]=pd.to_numeric(i.inspection_id,errors="coerce").astype("Int64")
i["est_id"]=pd.to_numeric(i.est_id,errors="coerce").astype("Int64")
i["date_raw"]=i.inspection_date
i["inspection_date"]=parse_dates(i.inspection_date)
i["type_key"]=i.inspection_type.str.strip().str.lower().str.replace(r"\s+","",regex=True)
i["inspection_type"]=i.type_key.map(type_map)
i["action"]=i.action.str.strip().str.lower().str.replace(r"\s+"," ",regex=True).map(action_map)
i["recorded_score"]=pd.to_numeric(i.score.str.strip(),errors="coerce")
i["recorded_score"]=i.recorded_score.where(i.recorded_score.between(0,100)&i.recorded_score.mod(1).eq(0))
i["grade_raw"]=i.grade
g=i.grade.str.strip().str.lower().str.replace(r"\s+"," ",regex=True)
i["grade"]=g.map({"a":"A","b":"B","c":"C","z":"Pending","p":"Pending","grade pending":"Pending","n":"N","not yet graded":"N"})
drop_id=int(i.duplicated("inspection_id",keep="first").sum()); i=i.drop_duplicates("inspection_id",keep="first").copy()
placeholder=i.inspection_date.eq(pd.Timestamp("1900-01-01"))|i.action.eq("Establishment not yet inspected")
drop_placeholder=int(placeholder.sum()); i=i.loc[~placeholder].copy()
drop_orphan_est=int((~i.est_id.isin(set(e.est_id.dropna().astype(int)))).sum()); i=i.loc[i.est_id.isin(set(e.est_id.dropna().astype(int)))].copy()
same_visit=i.duplicated(["est_id","inspection_date","inspection_type"],keep="first")
drop_same_visit=int(same_visit.sum()); duplicate_visit_ids=set(i.loc[same_visit,"inspection_id"].dropna().astype(int)); i=i.loc[~same_visit].copy()
i["inspection_type"]=i.inspection_type.fillna("Unknown"); i["action"]=i.action.fillna("Unknown")
print(f"Removed IDs={drop_id}, placeholders={drop_placeholder}, orphan establishments={drop_orphan_est}, repeated visit tuples={drop_same_visit}")

c=raw_c.copy(); c["violation_code"]=c.violation_code.str.strip().str.upper(); c["points"]=pd.to_numeric(c.points).astype(int); c["is_critical"]=pd.to_numeric(c.is_critical).astype(int)
c=pd.concat([c,pd.DataFrame([{"violation_code":"UNK","description":"Unknown source code","category":"Unknown","is_critical":0,"points":0}])],ignore_index=True)
v=raw_v.copy(); v["violation_id"]=pd.to_numeric(v.violation_id,errors="coerce").astype("Int64"); v["inspection_id"]=pd.to_numeric(v.inspection_id,errors="coerce").astype("Int64")
v["violation_code_raw"]=v.violation_code; v["violation_code"]=v.violation_code.str.strip().str.upper(); v["unknown_code_flag"]=~v.violation_code.isin(set(raw_c.violation_code)); v.loc[v.unknown_code_flag,"violation_code"]="UNK"
v=v.drop_duplicates("violation_id",keep="first")
valid_ids=set(i.inspection_id.dropna().astype(int)); drop_bad_v=int((~v.inspection_id.isin(valid_ids)).sum()); v=v.loc[v.inspection_id.isin(valid_ids)].copy()
v=v.merge(c[["violation_code","description","category","is_critical","points"]],on="violation_code",how="left",validate="many_to_one")
v["critical_known"]=~v.unknown_code_flag
point_sum=v.groupby("inspection_id").points.sum(); unknown_visit=v.groupby("inspection_id").unknown_code_flag.any()
i["recomputed_score"]=i.inspection_id.map(point_sum).fillna(0)
i["has_unknown_code"]=i.inspection_id.map(unknown_visit).fillna(False)
i["score_disagrees"]=i.recorded_score.notna()&i.recorded_score.ne(i.recomputed_score)&~i.has_unknown_code
i["score_untrusted"]=i.recorded_score.isna()
i["score"]=i.recomputed_score
i.loc[i.has_unknown_code&i.recorded_score.notna(),"score"]=i.loc[i.has_unknown_code&i.recorded_score.notna(),"recorded_score"]
i.loc[i.has_unknown_code&i.recorded_score.isna(),"score"]=np.nan
i["score_source"]=np.select([i.has_unknown_code&i.recorded_score.notna(),i.has_unknown_code&i.recorded_score.isna(),i.score_untrusted,i.score_disagrees],["recorded_with_unknown_code","unscored_unknown_code","recomputed_untrusted","recomputed_mismatch"],default="recomputed_or_verified")
i["violation_count"]=i.inspection_id.map(v.groupby("inspection_id").size()).fillna(0).astype(int)
i["critical_count"]=i.inspection_id.map(v.loc[v.critical_known].groupby("inspection_id").is_critical.sum()).fillna(0).astype(int)
i["score_band"]=np.select([i.score.between(0,13).fillna(False).to_numpy(dtype=bool),i.score.between(14,27).fillna(False).to_numpy(dtype=bool),i.score.ge(28).fillna(False).to_numpy(dtype=bool)],["A","B","C"],default="Unscored")
blank_grade=i.grade.isna(); inferred=i.score_band.replace({"Unscored":"Missing"})
inferred=inferred.mask(i.inspection_type.eq("Cycle / Initial")&i.score.ge(14),"Pending")
inferred=inferred.mask(i.inspection_type.eq("Pre-permit / Initial"),"N")
i["grade_was_missing"]=blank_grade; i["grade"]=i.grade.fillna(inferred)
print(f"Scoreable visits={int(i.score.notna().sum()):,}; untrusted records={int(i.score_untrusted.sum()):,}; plausible point-sum mismatches={int(i.score_disagrees.sum()):,}; removed/orphan citation rows={drop_bad_v:,}; unknown-code citations={int(v.unknown_code_flag.sum()):,}")

visits=i.merge(e[["est_id","name","borough","cuisine","group_outlets","size_band"]],on="est_id",how="left",validate="many_to_one")
visits=visits.sort_values(["est_id","inspection_date","inspection_id"]).copy()
visits["days_since_previous_visit"]=visits.groupby("est_id").inspection_date.diff().dt.days
initial_all=visits.loc[visits.inspection_type.eq("Cycle / Initial")].sort_values(["est_id","inspection_date","inspection_id"]).copy()
initial_all["month"]=initial_all.inspection_date.dt.month
initial_all["previous_initial_score"]=initial_all.groupby("est_id").score.shift()
initial_all["earlier_poor_initials"]=initial_all.groupby("est_id").score.transform(lambda s:s.ge(14).fillna(False).shift(fill_value=False).cumsum())
initial_all["earlier_C_initials"]=initial_all.groupby("est_id").score.transform(lambda s:s.ge(28).fillna(False).shift(fill_value=False).cumsum())
initial_all["repeat_offender"]=initial_all.earlier_C_initials.ge(2)
visits=visits.merge(initial_all[["inspection_id","previous_initial_score","earlier_poor_initials","repeat_offender"]],on="inspection_id",how="left",validate="one_to_one")
initial=initial_all.loc[initial_all.score.notna()].copy()
initial["month"]=initial.inspection_date.dt.month

# %% Profile, distributions and missingness
print("Clean merged shape:",visits.shape)
print("Clean merged dtypes:\n",visits.dtypes)
missing=[]
for col in visits.columns:
    n=int(visits[col].isna().sum())
    if n: missing.append({"column":col,"missing":n,"percent":100*n/len(visits),"interpretation":"structural because no earlier visit exists or history feature is defined only for cycle-initial rows" if col in ("days_since_previous_visit","previous_initial_score","earlier_poor_initials","repeat_offender") else "source/unknown-code gap or unresolved score"})
missingness=pd.DataFrame(missing); missingness.to_csv("profile_missingness.csv",index=False); print("Missing values:\n",missingness.to_string(index=False))

def dist_summary(s):
    q1,q3=s.quantile([.25,.75]); iqr=q3-q1
    return {"n":int(s.count()),"mean":float(s.mean()),"median":float(s.median()),"mode":float(s.mode().iloc[0]),"skew":float(s.skew()),"q1":float(q1),"q3":float(q3),"lower":float(q1-1.5*iqr),"upper":float(q3+1.5*iqr),"outliers":int(((s<q1-1.5*iqr)|(s>q3+1.5*iqr)).sum())}
score_stats=dist_summary(initial.score)
violation_stats=dist_summary(initial.violation_count)
print("Initial score distribution:",score_stats)
print("Initial violation-count distribution:",violation_stats)
print("Keep IQR outliers in the analysis: they may indicate genuinely high-risk visits and are not data errors once point sums are reconciled.")

# %% Seasonality and violation categories
monthly=initial.groupby("month").score.agg(n="count",mean="mean",sd="std").reset_index()
monthly["ci_low"]=monthly["mean"]-1.96*monthly.sd/np.sqrt(monthly.n)
monthly["ci_high"]=monthly["mean"]+1.96*monthly.sd/np.sqrt(monthly.n)
monthly.to_csv("monthly_stats.csv",index=False)
initial_ids=set(initial_all.inspection_id)
v_initial=v.loc[v.inspection_id.isin(initial_ids)].merge(initial_all[["inspection_id","month"]],on="inspection_id",how="inner",validate="many_to_one")
summer=set(initial_all.loc[initial_all.month.isin([6,7,8]),"inspection_id"]); other=set(initial_all.loc[~initial_all.month.isin([6,7,8]),"inspection_id"])
summer_n=len(summer); other_n=len(other)
summer_rates=v_initial.loc[v_initial.inspection_id.isin(summer)].groupby("category").size().div(summer_n)
other_rates=v_initial.loc[v_initial.inspection_id.isin(other)].groupby("category").size().div(other_n)
summer_categories=pd.concat([summer_rates.rename("summer_per_visit"),other_rates.rename("other_per_visit")],axis=1).fillna(0)
summer_categories["difference"]=summer_categories.summer_per_visit-summer_categories.other_per_visit
summer_categories=summer_categories.sort_values("difference",ascending=False).reset_index()
summer_categories.to_csv("summer_categories.csv",index=False)
summer_mean=float(initial.loc[initial.month.isin([6,7,8]),"score"].mean()); non_summer_mean=float(initial.loc[~initial.month.isin([6,7,8]),"score"].mean())
print(f"Summer mean score (Jun-Aug)={summer_mean:.2f}; other months={non_summer_mean:.2f}.")
print("Top category increases per visit in summer:\n",summer_categories.head(4).round(3).to_string(index=False))

# %% Borough/cuisine small-sample comparison and funnel plot
known=initial.loc[initial.borough.isin(boroughs)&initial.cuisine.isin(cuisines)].copy()
cell=known.groupby(["borough","cuisine"]).score.agg(mean="mean",n="count").reset_index()
cell.sort_values("mean",ascending=False).head(10).to_csv("borough_cuisine_top_raw.csv",index=False)
cell.loc[cell.n.ge(30)].sort_values("mean",ascending=False).head(10).to_csv("borough_cuisine_top_n30.csv",index=False)
print("Top 5 borough/cuisine raw means (small n can dominate):\n",cell.sort_values("mean",ascending=False).head(5).round(2).to_string(index=False))
print("Top 5 with n>=30:\n",cell.loc[cell.n.ge(30)].sort_values("mean",ascending=False).head(5).round(2).to_string(index=False))
city_mean=float(initial.score.mean()); city_sd=float(initial.score.std(ddof=1))
cuisine_stats=initial.loc[initial.cuisine.isin(cuisines)].groupby("cuisine").score.agg(mean="mean",n="count").reset_index()
cuisine_stats["lower"]=city_mean-1.96*city_sd/np.sqrt(cuisine_stats.n)
cuisine_stats["upper"]=city_mean+1.96*city_sd/np.sqrt(cuisine_stats.n)
cuisine_stats["outside_95"]=(cuisine_stats["mean"]<cuisine_stats.lower)|(cuisine_stats["mean"]>cuisine_stats.upper)
cuisine_stats["direction"]=np.where(cuisine_stats["mean"]>cuisine_stats.upper,"above",np.where(cuisine_stats["mean"]<cuisine_stats.lower,"below","within"))
cuisine_stats.to_csv("cuisine_funnel_stats.csv",index=False)
print("Cuisines outside the 95% funnel:",cuisine_stats.loc[cuisine_stats.outside_95,["cuisine","n","mean","lower","upper","direction"]].round(2).to_dict("records"))

# Mix-standardized borough comparison: weighted citywide cell means, with n<30 cells using city mean.
allcell=initial.groupby(["cuisine","size_band"]).score.agg(cell_mean="mean",n="count")
expected=[]
for cuisine,size in zip(initial.cuisine,initial.size_band):
    expected.append(float(allcell.loc[(cuisine,size),"cell_mean"]) if (cuisine,size) in allcell.index and allcell.loc[(cuisine,size),"n"]>=30 else city_mean)
initial["expected_mix_score"]=expected
known_borough=initial.loc[initial.borough.isin(boroughs)]
mix=known_borough.groupby("borough").agg(n=("score","count"),observed_mean=("score","mean"),expected_from_mix=("expected_mix_score","mean")).reset_index()
mix["residual"]=mix.observed_mean-mix.expected_from_mix
mix.to_csv("borough_mix_adjustment.csv",index=False)
observed_gap=float(mix.observed_mean.max()-mix.observed_mean.min()); expected_gap=float(mix.expected_from_mix.max()-mix.expected_from_mix.min()); mix_explained=100*expected_gap/observed_gap if observed_gap else np.nan
print("Mix adjustment (each initial contributes its citywide cuisine x size cell mean; rare cells use city mean):\n",mix.round(3).to_string(index=False))
print(f"Observed named-borough range={observed_gap:.3f}; expected-mix range={expected_gap:.3f}; mix accounts for {mix_explained:.1f}% of that range.")

# %% Visualize distributions, seasonality, category mix, size and history
sns.set_theme(style="whitegrid",context="notebook")

fig,ax=plt.subplots(figsize=(10,5.5))
ax.axvspan(-.5,13.5,color="#d9ead3",alpha=.55,label="A band 0-13")
ax.axvspan(13.5,27.5,color="#fff2cc",alpha=.60,label="B band 14-27")
ax.axvspan(27.5,max(50,float(initial.score.max())+1),color="#f4cccc",alpha=.45,label="C band 28+")
sns.histplot(data=initial,x="score",bins=np.arange(-.5,int(initial.score.max())+1.5,1),color="#275d7a",ax=ax)
ax.axvline(13.5,color="#6b6b6b",lw=1); ax.axvline(27.5,color="#6b6b6b",lw=1)
ax.set(title="Initial cycle inspection score distribution",xlabel="Reconciled score (lower is safer)",ylabel="Inspection count")
ax.legend(ncol=3,frameon=True); fig.tight_layout(); fig.savefig(CHART_DIR/"01_score_distribution.png",dpi=180); plt.close(fig)

fig,ax=plt.subplots(figsize=(9,5.5))
sns.lineplot(data=initial,x="month",y="score",estimator="mean",errorbar=("ci",95),n_boot=300,seed=SEED,marker="o",color="#276678",ax=ax)
ax.set(title="Initial inspection scores by month (95% confidence interval)",xlabel="Inspection month",ylabel="Mean score",xticks=range(1,13))
ax.axvspan(5.5,8.5,color="#fce5cd",alpha=.35,label="Summer: June-August"); ax.legend(); fig.tight_layout(); fig.savefig(CHART_DIR/"02_seasonality.png",dpi=180); plt.close(fig)

means=known.pivot_table(index="borough",columns="cuisine",values="score",aggfunc="mean").reindex(index=boroughs,columns=cuisines)
counts=known.pivot_table(index="borough",columns="cuisine",values="inspection_id",aggfunc="count").reindex(index=boroughs,columns=cuisines,fill_value=0)
means=means.astype("float64")
fig,ax=plt.subplots(figsize=(20,6.5))
sns.heatmap(means,mask=counts.lt(30)|means.isna(),cmap="YlOrRd",vmin=0,vmax=30,linewidths=.2,cbar_kws={"label":"Mean score"},ax=ax)
ax.set(title="Mean initial score by borough and cuisine (cells with n<30 masked)",xlabel="Cuisine",ylabel="Borough")
ax.set_ylabel("Borough",labelpad=38)
ax.tick_params(axis="x",rotation=82,labelsize=8); ax.tick_params(axis="y",rotation=0,labelsize=9)
fig.subplots_adjust(left=.18,bottom=.34,right=.98,top=.90); fig.savefig(CHART_DIR/"03_borough_cuisine_heatmap.png",dpi=180); plt.close(fig)

known_v=v_initial.loc[~v_initial.unknown_code_flag].copy()
known_v["critical_class"]=np.where(known_v.is_critical.eq(1),"Critical","Non-critical")
cat_counts=known_v.pivot_table(index="category",columns="critical_class",values="violation_id",aggfunc="count",fill_value=0)
top_code=known_v.groupby(["violation_code","category","is_critical"]).size().sort_values(ascending=False).head(10).reset_index(name="citations")
fig,(ax1,ax2)=plt.subplots(1,2,figsize=(15,6))
cat_counts.reindex(cat_counts.sum(axis=1).sort_values().index).plot(kind="barh",stacked=True,color=["#75aadb","#c94c4c"],ax=ax1)
ax1.set(title="Critical and non-critical citations by category",xlabel="Citations",ylabel="Violation category")
sns.barplot(data=top_code.sort_values("citations"),x="citations",y="violation_code",color="#276678",ax=ax2)
ax2.set(title="Ten most-cited known violation codes",xlabel="Citation rows",ylabel="Violation code")
fig.tight_layout(); fig.savefig(CHART_DIR/"04_citations_categories_codes.png",dpi=180); plt.close(fig)

size_order=["Independent","Small group","Chain"]
fig,ax=plt.subplots(figsize=(8.5,5.5))
sns.boxplot(data=initial,x="size_band",y="score",order=size_order,showfliers=False,color="#9fc5d5",ax=ax)
ax.set(title="Initial scores by business-size band",xlabel="Owner outlet-count band",ylabel="Reconciled score")
fig.tight_layout(); fig.savefig(CHART_DIR/"05_business_size.png",dpi=180); plt.close(fig)

history=initial.loc[initial.previous_initial_score.notna()]
fig,ax=plt.subplots(figsize=(7,6))
sns.histplot(data=history,x="previous_initial_score",y="score",bins=30,cbar=True,cmap="Blues",ax=ax)
ax.plot([0,75],[0,75],color="#c94c4c",linestyle="--",lw=1,label="Same score reference")
ax.set(title="Previous versus current initial score",xlabel="Previous initial score",ylabel="Current initial score")
ax.legend(); fig.tight_layout(); fig.savefig(CHART_DIR/"06_previous_vs_current.png",dpi=180); plt.close(fig)

fig,ax=plt.subplots(figsize=(10,6))
plotdat=cuisine_stats.sort_values("n")
ax.plot(plotdat.n,plotdat.lower,color="#a64b4b",lw=1.2,label="95% funnel limits")
ax.plot(plotdat.n,plotdat.upper,color="#a64b4b",lw=1.2)
ax.axhline(city_mean,color="#315b7d",linestyle="--",label=f"City mean {city_mean:.2f}")
sns.scatterplot(data=plotdat,x="n",y="mean",hue="direction",palette={"above":"#b33d3d","below":"#39734d","within":"#65727b"},s=65,ax=ax)
ax.axvline(30,color="#777",linestyle=":",label="n=30 reference")
ax.set(title="Cuisine mean scores with sample-size funnel",xlabel="Initial inspections (n)",ylabel="Mean score")
ax.legend(title="95% reference",fontsize=8); fig.tight_layout(); fig.savefig(CHART_DIR/"07_cuisine_funnel.png",dpi=180); plt.close(fig)

corr_fields=["score","violation_count","critical_count","previous_initial_score","earlier_poor_initials","group_outlets","days_since_previous_visit"]
corr=initial[corr_fields].apply(pd.to_numeric,errors="coerce").corr()
corr.to_csv("correlation_matrix.csv")
fig,ax=plt.subplots(figsize=(8,6.5))
sns.heatmap(corr,annot=True,fmt=".2f",vmin=-1,vmax=1,cmap="vlag",center=0,square=True,cbar_kws={"label":"Pearson r"},ax=ax)
ax.set(title="Correlations among initial-visit risk and history features")
fig.tight_layout(); fig.savefig(CHART_DIR/"08_correlation_heatmap.png",dpi=180); plt.close(fig)
print(f"Saved {len(list(CHART_DIR.glob('*.png')))} labeled chart PNGs to {CHART_DIR}.")

# %% Pipeline funnel and back-test
follow=initial_all.loc[initial_all.inspection_date.le(pd.Timestamp("2025-12-31")-pd.Timedelta(days=60))].copy()
follow_poor=follow.loc[follow.score.ge(14)].copy()
reins=visits.loc[visits.inspection_type.eq("Cycle / Re-inspection"),["est_id","inspection_date","score"]].copy()
links=follow_poor[["inspection_id","est_id","inspection_date"]].merge(reins,on="est_id",how="left",suffixes=("_initial","_reinspection"))
links=links.loc[links.inspection_date_reinspection.gt(links.inspection_date_initial)&links.inspection_date_reinspection.le(links.inspection_date_initial+pd.Timedelta(days=60))].sort_values(["inspection_id","inspection_date_reinspection"])
first_reinspection=links.drop_duplicates("inspection_id",keep="first")
funnel_counts=[len(initial_all.loc[initial_all.inspection_date.le(pd.Timestamp("2025-12-31")-pd.Timedelta(days=60))]),len(follow_poor),int(first_reinspection.inspection_id.nunique()),int(first_reinspection.loc[first_reinspection.score.le(13),"inspection_id"].nunique())]
funnel=pd.DataFrame({"stage":["Initial with full 60-day window","Score >=14","Re-inspected within 60 days","First re-inspection score <=13 (A band)"],"count":funnel_counts})
funnel["conversion_from_prior_pct"]=[100]+[100*funnel_counts[k]/funnel_counts[k-1] if funnel_counts[k-1] else np.nan for k in range(1,len(funnel_counts))]
funnel.to_csv("inspection_funnel.csv",index=False)
print("60-day follow-up funnel:\n",funnel.round(1).to_string(index=False))

train=initial.loc[initial.inspection_date.dt.year.le(2024)].copy()
test=initial.loc[initial.inspection_date.dt.year.eq(2025)].sort_values(["est_id","inspection_date","inspection_id"]).drop_duplicates("est_id",keep="first").copy()
train_mean=float(train.score.mean()); own=train.groupby("est_id").score.mean(); by_cuisine=train.groupby("cuisine").score.mean()
test["own_history"]=test.est_id.map(own).fillna(train_mean)
test["cuisine_history"]=test.cuisine.map(by_cuisine).fillna(train_mean)
test["size_rank"]=test.group_outlets
rng=np.random.default_rng(SEED); test["tie_break"]=rng.random(len(test))
top_n=int(np.ceil(.20*len(test))); base_c=int(test.score.ge(28).sum()); base_poor=int(test.score.ge(14).sum())
bt=[]
for rule,column,ascending in (("own mean history","own_history",False),("cuisine mean history","cuisine_history",False),("business size (outlets descending)","size_rank",False),("seeded random","tie_break",True)):
    top=test.sort_values([column,"tie_break"],ascending=[ascending,True]).head(top_n)
    bt.append({"ranking":rule,"target_n":len(test),"top20_n":top_n,"C_events":base_c,"C_capture_pct":100*top.score.ge(28).sum()/base_c,"poor_events":base_poor,"poor_capture_pct":100*top.score.ge(14).sum()/base_poor})
backtest=pd.DataFrame(bt); backtest.to_csv("backtest.csv",index=False)
print(f"Back-test first 2025 initial visit per establishment: n={len(test):,}; C base={base_c} ({100*base_c/len(test):.1f}%); 14+ base={base_poor} ({100*base_poor/len(test):.1f}%); top 20% n={top_n}.")
print(backtest.round(1).to_string(index=False))

# %% Interpretation cues and reproducibility checks
print("Top two absolute correlations:")
pairs=[]
for idx,left in enumerate(corr.columns):
    for right in corr.columns[idx+1:]: pairs.append((abs(corr.loc[left,right]),left,right,corr.loc[left,right]))
print(sorted(pairs,reverse=True)[:3])
print("Risk history is a useful prioritization signal in this back-test, not a causal effect. Synthetic generated patterns are not real-world restaurant or neighborhood findings.")
