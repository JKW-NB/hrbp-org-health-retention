import csv
import json
import math
import os
import statistics
from collections import Counter, defaultdict

RAW_PATH = r"D:\Projects\HRBP\input\data1\HR_Analytics.csv"
OUT_DIR = r"D:\Projects\HRBP\project1_org_health"
DATA_DIR = os.path.join(OUT_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)
CLEAN_PATH = os.path.join(DATA_DIR, "hr_analytics_clean.csv")
JSON_PATH = os.path.join(DATA_DIR, "analysis_results.json")

# ---------------------------------------------------------------------------
# 1. Load & Clean Data
# ---------------------------------------------------------------------------
with open(RAW_PATH, "r", encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)
    raw_cols = reader.fieldnames
    raw_rows = list(reader)

cleaning_log = {
    "raw_rows": len(raw_rows),
    "raw_cols": len(raw_cols),
    "exact_duplicates": 0,
    "empid_duplicates_removed": 0,
    "travel_typo_fixed": 0,
    "missing_years_with_mgr": 0,
    "constant_cols_dropped": ["EmployeeCount", "Over18", "StandardHours"],
}

seen_tuples = set()
seen_empids = {}
clean_rows = []
dup_details = []

for idx, r in enumerate(raw_rows, start=1):
    t = tuple(r.values())
    if t in seen_tuples:
        cleaning_log["exact_duplicates"] += 1
    seen_tuples.add(t)

    emp_id = r["EmpID"].strip()
    if emp_id in seen_empids:
        cleaning_log["empid_duplicates_removed"] += 1
        dup_details.append({"emp_id": emp_id, "row_idx": idx})
        continue
    seen_empids[emp_id] = idx

    # Clean whitespace & known typo
    cr = {k: (v.strip() if v is not None else "") for k, v in r.items()}
    if cr["BusinessTravel"] == "TravelRarely":
        cr["BusinessTravel"] = "Travel_Rarely"
        cleaning_log["travel_typo_fixed"] += 1

    if cr["YearsWithCurrManager"] == "":
        cleaning_log["missing_years_with_mgr"] += 1

    for c in cleaning_log["constant_cols_dropped"]:
        cr.pop(c, None)

    # Derived HRBP analytical dimensions
    cr["AttritionFlag"] = 1 if cr["Attrition"] == "Yes" else 0
    yac = int(cr["YearsAtCompany"])
    if yac <= 1:
        cr["TenureBucket"] = "0-1年(融入期)"
    elif yac <= 3:
        cr["TenureBucket"] = "2-3年(成长期)"
    elif yac <= 5:
        cr["TenureBucket"] = "4-5年(骨干期)"
    elif yac <= 10:
        cr["TenureBucket"] = "6-10年(成熟期)"
    else:
        cr["TenureBucket"] = "10年以上(资深期)"

    yslp = int(cr["YearsSinceLastPromotion"])
    if yac < 2:
        cr["PromoStagnation"] = "司龄<2年(不适用)"
    elif yslp == 0:
        cr["PromoStagnation"] = "当年晋升(0年)"
    elif yslp <= 2:
        cr["PromoStagnation"] = "近期晋升(1-2年)"
    elif yslp <= 4:
        cr["PromoStagnation"] = "中度停滞(3-4年)"
    else:
        cr["PromoStagnation"] = "长期停滞(5年+)"

    clean_rows.append(cr)

cleaning_log["clean_rows"] = len(clean_rows)
cleaning_log["clean_cols"] = len(clean_rows[0])

