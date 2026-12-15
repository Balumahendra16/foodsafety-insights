# %% Setup and loading
from collections import Counter
from datetime import datetime
from difflib import get_close_matches
from pathlib import Path
import re
import pandas as pd

DATA_DIR = Path("data")
GRADE_A_MAX = 13
GRADE_B_MAX = 27
MAX_PLAUSIBLE_SCORE = 100
RANDOM_SEED = 42
RUN_STARTED = datetime.now().astimezone()
print(f"FoodSafety Insights | started {RUN_STARTED:%Y-%m-%d %H:%M:%S %Z}")
print(f"Loading raw tables from {DATA_DIR.resolve()} | grade bands A<= {GRADE_A_MAX}, B<= {GRADE_B_MAX}, max score={MAX_PLAUSIBLE_SCORE} | seed={RANDOM_SEED}")

def load_table(filename, label, max_rows=None, required=()):
    """Read a text CSV once and return a list of row dictionaries."""
    frame = pd.read_csv(DATA_DIR / filename, dtype=str, keep_default_na=False)
    missing = set(required) - set(frame.columns)
    if missing:
        raise ValueError(f"{label} is missing required columns: {sorted(missing)}")
    records = frame.to_dict("records")
    if max_rows is not None:
        records = records[:max_rows]
    print(f"{label}: loaded {len(records):,} rows from {filename}")
    return records

establishments = load_table("establishments.csv", "establishments", required=("est_id","name","borough","zip_code","cuisine","group_outlets","permit_date"))
inspections = load_table("inspections.csv", "inspections", required=("inspection_id","est_id","inspection_date","inspection_type","action","score","grade"))
violations = load_table("violations.csv", "violations", required=("violation_id","inspection_id","violation_code","critical_flag"))
violation_codes = load_table("violation_codes.csv", "violation codes", required=("violation_code","description","category","is_critical","points"))
code_lookup = {r["violation_code"].strip().upper(): {"description":r["description"],"category":r["category"],"critical":r["is_critical"].strip()=="1","points":int(r["points"])} for r in violation_codes}
code_lookup["UNK"] = {"description":"Unknown source code","category":"Unknown","critical":None,"points":None}

# %% Look before you clean
def count_values(values):
    counts = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return counts

borough_raw_counts = count_values(row["borough"] for row in establishments)
cuisine_raw_counts = count_values(row["cuisine"] for row in establishments)
date_examples = sorted({row["inspection_date"] for row in inspections})[:8]
score_examples = sorted({row["score"] for row in inspections})[:12]
grade_examples = sorted({row["grade"] for row in inspections})
print(f"Raw borough spellings={len(borough_raw_counts)}; examples={list(borough_raw_counts.items())[:12]}")
print(f"Raw cuisine spellings={len(cuisine_raw_counts)}; examples={list(cuisine_raw_counts.items())[:12]}")
print(f"Date examples={date_examples}; score examples={score_examples}; grade values={grade_examples}")
print("Rules: canonical spelling aliases/fuzzy one-letter repair; slash dates are month/day/year; drop 1900 placeholders; keep pending distinct from missing; reject invalid scores until violation-point reconciliation.")

# %% Cleaning functions
CANONICAL_BOROUGHS = ["Harbor Heights","Old Quarter","Northfield","Southgate","Westbrook"]
BOROUGH_PREFIX = {"Harbor Heights":"021","Old Quarter":"022","Northfield":"023","Southgate":"024","Westbrook":"025"}
CANONICAL_CUISINES = ["Afghan","American","Armenian","Bagels/Breakfast","Bakery","Barbecue","Basque","Burgers","Caribbean","Chinese","Coffee/Tea","Eastern European","Ethiopian","French","Fried Chicken","Greek","Ice Cream/Dessert","Indian","Italian","Japanese","Juice/Smoothies","Korean","Latin American","Mediterranean","Mexican","Middle Eastern","Peruvian","Pizza","Sandwiches/Deli","Seafood","Soul Food","Spanish","Sushi/Raw Bar","Thai","Vegetarian/Healthy","Vietnamese"]

def key_text(value):
    return re.sub(r"[^a-z0-9]+", "", str(value).strip().lower())

def clean_id(value):
    try:
        number = float(str(value).strip())
        return str(int(number)) if number.is_integer() else str(value).strip()
    except (ValueError, TypeError, OverflowError):
        return str(value).strip()

