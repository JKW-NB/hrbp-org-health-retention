import json
import os

OUT_DIR = r"D:\Projects\HRBP\project1_org_health"
JSON_PATH = os.path.join(OUT_DIR, "data", "analysis_results.json")
CHART_DIR = os.path.join(OUT_DIR, "output", "charts")
os.makedirs(CHART_DIR, exist_ok=True)

with open(JSON_PATH, "r", encoding="utf-8") as f:
    res = json.load(f)

FONT = "Microsoft YaHei, PingFang SC, Segoe UI, Arial, sans-serif"
NAVY = "#1B365D"
SLATE = "#4A607A"
MUTED = "#94A3B8"
LIGHT_BG = "#F8FAFC"
GRID = "#E2E8F0"
CORAL = "#D94848"
AMBER = "#E68A00"
TEAL = "#1F8A70"
BLUE = "#2B6CB0"


def save_svg(filename, svg_str):
    path = os.path.join(CHART_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg_str)
    return path


# ---------------------------------------------------------------------------
# Chart 1: JobRole Attrition Rate Horizontal Bar (Highlighting Sales Rep 39.3%)
# ---------------------------------------------------------------------------
def make_chart1():
    roles = res["by_jobrole"]
    role_cn = {
        "Sales Representative": "一线销售代表 (Sales Rep)",
        "Laboratory Technician": "研发实验技师 (Lab Tech)",
        "Human Resources": "人力资源专员 (HR)",
        "Sales Executive": "区域销售主管 (Sales Exec)",
        "Research Scientist": "研发科学家 (Scientist)",
        "Manufacturing Director": "制造总监 (Mfg Dir)",
        "Healthcare Representative": "大客户代表 (Healthcare Rep)",
        "Manager": "部门经理 (Manager)",
        "Research Director": "研发总监 (R&D Dir)",
    }
    w, h = 860, 470
    left, right, top, bottom = 240, 80, 88, 52
    pw = w - left - right
    max_val = 45.0
    row_h = (h - top - bottom) / len(roles)
    avg_x = left + (16.12 / max_val) * pw

    bars = []
    for i, r in enumerate(roles):
        y = top + i * row_h + 7
        bh = row_h - 14
        rate = r["attrition_rate"]
        bw = (rate / max_val) * pw
        color = CORAL if rate >= 25 else (AMBER if rate >= 17 else SLATE)
        label = role_cn.get(r["group"], r["group"])
        bars.append(
            f'<text x="{left-12}" y="{y+bh/2+5:.1f}" text-anchor="end" font-size="13" fill="#1E293B" font-weight="{"700" if rate>=23 else "400"}">{label}</text>'
            f'<rect x="{left}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="4" fill="{color}"/>'
            f'<text x="{left+bw+8:.1f}" y="{y+bh/2+5:.1f}" font-size="13" font-weight="700" fill="{color}">{rate:.1f}%</text>'
            f'<text x="{left+bw+56:.1f}" y="{y+bh/2+5:.1f}" font-size="11" fill="#64748B">(离职 {r["leavers"]}/{r["n"]}人)</text>'
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" style="background:#FFFFFF;font-family:{FONT};">
  <text x="28" y="34" font-size="19" font-weight="700" fill="{NAVY}">一线销售代表离职率高达 39.3%，为公司均值的 2.4 倍</text>
  <text x="28" y="58" font-size="12.5" fill="#64748B">各岗位年度离职率分布（清洗后样本 N=1,470，虚线为全公司均值 16.1%，卡方检验 p &lt; 0.001）</text>
  <line x1="{avg_x:.1f}" y1="{top-10}" x2="{avg_x:.1f}" y2="{h-bottom+6}" stroke="{NAVY}" stroke-width="1.5" stroke-dasharray="5,4"/>
  <text x="{avg_x+6:.1f}" y="{top-14}" font-size="11.5" font-weight="700" fill="{NAVY}">全公司均值 16.1%</text>
  {"".join(bars)}
  <text x="28" y="{h-14}" font-size="11" fill="#94A3B8">数据来源：HR_Analytics.csv（去重清洗后 N=1,470）｜口径：年度离职率 = 离职人数 / 岗位总人数</text>
</svg>'''
    return save_svg("01_jobrole_attrition.svg", svg)


# ---------------------------------------------------------------------------
# Chart 2: Department x OverTime & BusinessTravel (Business Line Heterogeneity)
# ---------------------------------------------------------------------------
def make_chart2():
    # Build lookup
    ot_map = {(x["Department"], x["OverTime"]): x["attrition_rate"] for x in res["dept_overtime"]}
    tr_map = {(x["Department"], x["BusinessTravel"]): x["attrition_rate"] for x in res["dept_travel"]}

    depts = [("Sales", "销售部门 (Sales)"), ("Research & Development", "产研部门 (R&D)"), ("Human Resources", "人力部门 (HR)")]
    w, h = 860, 420
    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" style="background:#FFFFFF;font-family:{FONT};">',
        f'<text x="28" y="34" font-size="19" font-weight="700" fill="{NAVY}">加班与高频出差是核心推手：销售加班离职率 37.5%，出差达 33.3%</text>',
        f'<text x="28" y="58" font-size="12.5" fill="#64748B">左图：分部门×加班离职率对比（χ²=89.0, p&lt;0.001）｜右图：分部门×出差频率离职率对比（χ²=24.2, p&lt;0.001）</text>',
    ]

    # Left panel: OverTime
    lx, ly, lw, lh = 52, 105, 355, 240
    max_y = 45.0
    svg_parts.append(f'<text x="{lx}" y="{ly-14}" font-size="14" font-weight="700" fill="{NAVY}">A. 加班维度（OverTime）</text>')
    # Legend left
    svg_parts.append(f'<rect x="{lx+185}" y="{ly-24}" width="12" height="12" rx="2" fill="{MUTED}"/><text x="{lx+202}" y="{ly-14}" font-size="11.5" fill="#475569">不加班</text>')
    svg_parts.append(f'<rect x="{lx+255}" y="{ly-24}" width="12" height="12" rx="2" fill="{CORAL}"/><text x="{lx+272}" y="{ly-14}" font-size="11.5" fill="#475569">常态加班</text>')

    for tick in [0, 15, 30, 45]:
        ty = ly + lh - (tick / max_y) * lh
        svg_parts.append(f'<line x1="{lx}" y1="{ty:.1f}" x2="{lx+lw}" y2="{ty:.1f}" stroke="{GRID}" stroke-width="1"/>')
        svg_parts.append(f'<text x="{lx-8}" y="{ty+4:.1f}" text-anchor="end" font-size="11" fill="#64748B">{tick}%</text>')

    grp_w = lw / 3
    for i, (dk, dlabel) in enumerate(depts):
        gx = lx + i * grp_w + 22
        v_no = ot_map.get((dk, "No"), 0)
        v_yes = ot_map.get((dk, "Yes"), 0)
        h_no = (v_no / max_y) * lh
        h_yes = (v_yes / max_y) * lh
        svg_parts.append(f'<rect x="{gx:.1f}" y="{ly+lh-h_no:.1f}" width="32" height="{h_no:.1f}" rx="3" fill="{MUTED}"/>')
        svg_parts.append(f'<text x="{gx+16:.1f}" y="{ly+lh-h_no-6:.1f}" text-anchor="middle" font-size="11.5" font-weight="600" fill="#475569">{v_no:.1f}%</text>')
        svg_parts.append(f'<rect x="{gx+38:.1f}" y="{ly+lh-h_yes:.1f}" width="32" height="{h_yes:.1f}" rx="3" fill="{CORAL}"/>')
        svg_parts.append(f'<text x="{gx+54:.1f}" y="{ly+lh-h_yes-6:.1f}" text-anchor="middle" font-size="12" font-weight="700" fill="{CORAL}">{v_yes:.1f}%</text>')
        svg_parts.append(f'<text x="{gx+35:.1f}" y="{ly+lh+20}" text-anchor="middle" font-size="12" fill="#1E293B">{dlabel.split(" ")[0]}</text>')

    # Right panel: BusinessTravel (Sales & R&D focus)
    rx, ry, rw, rh = 468, 105, 360, 240
    svg_parts.append(f'<text x="{rx}" y="{ry-14}" font-size="14" font-weight="700" fill="{NAVY}">B. 出差维度（BusinessTravel）</text>')
    svg_parts.append(f'<rect x="{rx+180}" y="{ry-24}" width="10" height="10" rx="2" fill="{TEAL}"/><text x="{rx+194}" y="{ry-15}" font-size="11" fill="#475569">不出差</text>')
    svg_parts.append(f'<rect x="{rx+238}" y="{ry-24}" width="10" height="10" rx="2" fill="{AMBER}"/><text x="{rx+252}" y="{ry-15}" font-size="11" fill="#475569">偶尔</text>')
    svg_parts.append(f'<rect x="{rx+286}" y="{ry-24}" width="10" height="10" rx="2" fill="{CORAL}"/><text x="{rx+300}" y="{ry-15}" font-size="11" fill="#475569">频繁</text>')

    for tick in [0, 15, 30, 45]:
        ty = ry + rh - (tick / max_y) * rh
        svg_parts.append(f'<line x1="{rx}" y1="{ty:.1f}" x2="{rx+rw}" y2="{ty:.1f}" stroke="{GRID}" stroke-width="1"/>')
        svg_parts.append(f'<text x="{rx-8}" y="{ty+4:.1f}" text-anchor="end" font-size="11" fill="#64748B">{tick}%</text>')

    for i, (dk, dlabel) in enumerate(depts[:2]):  # Focus on Sales & R&D (HR Non-Travel n=6 too small)
        gx = rx + i * 175 + 28
        vals = [
            (tr_map.get((dk, "Non-Travel"), 0), TEAL),
            (tr_map.get((dk, "Travel_Rarely"), 0), AMBER),
            (tr_map.get((dk, "Travel_Frequently"), 0), CORAL),
        ]
        for j, (v, col) in enumerate(vals):
            bx = gx + j * 38
            bh = (v / max_y) * rh
            svg_parts.append(f'<rect x="{bx:.1f}" y="{ry+rh-bh:.1f}" width="30" height="{bh:.1f}" rx="3" fill="{col}"/>')
            svg_parts.append(f'<text x="{bx+15:.1f}" y="{ry+rh-bh-6:.1f}" text-anchor="middle" font-size="11.5" font-weight="700" fill="{col}">{v:.1f}%</text>')
        svg_parts.append(f'<text x="{gx+52:.1f}" y="{ry+rh+20}" text-anchor="middle" font-size="12.5" font-weight="600" fill="#1E293B">{dlabel}</text>')

    svg_parts.append(f'<text x="28" y="{h-14}" font-size="11" fill="#94A3B8">注：右图聚焦核心业务线（销售 N=446、产研 N=961），HR 部门不出差样本仅 6 人故未单列展示</text>')
    svg_parts.append('</svg>')
    return save_svg("02_dept_overtime_travel.svg", "\n".join(svg_parts))


# ---------------------------------------------------------------------------
# Chart 3: Tenure Cliff (0-1yr = 34.9%)
# ---------------------------------------------------------------------------
def make_chart3():
    tenure = res["by_tenure"]
    w, h = 860, 400
    left, right, top, bottom = 70, 50, 95, 72
    pw, ph = w - left - right, h - top - bottom
    max_y = 42.0

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" style="background:#FFFFFF;font-family:{FONT};">',
        f'<text x="28" y="34" font-size="19" font-weight="700" fill="{NAVY}">存在显著“新人融入悬崖”：入职 0–1 年离职率高达 34.9%</text>',
        f'<text x="28" y="58" font-size="12.5" fill="#64748B">员工司龄分段离职率走势（N=1,470，χ²=75.6, p&lt;0.001；入职满 2 年后流失率断崖式下降至 18.4%）</text>',
    ]

    for tick in [0, 10, 20, 30, 40]:
        ty = top + ph - (tick / max_y) * ph
        parts.append(f'<line x1="{left}" y1="{ty:.1f}" x2="{left+pw}" y2="{ty:.1f}" stroke="{GRID}" stroke-width="1"/>')
        parts.append(f'<text x="{left-10}" y="{ty+4:.1f}" text-anchor="end" font-size="11.5" fill="#64748B">{tick}%</text>')

    step = pw / len(tenure)
    pts = []
    for i, t in enumerate(tenure):
        cx = left + i * step + step / 2
        rate = t["attrition_rate"]
        cy = top + ph - (rate / max_y) * ph
        bw = 66
        col = CORAL if i == 0 else (AMBER if i == 1 else BLUE)
        parts.append(f'<rect x="{cx-bw/2:.1f}" y="{cy:.1f}" width="{bw}" height="{top+ph-cy:.1f}" rx="4" fill="{col}" opacity="0.88"/>')
        parts.append(f'<text x="{cx:.1f}" y="{cy-10:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="{col}">{rate:.1f}%</text>')
        parts.append(f'<text x="{cx:.1f}" y="{top+ph+22}" text-anchor="middle" font-size="12.5" font-weight="600" fill="#1E293B">{t["group"]}</text>')
        parts.append(f'<text x="{cx:.1f}" y="{top+ph+40}" text-anchor="middle" font-size="11" fill="#64748B">离职 {t["leavers"]}/{t["n"]}人</text>')
        pts.append(f"{cx:.1f},{cy:.1f}")

    # Highlight annotation box
    parts.append(f'<rect x="330" y="92" width="460" height="54" rx="6" fill="#FEF2F2" stroke="#FECACA" stroke-width="1"/>')
    parts.append(f'<text x="346" y="114" font-size="12.5" font-weight="700" fill="{CORAL}">HRBP 核心诊断：招聘预期对齐与 90 天融入体系缺位</text>')
    parts.append(f'<text x="346" y="134" font-size="11.5" fill="#7F1D1D">仅占全员 14.6% 的 0–1 年新人贡献了全公司 31.6%（75/237）的离职人数。</text>')
    parts.append(f'<text x="28" y="{h-12}" font-size="11" fill="#94A3B8">数据来源：HR_Analytics.csv（N=1,470）｜建议重点建立试用期 30-60-90 天导师制与访谈预警</text>')
    parts.append('</svg>')
    return save_svg("03_tenure_cliff.svg", "\n".join(parts))


# ---------------------------------------------------------------------------
# Chart 4: Confounder Check (StockOptionLevel x MaritalStatus)
# ---------------------------------------------------------------------------
def make_chart4():
    sm = {(x["MaritalStatus"], x["StockOptionLevel"]): (x["attrition_rate"], x["n"]) for x in res["stock_marital"]}
    w, h = 860, 415
    left, right, top, bottom = 75, 45, 98, 70
    pw, ph = w - left - right, h - top - bottom
    max_y = 42.0

    groups = [
        ("Single (未婚)", "Single", ["0"]),
        ("Married (已婚)", "Married", ["0", "1", "2", "3"]),
        ("Divorced (离异)", "Divorced", ["0", "1", "2", "3"]),
    ]
    colors = {"0": CORAL, "1": TEAL, "2": "#0F766E", "3": AMBER}

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" style="background:#FFFFFF;font-family:{FONT};">',
        f'<text x="28" y="34" font-size="19" font-weight="700" fill="{NAVY}">拆穿“单身易离职”假象：真正起留存作用的是长期激励（期权）</text>',
        f'<text x="28" y="58" font-size="12.5" fill="#64748B">婚姻状况 × 股票期权等级（StockOptionLevel）交叉诊断｜所有未婚员工均为 0 期权，已婚/离异 0 期权离职率同样超 20%</text>',
    ]
    # Legend
    leg_items = [("0", "无期权 (Level 0)"), ("1", "1级期权"), ("2", "2级期权"), ("3", "3级期权")]
    lx_cur = 28
    for k, lbl in leg_items:
        parts.append(f'<rect x="{lx_cur}" y="72" width="12" height="12" rx="2" fill="{colors[k]}"/><text x="{lx_cur+17}" y="82" font-size="11.5" fill="#334155">{lbl}</text>')
        lx_cur += 120 if k == "0" else 88

    for tick in [0, 10, 20, 30, 40]:
        ty = top + ph - (tick / max_y) * ph
        parts.append(f'<line x1="{left}" y1="{ty:.1f}" x2="{left+pw}" y2="{ty:.1f}" stroke="{GRID}" stroke-width="1"/>')
        parts.append(f'<text x="{left-10}" y="{ty+4:.1f}" text-anchor="end" font-size="11.5" fill="#64748B">{tick}%</text>')

    x_offsets = [left + 50, left + 225, left + 495]
    for (glabel, gkey, lvls), gx in zip(groups, x_offsets):
        for j, lv in enumerate(lvls):
            rate, cnt = sm.get((gkey, lv), (0, 0))
            bx = gx + j * 54
            bh = (rate / max_y) * ph
            col = colors[lv]
            parts.append(f'<rect x="{bx:.1f}" y="{top+ph-bh:.1f}" width="40" height="{bh:.1f}" rx="3" fill="{col}"/>')
            parts.append(f'<text x="{bx+20:.1f}" y="{top+ph-bh-7:.1f}" text-anchor="middle" font-size="12" font-weight="700" fill="{col}">{rate:.1f}%</text>')
            parts.append(f'<text x="{bx+20:.1f}" y="{top+ph+16}" text-anchor="middle" font-size="10.5" fill="#64748B">L{lv} (n={cnt})</text>')
        center = gx + (len(lvls) * 54 - 14) / 2
        parts.append(f'<text x="{center:.1f}" y="{top+ph+38}" text-anchor="middle" font-size="13" font-weight="700" fill="{NAVY}">{glabel}</text>')

    # Callout box
    parts.append(f'<rect x="520" y="96" width="300" height="58" rx="6" fill="#F0FDF4" stroke="#BBF7D0" stroke-width="1"/>')
    parts.append(f'<text x="534" y="117" font-size="12" font-weight="700" fill="{TEAL}">长期激励杠杆：1–2级期权使流失率腰斩</text>')
    parts.append(f'<text x="534" y="137" font-size="11" fill="#14532D">已婚群体：0期权 20.3% → 1–2级期权 8.4%–9.5%</text>')
    parts.append(f'<text x="28" y="{h-12}" font-size="11" fill="#94A3B8">统计学洞察：控制期权变量后，未婚员工高流失实质反映了公司长期激励对年轻/未婚核心人才的覆盖盲区</text>')
    parts.append('</svg>')
    return save_svg("04_stock_marital_confounder.svg", "\n".join(parts))


# ---------------------------------------------------------------------------
# Chart 5: Pareto High-Risk Cohorts & ROI Summary
# ---------------------------------------------------------------------------
def make_chart5():
    cohorts = res["cohort_stats"]
    roi = res["roi_model"]
    w, h = 860, 440
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" style="background:#FFFFFF;font-family:{FONT};">',
        f'<text x="28" y="34" font-size="19" font-weight="700" fill="{NAVY}">精准留存方案：锁定 39.5% 高危人群，投入 $38.7 万撬动 344% ROI</text>',
        f'<text x="28" y="58" font-size="12.5" fill="#64748B">左图：三大高危靶点仅占 39.5% 编制却贡献 70.0% 离职人数｜右图：针对性干预的年度成本与收益测算（保守降幅 25–30%）</text>',
    ]

    # Left: Cohort horizontal stacked comparison
    lx, ly = 32, 102
    parts.append(f'<text x="{lx}" y="{ly-10}" font-size="14" font-weight="700" fill="{NAVY}">A. 帕累托风险人群分层（N=1,470）</text>')
    short_names = [
        "C1 一线销售高危群",
        "C2 产研高压加班群",
        "C3 新人融入悬崖群",
        "C4 基层L1低薪群",
        "C5 其余稳态人群",
    ]
    bar_colors = [CORAL, "#E05A47", AMBER, SLATE, "#CBD5E1"]
    for i, (c, sn, col) in enumerate(zip(cohorts, short_names, bar_colors)):
        y = ly + 12 + i * 56
        parts.append(f'<text x="{lx}" y="{y+14}" font-size="12.5" font-weight="700" fill="#1E293B">{sn}</text>')
        parts.append(f'<text x="{lx+145}" y="{y+14}" font-size="11.5" fill="#64748B">离职率 {c["attrition_rate"]:.1f}%</text>')
        # Headcount share bar
        bw_hc = c["headcount_share"] * 3.4
        bw_lv = c["leaver_share"] * 3.4
        parts.append(f'<rect x="{lx}" y="{y+22}" width="{bw_hc:.1f}" height="10" rx="2" fill="#CBD5E1"/>')
        parts.append(f'<text x="{lx+bw_hc+6:.1f}" y="{y+31}" font-size="10.5" fill="#64748B">编制占 {c["headcount_share"]:.1f}%</text>')
        parts.append(f'<rect x="{lx}" y="{y+35}" width="{bw_lv:.1f}" height="12" rx="2" fill="{col}"/>')
        parts.append(f'<text x="{lx+bw_lv+6:.1f}" y="{y+45}" font-size="11" font-weight="700" fill="{col if i<3 else "#475569"}">离职占 {c["leaver_share"]:.1f}% ({c["leavers"]}人)</text>')

    # Right: ROI Bridge Cards
    rx, ry = 460, 102
    parts.append(f'<text x="{rx}" y="{ry-10}" font-size="14" font-weight="700" fill="{NAVY}">B. 12 个月留存干预 ROI 测算</text>')

    for i, iv in enumerate(roi["interventions"]):
        y = ry + 10 + i * 74
        parts.append(f'<rect x="{rx}" y="{y}" width="370" height="62" rx="6" fill="{LIGHT_BG}" stroke="{GRID}" stroke-width="1"/>')
        parts.append(f'<text x="{rx+14}" y="{y+22}" font-size="13" font-weight="700" fill="{NAVY}">{iv["cohort"]}</text>')
        parts.append(f'<text x="{rx+356}" y="{y+22}" text-anchor="end" font-size="13" font-weight="700" fill="{TEAL}">ROI +{iv["roi_pct"]:.0f}%</text>')
        parts.append(f'<text x="{rx+14}" y="{y+45}" font-size="11.5" fill="#475569">预计多留住 {iv["saved_hc"]} 人｜投入 ${iv["budget"]/10000:.1f}万 → 省替换成本 ${iv["savings"]/10000:.1f}万</text>')

    # Total ROI Summary Banner
    by = ry + 236
    parts.append(f'<rect x="{rx}" y="{by}" width="370" height="70" rx="8" fill="{NAVY}"/>')
    parts.append(f'<text x="{rx+16}" y="{by+26}" font-size="13.5" font-weight="700" fill="#FFFFFF">总计：投入 $38.7 万 → 净收益 $133.0 万（ROI 343.7%）</text>')
    parts.append(f'<text x="{rx+16}" y="{by+50}" font-size="12" fill="#CBD5E1">预计多留存 42 名骨干，全公司离职率由 16.12% 降至 13.27%</text>')
    parts.append(f'<text x="28" y="{h-12}" font-size="11" fill="#94A3B8">替换成本口径（SHRM 保守标准）：L1=6个月、L2=9个月、L3=12个月、L4–L5=18个月月薪；不含隐性业绩断档损失</text>')
    parts.append('</svg>')
    return save_svg("05_cohort_pareto_roi.svg", "\n".join(parts))


paths = [make_chart1(), make_chart2(), make_chart3(), make_chart4(), make_chart5()]

# ---------------------------------------------------------------------------
# Generate Executive One-Page Interactive HTML Preview Dashboard
# ---------------------------------------------------------------------------
svgs = {}
for p in paths:
    with open(p, "r", encoding="utf-8") as f:
        svgs[os.path.basename(p)] = f.read()

html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>HRBP 季度组织健康度诊断与核心人才留存方案（QBR 复盘）</title>
<style>
  body {{ margin:0; padding:32px; background:#F1F5F9; font-family:{FONT}; color:#1E293B; }}
  .container {{ max-width:960px; margin:0 auto; }}
  .hero {{ background:{NAVY}; color:#FFF; padding:32px 36px; border-radius:12px; margin-bottom:24px; }}
  .hero h1 {{ margin:0 0 8px 0; font-size:24px; }}
  .hero p {{ margin:0; color:#CBD5E1; font-size:14px; line-height:1.6; }}
  .kpi-grid {{ display:grid; grid-template-columns:repeat(4, 1fr); gap:16px; margin-bottom:24px; }}
  .kpi {{ background:#FFF; padding:20px; border-radius:10px; box-shadow:0 1px 3px rgba(0,0,0,0.06); border-top:4px solid {NAVY}; }}
  .kpi.alert {{ border-top-color:{CORAL}; }}
  .kpi.good {{ border-top-color:{TEAL}; }}
  .kpi .lbl {{ font-size:12px; color:#64748B; margin-bottom:6px; }}
  .kpi .val {{ font-size:26px; font-weight:700; color:#0F172A; }}
  .kpi .sub {{ font-size:11.5px; color:#64748B; margin-top:4px; }}
  .card {{ background:#FFF; padding:24px; border-radius:10px; box-shadow:0 1px 3px rgba(0,0,0,0.06); margin-bottom:20px; }}
  .card svg {{ width:100%; height:auto; display:block; }}
  .footer {{ text-align:center; font-size:12px; color:#64748B; margin-top:24px; }}
  @media print {{ body {{ background:#FFF; padding:0; }} .card {{ box-shadow:none; page-break-inside:avoid; }} }}
</style>
</head>
<body>
<div class="container">
  <div class="hero">
    <h1>组织健康度诊断与核心人才留存方案（HRBP 年度复盘）</h1>
    <p>面向业务一号位与管理层的组织诊断报告｜基于公开数据集 HR_Analytics.csv（清洗后 N=1,470）方法论实战演练</p>
  </div>
  <div class="kpi-grid">
    <div class="kpi">
      <div class="lbl">组织总人数 / 离职率</div>
      <div class="val">1,470 / 16.1%</div>
      <div class="sub">全年离职 237 人（去重清洗后）</div>
    </div>
    <div class="kpi alert">
      <div class="lbl">一线销售代表离职率</div>
      <div class="val" style="color:{CORAL};">39.3%</div>
      <div class="sub">全公司均值 2.4 倍（最高危岗位）</div>
    </div>
    <div class="kpi alert">
      <div class="lbl">年度隐性离职替换成本</div>
      <div class="val" style="color:{CORAL};">$1,146.5万</div>
      <div class="sub">占年度总薪资包（$1.15亿）10.0%</div>
    </div>
    <div class="kpi good">
      <div class="lbl">精准留存方案预期 ROI</div>
      <div class="val" style="color:{TEAL};">343.7%</div>
      <div class="sub">投入 $38.7万 → 净收益 $133.0万</div>
    </div>
  </div>
  <div class="card">{svgs["01_jobrole_attrition.svg"]}</div>
  <div class="card">{svgs["02_dept_overtime_travel.svg"]}</div>
  <div class="card">{svgs["03_tenure_cliff.svg"]}</div>
  <div class="card">{svgs["04_stock_marital_confounder.svg"]}</div>
  <div class="card">{svgs["05_cohort_pareto_roi.svg"]}</div>
  <div class="footer">HRBP People Analytics Portfolio · 王金凯 · 所有图表均为矢量 SVG，可直接拖入 PowerPoint 或浏览器打印导出 PDF</div>
</div>
</body>
</html>'''

dash_path = os.path.join(OUT_DIR, "output", "HRBP_Executive_Dashboard.html")
with open(dash_path, "w", encoding="utf-8") as f:
    f.write(html)

print("Generated 5 SVG charts + Executive HTML Dashboard:")
for p in paths:
    print("  -", p)
print("  -", dash_path)