# Save cleaned CSV
out_fields = list(clean_rows[0].keys())
with open(CLEAN_PATH, "w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=out_fields)
    writer.writeheader()
    writer.writerows(clean_rows)

# ---------------------------------------------------------------------------
# 2. Statistical Helpers (pure Python)
# ---------------------------------------------------------------------------
def chi2_2xk(rows, group_col, target_col="AttritionFlag"):
    """Pearson Chi-square statistic and p-value approximation (for df=1..10)."""
    groups = defaultdict(lambda: [0, 0])
    for r in rows:
        g = r[group_col]
        t = int(r[target_col])
        groups[g][t] += 1
    total = len(rows)
    total_pos = sum(v[1] for v in groups.values())
    total_neg = total - total_pos
    chi2 = 0.0
    for g, (neg, pos) in groups.items():
        n = neg + pos
        e_neg = n * total_neg / total
        e_pos = n * total_pos / total
        if e_neg > 0:
            chi2 += (neg - e_neg) ** 2 / e_neg
        if e_pos > 0:
            chi2 += (pos - e_pos) ** 2 / e_pos
    df = len(groups) - 1
    # Upper tail p-value via regularized gamma Q(df/2, chi2/2)
    p = gammaincc(df / 2.0, chi2 / 2.0) if df > 0 else 1.0
    return round(chi2, 2), df, p

def gammaincc(a, x):
    """Complementary incomplete gamma function Q(a, x) for chi-square p-value."""
    if x <= 0:
        return 1.0
    if x < a + 1.0:
        # Series representation for P(a, x), return 1 - P
        ap = a
        term = 1.0 / a
        s = term
        for _ in range(200):
            ap += 1.0
            term *= x / ap
            s += term
            if abs(term) < abs(s) * 1e-12:
                break
        p_val = s * math.exp(-x + a * math.log(x) - math.lgamma(a))
        return max(0.0, min(1.0, 1.0 - p_val))
    else:
        # Continued fraction for Q(a, x)
        b = x + 1.0 - a
        c = 1e30
        d = 1.0 / b
        h = d
        for i in range(1, 200):
            an = -i * (i - a)
            b += 2.0
            d = an * d + b
            if abs(d) < 1e-30:
                d = 1e-30
            c = b + an / c
            if abs(c) < 1e-30:
                c = 1e-30
            d = 1.0 / d
            delta = d * c
            h *= delta
            if abs(delta - 1.0) < 1e-12:
                break
        q_val = math.exp(-x + a * math.log(x) - math.lgamma(a)) * h
        return max(0.0, min(1.0, q_val))

def welch_t_test(xs, ys):
    n1, n2 = len(xs), len(ys)
    m1, m2 = statistics.mean(xs), statistics.mean(ys)
    v1, v2 = statistics.variance(xs), statistics.variance(ys)
    se = math.sqrt(v1 / n1 + v2 / n2)
    t = (m1 - m2) / se if se > 0 else 0.0
    # Normal approx for large sample p-value
    p = math.erfc(abs(t) / math.sqrt(2.0))
    return round(m1, 1), round(m2, 1), round(t, 2), p

def group_summary(rows, col, order=None):
    buckets = defaultdict(list)
    for r in rows:
        buckets[r[col]].append(r)
    keys = order if order else sorted(
        buckets.keys(),
        key=lambda k: sum(x["AttritionFlag"] for x in buckets[k]) / len(buckets[k]),
        reverse=True,
    )
    out = []
    for k in keys:
        if k not in buckets:
            continue
        sub = buckets[k]
        n = len(sub)
        leavers = sum(x["AttritionFlag"] for x in sub)
        incomes = [int(x["MonthlyIncome"]) for x in sub]
        leaver_incomes = [int(x["MonthlyIncome"]) for x in sub if x["AttritionFlag"] == 1]
        stayer_incomes = [int(x["MonthlyIncome"]) for x in sub if x["AttritionFlag"] == 0]
        out.append({
            "group": k,
            "n": n,
            "leavers": leavers,
            "attrition_rate": round(leavers / n * 100, 1),
            "avg_income": round(statistics.mean(incomes), 0),
            "median_income": round(statistics.median(incomes), 0),
            "leaver_avg_income": round(statistics.mean(leaver_incomes), 0) if leaver_incomes else None,
            "stayer_avg_income": round(statistics.mean(stayer_incomes), 0) if stayer_incomes else None,
        })
    return out

def cross_tab(rows, col1, col2):
    buckets = defaultdict(list)
    for r in rows:
        buckets[(r[col1], r[col2])].append(r)
    res = []
    for (k1, k2), sub in sorted(buckets.items()):
        n = len(sub)
        leavers = sum(x["AttritionFlag"] for x in sub)
        res.append({
            col1: k1,
            col2: k2,
            "n": n,
            "leavers": leavers,
            "attrition_rate": round(leavers / n * 100, 1),
        })
    return res

# ---------------------------------------------------------------------------
# 3. Deep HRBP 5-Lens Diagnostic Analysis
# ---------------------------------------------------------------------------
N = len(clean_rows)
LEAVERS = sum(r["AttritionFlag"] for r in clean_rows)
OVERALL_RATE = round(LEAVERS / N * 100, 2)
TOTAL_MONTHLY_PAYROLL = sum(int(r["MonthlyIncome"]) for r in clean_rows)
ANNUAL_PAYROLL = TOTAL_MONTHLY_PAYROLL * 12

# Replacement cost multipliers by JobLevel (SHRM / Gallup conservative HR benchmark)
# Level 1 (Entry): 0.5x annual salary (6 months); Level 2 (Mid): 0.75x (9 months);
# Level 3 (Senior/Lead): 1.0x (12 months); Level 4-5 (Manager/Director): 1.5x (18 months)
COST_MULT = {1: 6, 2: 9, 3: 12, 4: 18, 5: 18}  # in months of MonthlyIncome

cost_by_dept = defaultdict(lambda: {"leavers": 0, "cost": 0, "payroll": 0, "headcount": 0})
cost_by_role = defaultdict(lambda: {"leavers": 0, "cost": 0, "headcount": 0, "dept": ""})
cost_by_level = defaultdict(lambda: {"leavers": 0, "cost": 0, "headcount": 0})
total_replacement_cost = 0

for r in clean_rows:
    lvl = int(r["JobLevel"])
    inc = int(r["MonthlyIncome"])
    dept = r["Department"]
    role = r["JobRole"]
    cost_by_dept[dept]["headcount"] += 1
    cost_by_dept[dept]["payroll"] += inc * 12
    cost_by_role[role]["headcount"] += 1
    cost_by_role[role]["dept"] = dept
    cost_by_level[lvl]["headcount"] += 1
    if r["AttritionFlag"] == 1:
        c = inc * COST_MULT[lvl]
        total_replacement_cost += c
        cost_by_dept[dept]["leavers"] += 1
        cost_by_dept[dept]["cost"] += c
        cost_by_role[role]["leavers"] += 1
        cost_by_role[role]["cost"] += c
        cost_by_level[lvl]["leavers"] += 1
        cost_by_level[lvl]["cost"] += c

# Statistical Tests for key drivers
chi2_tests = {}
for col in ["Department", "JobRole", "OverTime", "BusinessTravel", "JobLevel",
            "StockOptionLevel", "MaritalStatus", "TenureBucket", "AgeGroup",
            "JobSatisfaction", "EnvironmentSatisfaction", "WorkLifeBalance",
            "JobInvolvement", "PerformanceRating"]:
    chi2, df, p = chi2_2xk(clean_rows, col)
    chi2_tests[col] = {"chi2": chi2, "df": df, "p_value": round(p, 6)}

# Continuous variable Welch t-tests (Leavers vs Stayers)
t_tests = {}
for col in ["MonthlyIncome", "Age", "TotalWorkingYears", "YearsAtCompany",
            "YearsInCurrentRole", "YearsSinceLastPromotion", "DistanceFromHome",
            "PercentSalaryHike", "TrainingTimesLastYear", "NumCompaniesWorked"]:
    xs = [float(r[col]) for r in clean_rows if r["AttritionFlag"] == 1]
    ys = [float(r[col]) for r in clean_rows if r["AttritionFlag"] == 0]
    m1, m2, t, p = welch_t_test(xs, ys)
    t_tests[col] = {"leaver_mean": m1, "stayer_mean": m2, "t_stat": t, "p_value": round(p, 6)}

# Confounder check: StockOptionLevel vs MaritalStatus
stock_marital = cross_tab(clean_rows, "MaritalStatus", "StockOptionLevel")

# Dept x OverTime and Dept x BusinessTravel
dept_overtime = cross_tab(clean_rows, "Department", "OverTime")
dept_travel = cross_tab(clean_rows, "Department", "BusinessTravel")
dept_tenure = cross_tab(clean_rows, "Department", "TenureBucket")
role_overtime = cross_tab(clean_rows, "JobRole", "OverTime")

# Salary gap within same JobLevel (Leavers vs Stayers)
level_salary_gap = []
for lvl in ["1", "2", "3", "4", "5"]:
    sub = [r for r in clean_rows if r["JobLevel"] == lvl]
    l_inc = [int(r["MonthlyIncome"]) for r in sub if r["AttritionFlag"] == 1]
    s_inc = [int(r["MonthlyIncome"]) for r in sub if r["AttritionFlag"] == 0]
    m_l = statistics.mean(l_inc) if l_inc else 0
    m_s = statistics.mean(s_inc) if s_inc else 0
    gap_pct = (m_l - m_s) / m_s * 100 if m_s else 0
    level_salary_gap.append({
        "JobLevel": f"L{lvl}",
        "n": len(sub),
        "leavers": len(l_inc),
        "attrition_rate": round(len(l_inc) / len(sub) * 100, 1),
        "leaver_avg_income": round(m_l, 0),
        "stayer_avg_income": round(m_s, 0),
        "gap_pct": round(gap_pct, 1),
    })

# PerformanceRating x PercentSalaryHike & Attrition
perf_summary = []
for pr in ["3", "4"]:
    sub = [r for r in clean_rows if r["PerformanceRating"] == pr]
    hikes = [int(r["PercentSalaryHike"]) for r in sub]
    leavers = sum(r["AttritionFlag"] for r in sub)
    perf_summary.append({
        "PerformanceRating": f"Rating {pr} ({'优秀' if pr=='4' else '达标'})",
        "n": len(sub),
        "share_pct": round(len(sub) / N * 100, 1),
        "avg_hike_pct": round(statistics.mean(hikes), 1),
        "min_hike": min(hikes),
        "max_hike": max(hikes),
        "attrition_rate": round(leavers / len(sub) * 100, 1),
    })

# High-Risk Cohort Segmentation (mutually exclusive priority cohorts for HRBP intervention)
cohorts = {
    "C1_一线销售高危群(Sales Rep或Sales加班)": [],
    "C2_产研高压加班群(R&D+OverTime)": [],
    "C3_新员工融入悬崖群(0-1年非上述)": [],
    "C4_基层低薪无期权群(L1且非上述)": [],
    "C5_其余稳态人群": [],
}
for r in clean_rows:
    dept = r["Department"]
    role = r["JobRole"]
    ot = r["OverTime"]
    yac = int(r["YearsAtCompany"])
    lvl = int(r["JobLevel"])
    if role == "Sales Representative" or (dept == "Sales" and ot == "Yes"):
        cohorts["C1_一线销售高危群(Sales Rep或Sales加班)"].append(r)
    elif dept == "Research & Development" and ot == "Yes":
        cohorts["C2_产研高压加班群(R&D+OverTime)"].append(r)
    elif yac <= 1:
        cohorts["C3_新员工融入悬崖群(0-1年非上述)"].append(r)
    elif lvl == 1:
        cohorts["C4_基层低薪无期权群(L1且非上述)"].append(r)
    else:
        cohorts["C5_其余稳态人群"].append(r)

cohort_stats = []
for name, sub in cohorts.items():
    n = len(sub)
    leavers = sum(x["AttritionFlag"] for x in sub)
    cost = sum(int(x["MonthlyIncome"]) * COST_MULT[int(x["JobLevel"])] for x in sub if x["AttritionFlag"] == 1)
    cohort_stats.append({
        "cohort": name,
        "n": n,
        "headcount_share": round(n / N * 100, 1),
        "leavers": leavers,
        "leaver_share": round(leavers / LEAVERS * 100, 1),
        "attrition_rate": round(leavers / n * 100, 1),
        "replacement_cost": cost,
        "cost_share": round(cost / total_replacement_cost * 100, 1),
    })

# ROI Simulation for 3 Targeted HRBP Interventions (12-month horizon)
# C1: Sales Rep / Sales OT (n=189, leavers=68): overtime cap/shift rotation + travel allowance + quarterly retention bonus
# Target: reduce attrition by 25% (save 17 leavers)
c1_rows = cohorts["C1_一线销售高危群(Sales Rep或Sales加班)"]
c1_leavers = [r for r in c1_rows if r["AttritionFlag"] == 1]
c1_avg_cost = statistics.mean(int(r["MonthlyIncome"]) * COST_MULT[int(r["JobLevel"])] for r in c1_leavers)
c1_saved_hc = round(len(c1_leavers) * 0.25)
c1_savings = round(c1_saved_hc * c1_avg_cost)
# Budget: $1,200/head/yr allowance & targeted retention pool for active C1 (~121 active) -> ~$145,000
c1_budget = 145000

# C2: R&D OverTime (n=271, leavers=74): workload balancing + project milestone bonus / comp-time + L1/L2 skill allowance
c2_rows = cohorts["C2_产研高压加班群(R&D+OverTime)"]
c2_leavers = [r for r in c2_rows if r["AttritionFlag"] == 1]
c2_avg_cost = statistics.mean(int(r["MonthlyIncome"]) * COST_MULT[int(r["JobLevel"])] for r in c2_leavers)
c2_saved_hc = round(len(c2_leavers) * 0.25)
c2_savings = round(c2_saved_hc * c2_avg_cost)
# Budget: $1,000/head/yr for active C2 (~197 active) -> ~$197,000
c2_budget = 197000

# C3: 0-1yr Onboarding Cliff (remaining n=115, leavers=30): 30-60-90 day buddy system + recruitment JD calibration
c3_rows = cohorts["C3_新员工融入悬崖群(0-1年非上述)"]
c3_leavers = [r for r in c3_rows if r["AttritionFlag"] == 1]
c3_avg_cost = statistics.mean(int(r["MonthlyIncome"]) * COST_MULT[int(r["JobLevel"])] for r in c3_leavers)
c3_saved_hc = round(len(c3_leavers) * 0.30)
c3_savings = round(c3_saved_hc * c3_avg_cost)
# Budget: mentor stipend + onboarding program ~$45,000/yr
c3_budget = 45000

total_budget = c1_budget + c2_budget + c3_budget
total_savings = c1_savings + c2_savings + c3_savings
net_benefit = total_savings - total_budget
roi_ratio = round(net_benefit / total_budget * 100, 1)

roi_model = {
    "assumptions": {
        "replacement_cost_months_by_level": COST_MULT,
        "conservative_reduction_targets": {"C1": "25%", "C2": "25%", "C3": "30%"},
    },
    "interventions": [
        {"cohort": "C1 一线销售攻坚包", "saved_hc": c1_saved_hc, "avg_unit_cost": round(c1_avg_cost), "savings": c1_savings, "budget": c1_budget, "roi_pct": round((c1_savings - c1_budget) / c1_budget * 100, 1)},
        {"cohort": "C2 产研减负与激励包", "saved_hc": c2_saved_hc, "avg_unit_cost": round(c2_avg_cost), "savings": c2_savings, "budget": c2_budget, "roi_pct": round((c2_savings - c2_budget) / c2_budget * 100, 1)},
        {"cohort": "C3 新人90天融入护航", "saved_hc": c3_saved_hc, "avg_unit_cost": round(c3_avg_cost), "savings": c3_savings, "budget": c3_budget, "roi_pct": round((c3_savings - c3_budget) / c3_budget * 100, 1)},
    ],
    "total_saved_hc": c1_saved_hc + c2_saved_hc + c3_saved_hc,
    "projected_new_attrition_rate": round((LEAVERS - (c1_saved_hc + c2_saved_hc + c3_saved_hc)) / N * 100, 2),
    "total_budget": total_budget,
    "total_savings": total_savings,
    "net_benefit": net_benefit,
    "roi_pct": roi_ratio,
}

results = {
    "cleaning_log": cleaning_log,
    "overview": {
        "headcount": N,
        "leavers": LEAVERS,
        "overall_attrition_rate": OVERALL_RATE,
        "annual_payroll": ANNUAL_PAYROLL,
        "total_replacement_cost": total_replacement_cost,
        "replacement_cost_pct_of_payroll": round(total_replacement_cost / ANNUAL_PAYROLL * 100, 2),
    },
    "by_department": group_summary(clean_rows, "Department"),
    "by_jobrole": group_summary(clean_rows, "JobRole"),
    "by_overtime": group_summary(clean_rows, "OverTime"),
    "by_travel": group_summary(clean_rows, "BusinessTravel"),
    "by_tenure": group_summary(clean_rows, "TenureBucket", order=[
        "0-1年(融入期)", "2-3年(成长期)", "4-5年(骨干期)", "6-10年(成熟期)", "10年以上(资深期)"
    ]),
    "by_promo_stagnation": group_summary(clean_rows, "PromoStagnation", order=[
        "司龄<2年(不适用)", "当年晋升(0年)", "近期晋升(1-2年)", "中度停滞(3-4年)", "长期停滞(5年+)"
    ]),
    "by_stock": group_summary(clean_rows, "StockOptionLevel", order=["0", "1", "2", "3"]),
    "by_marital": group_summary(clean_rows, "MaritalStatus"),
    "by_agegroup": group_summary(clean_rows, "AgeGroup", order=["18-25", "26-35", "36-45", "46-55", "55+"]),
    "cost_by_dept": dict(cost_by_dept),
    "cost_by_role": dict(cost_by_role),
    "level_salary_gap": level_salary_gap,
    "perf_summary": perf_summary,
    "dept_overtime": dept_overtime,
    "dept_travel": dept_travel,
    "dept_tenure": dept_tenure,
    "stock_marital": stock_marital,
    "cohort_stats": cohort_stats,
    "roi_model": roi_model,
    "chi2_tests": chi2_tests,
    "t_tests": t_tests,
}

with open(JSON_PATH, "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)

# Print clean console summary
print("=== CLEANING LOG ===")
print(json.dumps(cleaning_log, ensure_ascii=False, indent=2))
print("\n=== OVERVIEW ===")
print(json.dumps(results["overview"], ensure_ascii=False, indent=2))
print("\n=== DEPT x OVERTIME ===")
for x in dept_overtime:
    print(f"  {x['Department']:<24} | OT={x['OverTime']:<3} | n={x['n']:<4} | leavers={x['leavers']:<3} | rate={x['attrition_rate']:5.1f}%")
print("\n=== DEPT x TRAVEL ===")
for x in dept_travel:
    print(f"  {x['Department']:<24} | {x['BusinessTravel']:<18} | n={x['n']:<4} | leavers={x['leavers']:<3} | rate={x['attrition_rate']:5.1f}%")
print("\n=== TENURE BUCKETS ===")
for x in results["by_tenure"]:
    print(f"  {x['group']:<16} | n={x['n']:<4} | leavers={x['leavers']:<3} | rate={x['attrition_rate']:5.1f}%")
print("\n=== LEVEL SALARY GAP ===")
for x in level_salary_gap:
    print(f"  {x['JobLevel']} | n={x['n']:<4} | rate={x['attrition_rate']:5.1f}% | leaver=${x['leaver_avg_income']:.0f} vs stayer=${x['stayer_avg_income']:.0f} | gap={x['gap_pct']:+.1f}%")
print("\n=== STOCK x MARITAL (CONFOUNDER CHECK) ===")
for x in stock_marital:
    print(f"  {x['MaritalStatus']:<10} | Stock={x['StockOptionLevel']} | n={x['n']:<4} | leavers={x['leavers']:<3} | rate={x['attrition_rate']:5.1f}%")
print("\n=== PERFORMANCE x SALARY HIKE ===")
for x in perf_summary:
    print(f"  {x['PerformanceRating']} | n={x['n']} ({x['share_pct']}%) | avg_hike={x['avg_hike_pct']}% ({x['min_hike']}-{x['max_hike']}%) | attr={x['attrition_rate']}%")
print("\n=== HIGH-RISK COHORTS ===")
for x in cohort_stats:
    print(f"  {x['cohort']:<34} | n={x['n']:<4} ({x['headcount_share']:4.1f}%) | leavers={x['leavers']:<3} ({x['leaver_share']:4.1f}%) | rate={x['attrition_rate']:5.1f}% | cost=${x['replacement_cost']:,.0f} ({x['cost_share']:4.1f}%)")
print("\n=== ROI MODEL ===")
print(json.dumps(roi_model, ensure_ascii=False, indent=2))
print("\n=== TOP CHI-SQUARE SIGNIFICANCE ===")
for k, v in sorted(chi2_tests.items(), key=lambda kv: kv[1]["chi2"], reverse=True)[:10]:
    print(f"  {k:<24} | chi2={v['chi2']:7.2f} | df={v['df']} | p={v['p_value']}")