borough_alias = {key_text(name):name for name in CANONICAL_BOROUGHS}
borough_alias.update({"harbourheights":"Harbor Heights","harborhts":"Harbor Heights","oldqtr":"Old Quarter","nfield":"Northfield","sgate":"Southgate","wbrook":"Westbrook"})
cuisine_alias = {key_text(name):name for name in CANONICAL_CUISINES}
cuisine_alias.update({"bagels":"Bagels/Breakfast","breakfast":"Bagels/Breakfast","coffee":"Coffee/Tea","teacoffee":"Coffee/Tea","cafecoffeetea":"Coffee/Tea","delisandwiches":"Sandwiches/Deli","sandwiches":"Sandwiches/Deli","chickenfried":"Fried Chicken","desserts":"Ice Cream/Dessert","icecream":"Ice Cream/Dessert","smoothies":"Juice/Smoothies","juice":"Juice/Smoothies","latin":"Latin American","eeuropean":"Eastern European","vegetarian":"Vegetarian/Healthy","healthy":"Vegetarian/Healthy","sushi":"Sushi/Raw Bar","middleeastern":"Middle Eastern"})

repair = {name:{"repaired":0,"failed":0} for name in ("borough","cuisine","zip_code","inspection_date","score","grade")}
def clean_borough(raw):
    try:
        k = key_text(raw)
        if not k or k == "missing":
            repair["borough"]["failed"] += 1
            return "Unknown"
        result = borough_alias.get(k)
        if result is None:
            choices = [key_text(x) for x in CANONICAL_BOROUGHS]
            match = get_close_matches(k, choices, n=1, cutoff=0.78)
            result = CANONICAL_BOROUGHS[choices.index(match[0])] if match else None
        if result is None:
            repair["borough"]["failed"] += 1
            return "Unknown"
        if str(raw).strip() != result:
            repair["borough"]["repaired"] += 1
        return result
    except Exception:
        repair["borough"]["failed"] += 1
        return "Unknown"

def clean_cuisine(raw):
    try:
        k = key_text(raw)
        if not k:
            repair["cuisine"]["failed"] += 1
            return "Unknown"
        result = cuisine_alias.get(k)
        if result is None:
            choices = [key_text(x) for x in CANONICAL_CUISINES]
            match = get_close_matches(k, choices, n=1, cutoff=0.80)
            result = CANONICAL_CUISINES[choices.index(match[0])] if match else None
        if result is None:
            repair["cuisine"]["failed"] += 1
            return "Unknown"
        if str(raw).strip() != result:
            repair["cuisine"]["repaired"] += 1
        return result
    except Exception:
        repair["cuisine"]["failed"] += 1
        return "Unknown"

def clean_zip(raw):
    try:
        value = str(raw).strip().upper().replace("O","0")
        if not value or value == "00000":
            repair["zip_code"]["failed"] += 1
            return None
        match = re.fullmatch(r"(\d{5})(?:-\d{4})?", value)
        if match:
            out = match.group(1)
        elif re.fullmatch(r"\d{4}", value):
            out = "0" + value
        elif re.fullmatch(r"\d{9}", value):
            out = value[:5]
        else:
            repair["zip_code"]["failed"] += 1
            return None
        if out == "00000":
            repair["zip_code"]["failed"] += 1
            return None
        if value != out:
            repair["zip_code"]["repaired"] += 1
        return out
    except Exception:
        repair["zip_code"]["failed"] += 1
        return None

DATE_FORMATS = ["%Y-%m-%d","%Y/%m/%d","%m/%d/%Y","%d-%b-%Y","%B %d, %Y","%Y%m%d"]
def clean_date(raw):
    try:
        text = str(raw).strip()
        for fmt in DATE_FORMATS:
            try:
                value = datetime.strptime(text, fmt).date()
                if value.isoformat() == "1900-01-01":
                    repair["inspection_date"]["failed"] += 1
                    return None
                if text != value.isoformat():
                    repair["inspection_date"]["repaired"] += 1
                return value.isoformat()
            except ValueError:
                continue
        repair["inspection_date"]["failed"] += 1
        return None
    except Exception:
        repair["inspection_date"]["failed"] += 1
        return None

def clean_score(raw):
    try:
        text = str(raw).strip()
        if not text:
            repair["score"]["failed"] += 1
            return None
        value = float(text)
        if not value.is_integer() or value < 0 or value > MAX_PLAUSIBLE_SCORE:
            repair["score"]["failed"] += 1
            return None
        if not text.isdigit():
            repair["score"]["repaired"] += 1
        return int(value)
    except (ValueError, TypeError, OverflowError):
        repair["score"]["failed"] += 1
        return None

def clean_grade(raw):
    try:
        text = " ".join(str(raw).strip().lower().split())
        mapping = {"a":"A","b":"B","c":"C","z":"Pending","p":"Pending","grade pending":"Pending","n":"N","not yet graded":"N"}
        result = mapping.get(text)
        if result is None:
            repair["grade"]["failed"] += 1
            return None
        if str(raw).strip() != result:
            repair["grade"]["repaired"] += 1
        return result
    except Exception:
        repair["grade"]["failed"] += 1
        return None

# %% Establishments and visits
clean_establishments = []
for row in establishments:
    item = dict(row)
    item["est_id"] = clean_id(row["est_id"])
    item["name"] = " ".join(row["name"].split())
    item["borough"] = clean_borough(row["borough"])
    item["cuisine"] = clean_cuisine(row["cuisine"])
    item["zip_code"] = clean_zip(row["zip_code"])
    try:
        item["group_outlets"] = int(row["group_outlets"])
    except (ValueError, TypeError):
        item["group_outlets"] = None
    item["size_band"] = "Independent" if item["group_outlets"] == 1 else "Small group" if item["group_outlets"] and item["group_outlets"] <= 5 else "Chain" if item["group_outlets"] else "Unknown"
    item["zip_borough_mismatch"] = bool(item["zip_code"] and item["borough"] in BOROUGH_PREFIX and not item["zip_code"].startswith(BOROUGH_PREFIX[item["borough"]]))
    clean_establishments.append(item)
establishment_ids = {r["est_id"] for r in clean_establishments}

type_alias = {"cycle/initial":"Cycle / Initial","cycle / initial":"Cycle / Initial","cycle/re-inspection":"Cycle / Re-inspection","cycle / re-inspection":"Cycle / Re-inspection","pre-permit/initial":"Pre-permit / Initial","pre-permit / initial":"Pre-permit / Initial"}
action_alias = {"violations cited":"Violations cited","no violations cited":"No violations cited","closed by doh":"Closed by DOH","re-opened by doh":"Re-opened by DOH","reopened by doh":"Re-opened by DOH","establishment not yet inspected":"Establishment not yet inspected"}
clean_inspections = []
seen_ids = {}
seen_visit_tuples = set()
removed = {"duplicate_inspection_id":0,"placeholder":0,"orphan_establishment":0,"same_visit_new_id":0}
same_visit_duplicate_ids = set()
for row in inspections:
    inspection_id = clean_id(row["inspection_id"])
    if inspection_id in seen_ids:
        removed["duplicate_inspection_id"] += 1
        continue
    seen_ids[inspection_id] = row
    est_id = clean_id(row["est_id"])
    date = clean_date(row["inspection_date"])
    type_key = " ".join(row["inspection_type"].strip().lower().split())
    compact_type_key = type_key.replace(" ", "")
    inspection_type = type_alias.get(type_key, type_alias.get(compact_type_key, "Unknown"))
    action_key = " ".join(row["action"].strip().lower().split())
    action = action_alias.get(action_key, "Unknown")
    if date is None or action == "Establishment not yet inspected":
        removed["placeholder"] += 1
        continue
    if est_id not in establishment_ids:
        removed["orphan_establishment"] += 1
        continue
    visit_key = (est_id, date, inspection_type)
    if visit_key in seen_visit_tuples:
        removed["same_visit_new_id"] += 1
        same_visit_duplicate_ids.add(inspection_id)
        continue
    seen_visit_tuples.add(visit_key)
    item = dict(row)
    item.update({"inspection_id":inspection_id,"est_id":est_id,"inspection_date":date,"inspection_type":inspection_type,"action":action,"score":clean_score(row["score"]),"grade":clean_grade(row["grade"])})
    clean_inspections.append(item)

clean_violations = []
removed_violation_counts = {"all_invalid_visit_links":0,"duplicate_visit_rows":0,"raw_orphan_keys":0}
valid_inspection_ids = {r["inspection_id"] for r in clean_inspections}
raw_inspection_ids = {clean_id(r["inspection_id"]) for r in inspections}
for row in violations:
    inspection_id = clean_id(row["inspection_id"])
    code = row["violation_code"].strip().upper()
    if inspection_id in same_visit_duplicate_ids:
        removed_violation_counts["duplicate_visit_rows"] += 1
    if inspection_id not in valid_inspection_ids:
        removed_violation_counts["all_invalid_visit_links"] += 1
        if inspection_id not in raw_inspection_ids:
            removed_violation_counts["raw_orphan_keys"] += 1
        continue
    clean_violations.append({**row,"inspection_id":inspection_id,"violation_code":code if code in code_lookup else "UNK","unknown_code_flag":code not in code_lookup})

# Reconcile visit scores from known violation points; never silently assign points to 99Z.
points_by_visit = {}
unknown_code_visits = set()
citations_by_visit = {}
critical_by_visit = {}
for row in clean_violations:
    visit = row["inspection_id"]
    citations_by_visit[visit] = citations_by_visit.get(visit, 0) + 1
    if row["unknown_code_flag"]:
        unknown_code_visits.add(visit)
    else:
        points_by_visit[visit] = points_by_visit.get(visit, 0) + code_lookup[row["violation_code"]]["points"]
        if code_lookup[row["violation_code"]]["critical"]:
            critical_by_visit[visit] = critical_by_visit.get(visit, 0) + 1
valid_mismatches = 0
score_repaired_from_points = 0
score_unresolved_unknown_code = 0
grade_derived_from_rule = 0
grade_unresolved = 0
for row in clean_inspections:
    visit = row["inspection_id"]
    recomputed = points_by_visit.get(visit, 0)
    recorded = row["score"]
    if visit in unknown_code_visits:
        if recorded is None:
            row["score"] = None
            row["score_source"] = "unscored_unknown_code"
            score_unresolved_unknown_code += 1
        else:
            row["score_source"] = "recorded_with_unknown_code"
    else:
        if recorded is not None and recorded != recomputed:
            valid_mismatches += 1
        if recorded is None or recorded != recomputed:
            score_repaired_from_points += 1
        row["score"] = recomputed
        row["score_source"] = "recomputed_mismatch" if recorded is not None and recorded != recomputed else "recomputed_untrusted" if recorded is None else "recomputed_or_verified"
    row["recomputed_score"] = recomputed
    row["violation_count"] = citations_by_visit.get(visit, 0)
    row["critical_count"] = critical_by_visit.get(visit, 0)
    if row["grade"] is None:
        if row["inspection_type"] == "Pre-permit / Initial":
            row["grade"] = "N"
        elif row["inspection_type"] == "Cycle / Initial" and row["score"] is not None and row["score"] >= 14:
            row["grade"] = "Pending"
        elif row["score"] is None:
            row["grade"] = "Missing"
        else:
            row["grade"] = "A" if row["score"] <= GRADE_A_MAX else "B" if row["score"] <= GRADE_B_MAX else "C"
        if row["grade"] == "Missing":
            grade_unresolved += 1
        else:
            grade_derived_from_rule += 1

print("\nCleaning report (repaired / failed):")
for field, counts in repair.items():
    print(f"{field:16s} repaired={counts['repaired']:5d} failed={counts['failed']:5d}")
print("ZIP-prefix mismatches retained as flags:",sum(1 for r in clean_establishments if r["zip_borough_mismatch"]))
print("Inspection rows removed:",removed)
print("Violation rows removed with duplicate visit IDs:",removed_violation_counts["duplicate_visit_rows"])
print("All violation rows linked to removed/nonexistent visits:",removed_violation_counts["all_invalid_visit_links"])
print("Raw orphan violation keys:",removed_violation_counts["raw_orphan_keys"])
print("Plausible recorded scores differing from complete point sums:",valid_mismatches)
print(f"Untrusted scores repaired from complete point sums={score_repaired_from_points}; unresolved due to unknown code={score_unresolved_unknown_code}")
print(f"Missing grades derived by visit rule={grade_derived_from_rule}; still Missing={grade_unresolved}")

# %% Sets, counters and nested dictionary
all_establishment_ids = {row["est_id"] for row in clean_establishments}
inspected_establishment_ids = {row["est_id"] for row in clean_inspections}
never_inspected = all_establishment_ids - inspected_establishment_ids
closed_ids = {row["est_id"] for row in clean_inspections if row["action"] == "Closed by DOH"}
reopened_ids = {row["est_id"] for row in clean_inspections if row["action"] == "Re-opened by DOH"}
closed_and_reopened = closed_ids & reopened_ids
closed_without_reopening = closed_ids - reopened_ids
print(f"Never inspected={len(never_inspected)}; closed={len(closed_ids)}; closed and reopened={len(closed_and_reopened)}; closed without recorded reopening={len(closed_without_reopening)}")

citation_counts = count_values(row["violation_code"] for row in clean_violations)
top_codes = sorted(citation_counts.items(), key=lambda pair:pair[1], reverse=True)[:10]
print("\nTop 10 cited codes:")
for code, count in top_codes:
    lookup = code_lookup[code]
    print(f"{code:4s} n={count:6,d} | {lookup['category']} | critical={lookup['critical']}")

borough_grade_counts = {}
establishment_by_id = {r["est_id"]:r for r in clean_establishments}
for row in clean_inspections:
    if row["inspection_type"] == "Cycle / Initial":
        borough = establishment_by_id[row["est_id"]]["borough"]
        grade = row["grade"]
        borough_grade_counts.setdefault(borough, {})[grade] = borough_grade_counts.setdefault(borough, {}).get(grade, 0) + 1
print("\nInitial inspection borough -> grade counts:", borough_grade_counts)

# %% Loops and rule-based labels
def grade_from_score(score):
    if score is None:
        return None
    if score <= GRADE_A_MAX:
        return "A"
    elif score <= GRADE_B_MAX:
        return "B"
    else:
        return "C"

def risk_label(record):
    if record["action"] == "Closed by DOH":
        return "Closed"
    elif record["inspection_type"] == "Pre-permit / Initial":
        return "Pre-permit"
    elif record["score"] is None:
        return "Unscored"
    elif record["score"] >= 28:
        return "High risk"
    elif record["score"] >= 14:
        return "Elevated risk"
    elif record["critical_count"] >= 3:
        return "Watch"
    else:
        return "Low risk"

for record in clean_inspections:
    record["risk_label"] = risk_label(record)
    record["grade_band_from_score"] = grade_from_score(record["score"])
risk_counts = count_values(row["risk_label"] for row in clean_inspections)
print("Risk labels:", risk_counts)
print("Thresholds: High risk >=28; Elevated risk 14-27; Low risk 0-13 with <3 critical citations; Watch = 0-13 with >=3 critical citations. Closure and pre-permit take precedence; missing score is Unscored.")

def inspect_name(name):
    upper_letters = ""
    for char in name:
        if char.isalpha():
            upper_letters += char
    words = name.split()
    all_caps = bool(upper_letters) and upper_letters.isupper()
    return {"name":name,"words":words,"letters":upper_letters,"all_caps":all_caps}

caps_examples = [inspect_name(row["name"]) for row in clean_establishments if inspect_name(row["name"])["all_caps"]][:5]
indexed_names = []
for idx in range(min(5, len(clean_establishments))):
    indexed_names.append(clean_establishments[idx]["name"])
ordered_visits = sorted(clean_inspections, key=lambda row:(row["inspection_date"], row["inspection_id"]))
scan_index = 0
first_50_plus = None
while scan_index < len(ordered_visits):
    visit = ordered_visits[scan_index]
    if visit["inspection_type"] != "Cycle / Initial" or visit["score"] is None:
        scan_index += 1
        continue
    if visit["score"] >= 50:
        first_50_plus = visit
        break
    scan_index += 1
print("ALL-CAPS business name examples:", caps_examples)
print("range() with index access, first names:", indexed_names)
print("First initial inspection scoring 50+ in date order:", None if first_50_plus is None else (first_50_plus["inspection_id"],first_50_plus["inspection_date"],first_50_plus["score"]))

# A-hand trace: three critical citations and a 10-point score take the nested Watch branch.
trace_record = {"action":"Violations cited","inspection_type":"Cycle / Initial","score":10,"critical_count":3}
print("Hand trace:", trace_record, "-> Closed? no -> Pre-permit? no -> score missing? no -> >=28? no -> >=14? no -> critical_count>=3? yes -> Watch")
assert risk_label(trace_record) == "Watch"
assert grade_from_score(None) is None and grade_from_score(13) == "A" and grade_from_score(14) == "B" and grade_from_score(28) == "C"

# %% Scope and refactor proof
outside_value = "visible inside a function unless shadowed"
def scope_example():
    local_value = "created inside scope_example"
    print("Inside function can read outer name:", outside_value)
    print("Inside function local name:", local_value)
    return local_value
def bad_reassign_global():
    try:
        outside_value += "!"
    except UnboundLocalError:
        print("Reassignment without global creates a local and raises UnboundLocalError")
local_result = scope_example()
bad_reassign_global()
try:
    print(local_value)
except NameError:
    print("Outside function, local_value raises NameError")
def reassign_global_correctly():
    global outside_value
    outside_value += " (reassigned with global)"
reassign_global_correctly()
print("Global after explicit global declaration:", outside_value)

names_for_count = [row["borough"] for row in clean_establishments]
manual_counter = count_values(names_for_count)
counter_reference = dict(Counter(names_for_count))
assert manual_counter == counter_reference
print("Refactor proof passed: reusable count_values matches Counter on borough counts.")
print("The helper avoids duplicated counting loops and makes the counting rule reusable; the assert confirms its output is unchanged.")

# Structure note: lists of dictionaries keep rows mutable and readable; tuple visit keys are immutable hashable set keys;
# sets provide unique membership/algebra; dictionaries and nested dictionaries are mutable lookups/aggregates.
