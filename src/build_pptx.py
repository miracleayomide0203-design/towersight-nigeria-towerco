"""Build the 22-slide board deck (plum / pink, Century Gothic + Arial) with python-pptx.

Every number is read from reports/metrics.json, reports/model_metrics.json or reports/tables/*.csv.
Charts are native, editable PowerPoint charts; state maps are images drawn by src.build_maps.
Run:  python -m src.build_pptx
"""
from __future__ import annotations

import json

import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from src import config as C

HF, BF, W, H, TOTAL = "Century Gothic", "Arial", 13.333, 7.5, 24
rgb = lambda h: RGBColor.from_string(h.lstrip("#"))
PLUM, VIO, PINK, PINKL, LIL, INK, MUT, LINE = (rgb(x) for x in ("#2A0E5E", "#7C3AED", "#DB2777", "#FCE7F3", "#F5F0FD", "#2B1B47", "#6E6487", "#E6DDF5"))
WHITE, AMB, SKY, GRN, RED, SOFT = (rgb(x) for x in ("#FFFFFF", "#D97706", "#0284C7", "#16A34A", "#E11D48", "#D8C9F3"))
T = lambda n: pd.read_csv(C.TABLES / f"{n}.csv")
M = json.loads((C.OUT / "metrics.json").read_text())
MM = json.loads((C.OUT / "model_metrics.json").read_text())
MAP = lambda k: str(C.FIG / "maps" / f"{k}.png")
LG = json.loads((C.FIG / "maps" / "legend.json").read_text())
bn = lambda v: f"₦{v/1e9:,.1f}bn" if abs(v) < 1e11 else f"₦{v/1e9:,.0f}bn"
mn = lambda v: f"₦{v/1e6:,.1f}m"
ML = lambda m: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][int(m[5:7]) - 1] + " " + m[2:4]


def box(s, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=.12):
    b = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    b.shadow.inherit = False
    if fill is None: b.fill.background()
    else: b.fill.solid(); b.fill.fore_color.rgb = fill
    if line is None: b.line.fill.background()
    else: b.line.color.rgb = line; b.line.width = Pt(.75)
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE: b.adjustments[0] = radius
    return b


def text(s, x, y, w, h, t, size=14, bold=False, color=INK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, font=None, space=6):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, ln in enumerate(t if isinstance(t, list) else [t]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph(); p.alignment = align; p.space_after = Pt(space)
        for seg, b in (ln if isinstance(ln, list) else [(ln, bold)]):
            r = p.add_run(); r.text = seg; f = r.font
            f.size = Pt(size); f.bold = b; f.color.rgb = color; f.name = font or BF
    return tb


def frame(prs, n, kicker, title, sub=None, dark=False):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.background.fill; bg.solid(); bg.fore_color.rgb = PLUM if dark else WHITE
    if not dark:
        k = box(s, .55, .42, .25 + .095 * len(kicker), .32, fill=PINKL, radius=.5)
        text(s, .55, .42, .25 + .095 * len(kicker), .32, kicker.upper(), 10, True, PINK, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
        text(s, .55, .88, 12.2, .62, title, 24 if len(title) <= 70 else 21, True, PLUM, font=HF)
        if sub: text(s, .55, 1.5, 12.2, .4, sub, 13, False, MUT)
        c = box(s, .55, 6.98, .3, .3, fill=PLUM, shape=MSO_SHAPE.OVAL)
        text(s, .55, 6.98, .3, .3, "OO", 8, True, WHITE, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, HF)
        text(s, .95, 7.03, 4.5, .25, "Olumuyiwa Ayomide Olorunfemi", 10, True, PLUM)
        text(s, 5.2, 7.04, 5.9, .25, "Novacrest Towers Nigeria is fictional · site data synthetic", 9, False, MUT, PP_ALIGN.RIGHT)
        box(s, 11.55, 6.97, 1.23, .32, fill=LIL, radius=.5)
        text(s, 11.55, 6.97, 1.23, .32, f"{n:02d} / {TOTAL}", 10, True, VIO, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    return s


def stat(s, x, y, w, h, big, label, color=PLUM, fill=LIL, bsize=30):
    box(s, x, y, w, h, fill=fill)
    text(s, x + .22, y + .18, w - .4, .6, big, bsize, True, color, font=HF)
    text(s, x + .22, y + .2 + bsize / 52, w - .4, h - .3 - bsize / 52, label, 11.5, False, MUT)


def insight(s, x, y, w, h, title, body):
    box(s, x, y, w, h, fill=PLUM)
    text(s, x + .25, y + .2, w - .5, .4, title, 13, True, rgb("#FBCFE8"), font=HF)
    text(s, x + .25, y + .62, w - .5, h - .75, body, 12, False, WHITE, space=5)


def mapimg(s, key, x, y, w, note=None):
    s.shapes.add_picture(MAP(key), Inches(x), Inches(y), width=Inches(w))
    lg = LG[key]; yy = y + w * .82 + .05
    a, b = ("better", "worse") if lg["rev"] else ("lower", "higher")
    text(s, x, yy, w, .25, f"{lg['label']}: {lg['lo']} ({a}) → {lg['hi']} ({b})" + (f" · {note}" if note else ""), 9, False, MUT)


def statebars(s, st, col, x, y, w, h, color, fmt, label_fmt, n=8, asc=False, scale=1.0, title=None):
    d = st.dropna(subset=[col]).sort_values(col, ascending=asc).head(n)
    if title: text(s, x, y, w, .3, title, 13, True, PLUM, font=HF); y += .35; h -= .35
    ch = add_chart(s, XL_CHART_TYPE.BAR_CLUSTERED, d.state.tolist()[::-1], [(col, (d[col] * scale).round(4).tolist()[::-1])], x, y, w, h, [color], fmt=fmt, labels=True, label_fmt=label_fmt, gap=45)
    ch.value_axis.minimum_scale = 0


def style_chart(ch, legend=False, size=10):
    ch.font.size = Pt(size); ch.font.name = BF; ch.font.color.rgb = MUT
    ch.has_legend = legend; ch.has_title = False
    if legend:
        ch.legend.position = XL_LEGEND_POSITION.TOP; ch.legend.include_in_layout = False; ch.legend.font.size = Pt(size)
    try:
        va = ch.value_axis; va.has_major_gridlines = True; va.major_gridlines.format.line.color.rgb = LINE
        va.format.line.fill.background(); va.tick_labels.font.size = Pt(size)
        ca = ch.category_axis; ca.format.line.color.rgb = LINE; ca.tick_labels.font.size = Pt(size); ca.has_major_gridlines = False
    except Exception:
        pass
    return ch


def add_chart(s, kind, cats, series, x, y, w, h, colors, legend=False, fmt='#,##0', labels=False, label_fmt=None, gap=60, overlap=None):
    cd = CategoryChartData(); cd.categories = cats
    for n, v in series: cd.add_series(n, v)
    ch = s.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), cd).chart
    style_chart(ch, legend)
    ch.value_axis.tick_labels.number_format = fmt; ch.value_axis.tick_labels.number_format_is_linked = False
    for i, ser in enumerate(ch.series):
        c = colors[i % len(colors)]
        if kind in (XL_CHART_TYPE.LINE, XL_CHART_TYPE.LINE_MARKERS):
            ser.format.line.color.rgb = c; ser.format.line.width = Pt(2.5); ser.smooth = True
        else:
            ser.format.fill.solid(); ser.format.fill.fore_color.rgb = c
    if kind not in (XL_CHART_TYPE.LINE, XL_CHART_TYPE.LINE_MARKERS):
        ch.plots[0].gap_width = gap
        if overlap is not None: ch.plots[0].overlap = overlap
    if labels:
        pl = ch.plots[0]; pl.has_data_labels = True; dl = pl.data_labels
        dl.number_format = label_fmt or fmt; dl.number_format_is_linked = False; dl.font.size = Pt(10); dl.font.bold = True; dl.font.color.rgb = INK
        if kind in (XL_CHART_TYPE.BAR_CLUSTERED, XL_CHART_TYPE.COLUMN_CLUSTERED): dl.position = XL_LABEL_POSITION.OUTSIDE_END
    return ch


def tbl(s, x, y, w, cols, rows, widths=None, size=10.5, rh=.34):
    t = s.shapes.add_table(len(rows) + 1, len(cols), Inches(x), Inches(y), Inches(w), Inches(rh * (len(rows) + 1))).table
    widths = widths or [w / len(cols)] * len(cols)
    for j, (c, wd) in enumerate(zip(cols, widths)):
        t.columns[j].width = Inches(wd)
    for i, row in enumerate([cols] + rows):
        for j, v in enumerate(row):
            cell = t.cell(i, j); cell.text = str(v); cell.margin_left = cell.margin_right = Inches(.08)
            cell.fill.solid(); cell.fill.fore_color.rgb = PLUM if i == 0 else (LIL if i % 2 else WHITE)
            sv = str(v); num = i > 0 and j > 0 and len(sv) < 14 and (sv[:1].isdigit() or sv[:1] in "₦+-−" or sv.endswith("%"))
            p = cell.text_frame.paragraphs[0]; p.alignment = PP_ALIGN.RIGHT if num or (i == 0 and j > 0 and len(str(rows[0][j])) < 14 and str(rows[0][j])[:1] in "0123456789₦+-−" ) else PP_ALIGN.LEFT
            f = p.runs[0].font if p.runs else p.font
            f.size = Pt(size); f.name = BF; f.bold = i == 0; f.color.rgb = WHITE if i == 0 else INK
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    return t


def build():
    L, P, Hy, mmg = M["ltm"], M["prior"], M["hybrid"], MM["gen_failure"]["results"]["Gradient boosting"]
    st = T("by_state"); fz = T("fact_zone_month"); nw = T("network_month"); ten = T("fact_tenant_month")
    ltm = fz[fz.month >= "2026-01"]; agg = ltm.sum(numeric_only=True)
    av = fz.groupby("month")[["down_ch", "hours"]].sum(); av = (100 * (1 - av.down_ch / av.hours))
    prs = Presentation(); prs.slide_width, prs.slide_height = Inches(W), Inches(H)
    n = 0

    def nx():
        nonlocal n; n += 1; return n

    # 1 title
    s = frame(prs, nx(), "", "", dark=True)
    box(s, .7, .7, 3.9, .36, fill=rgb("#4A1D8C"), radius=.5)
    text(s, .7, .7, 3.9, .36, "TOWERCO COMMAND CENTRE · NIGERIA", 10, True, rgb("#FBCFE8"), PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    text(s, .7, 1.35, 6.6, 1.1, "TowerSight", 54, True, WHITE, font=HF)
    text(s, .7, 2.45, 6.3, 1.3, "Protecting tower margin against diesel, theft and downtime across 5,000 sites in all 36 states and the FCT", 18, False, rgb("#E9D5FF"))
    for i, (b, l) in enumerate([(bn(L["revenue"]), "lease revenue, 2026"), (f"{L['ebitda_margin_pct']:.1f}%", "EBITDA margin"), (f"{L['availability_pct']:.2f}%", "power availability")]):
        box(s, .7 + i * 2.1, 4.1, 1.95, 1.05, fill=rgb("#3B1675"))
        text(s, .85 + i * 2.1, 4.2, 1.7, .5, b, 20, True, WHITE, font=HF)
        text(s, .85 + i * 2.1, 4.68, 1.7, .4, l, 10.5, False, rgb("#D8C9F3"))
    text(s, .7, 5.65, 6.5, .35, "Olumuyiwa Ayomide Olorunfemi", 16, True, rgb("#FBCFE8"), font=HF)
    text(s, .7, 6.05, 6.5, .6, ["Novacrest Towers Nigeria is fictional. Site-level data is synthetic, anchored to public NBS, CBN and NCC figures. Jan 2024 – Dec 2026."], 10.5, False, rgb("#B9A6DD"))
    s.shapes.add_picture(MAP("margin"), Inches(7.35), Inches(1.0), width=Inches(5.6))
    text(s, 7.35, 5.75, 5.6, .3, "EBITDA margin by state, 2026 · darker = lower margin", 10, False, rgb("#B9A6DD"), PP_ALIGN.CENTER)

    # 2 context
    s = frame(prs, nx(), "The Nigerian reality", "Diesel, security and indexed leases decide towerco margins", "What the public record says, and what TowerSight is built to answer")
    facts = [("40m+ litres", "of diesel a month to power Nigeria's towers, by industry and regulator estimates (ALTON, NCC, AFC 2025)", VIO),
             ("40–50%", "of the large towercos' Nigerian sites are off-grid, so generators are the main power source (TowerXchange)", PINK),
             ("₦1,362 → ₦3,277", "NBS average diesel price per litre, Jan to May 2026: up 86% on May 2025", AMB),
             ("Diesel-indexed", "fee component added when MTN renewed its IHS leases to 2032 (Aug 2024), beside USD and NGN parts", SKY),
             ("CNII order", "June 2024 made damaging telecom infrastructure a crime, yet fibre cuts and site theft continued into 2025", RED)]
    for i, (b, l, c) in enumerate(facts):
        x = .55 + (i % 3) * 4.12; y = 2.15 + (i // 3) * 2.2
        box(s, x, y, 3.92, 2.0, fill=LIL)
        text(s, x + .25, y + .22, 3.5, .55, b, 22, True, c, font=HF)
        text(s, x + .25, y + .85, 3.45, 1.1, l, 12, False, INK)
    x, y = .55 + 2 * 4.12, 2.15 + 2.2
    box(s, x, y, 3.92, 2.0, fill=PLUM)
    text(s, x + .25, y + .22, 3.45, 1.7, [[("The question for the board: ", True), ("where is margin leaking, by state and by site, and which fixes pay back first?", False)]], 13, False, WHITE)

    # 3 platform
    s = frame(prs, nx(), "The platform", "TowerSight: ten views, one question each", "Raw site telemetry, fuel tickets, incidents and leases → cleaned SQL warehouse → models → dashboard, deck and Power BI")
    mods = [("Command centre", "Is the business making money, and where is it leaking?"), ("Site league", "Which towers make the money, and which lose it?"), ("Energy & diesel", "Where does power come from, and what does diesel cost us?"),
            ("Fuel integrity", "Which sites burn more diesel than their generators need?"), ("Uptime & SLA", "Where do we miss 99.95%, and what do credits cost?"),
            ("Outages & security", "Why do sites go down, and which states need guards?"), ("Tenancy & revenue", "Where can a second tenant lift margin?"), ("Board & cash", "What does each tower earn, and who pays late?"),
            ("Solar ROI", "Which sites should go hybrid first, and at what payback?"), ("Predictive & risk", "Which generators fail next month?")]
    for i, (a, b) in enumerate(mods):
        x = .55 + (i % 5) * 2.48; y = 2.2 + (i // 5) * 2.15
        box(s, x, y, 2.33, 1.95, fill=LIL if i % 2 == 0 else PINKL)
        box(s, x + .22, y + .22, .45, .45, fill=PLUM, shape=MSO_SHAPE.OVAL)
        text(s, x + .22, y + .22, .45, .45, f"{i+1}", 12, True, WHITE, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, HF)
        text(s, x + .22, y + .8, 2.0, .4, a, 13, True, PLUM, font=HF)
        text(s, x + .22, y + 1.2, 1.95, .7, b, 11, False, INK)
    text(s, .55, 6.5, 12.2, .3, "Maps appear only where location drives the decision (margin and security); everything else is ranked so the biggest problem reads first.", 11, False, MUT)

    # 4 exec summary
    s = frame(prs, nx(), "Executive summary", f"{L['ebitda_margin_pct']:.1f}% EBITDA margin in 2026, down from {P['ebitda_margin_pct']:.1f}%: diesel took the gain")
    for i, (b, l) in enumerate([(bn(L["revenue"]), f"lease revenue, +{100*(L['revenue']/P['revenue']-1):.1f}% on 2025"), (bn(L["diesel_cost"]), f"diesel bill, {L['diesel_share_of_opex_pct']:.0f}% of site opex"),
                                (bn(L["penalty"]), f"SLA credits: {L['breach_share_pct']:.1f}% of site-months under 99.95%"), (bn(L["unexplained_value"]), "diesel unexplained by generator run-hours")]):
        stat(s, .55 + i * 3.1, 1.75, 2.9, 1.45, b, l, PINK if i else PLUM)
    levers = [("1  Stop the fuel leak", f"A simple engineering rule catches {100*MM['theft']['results']['Engineering rule: >12% and >80 L unexplained (recommended)']['litres_caught_share']:.0f}% of stolen litres at {100*MM['theft']['results']['Engineering rule: >12% and >80 L unexplained (recommended)']['precision']:.0f}% precision. Start with vendors F and C."),
              ("2  Service generators on time", f"Sites that did under half their due services failed {100*T('genfail_by_pm_band').failure_rate.iloc[0]:.1f}% of months, against {100*T('genfail_by_pm_band').failure_rate.iloc[-1]:.1f}% on schedule."),
              ("3  Convert the next 500 sites to solar", f"{bn(Hy['top500_capex'])} capex, {bn(Hy['top500_npv'])} 8-year NPV, median payback {Hy['top500_median_payback']:.1f} years at ₦{Hy['fwd_price']:,.0f}/L.")]
    for i, (a, b) in enumerate(levers):
        box(s, .55 + i * 4.12, 3.5, 3.92, 2.2, fill=WHITE, line=LINE)
        text(s, .8 + i * 4.12, 3.72, 3.5, .4, a, 15, True, PLUM, font=HF)
        text(s, .8 + i * 4.12, 4.25, 3.45, 1.4, b, 12.5, False, INK)
    insight(s, .55, 5.9, 12.2, .9, "Why it matters", f"Every ₦100 on the litre costs about ₦{M['sensitivity_per_100']/1e9:.2f}bn a year after the diesel index passes {L['diesel_index_recovery_pct']:.0f}% of the bill to tenants.")

    # 5 map margin
    s = frame(prs, nx(), "Where the network stands", "Margin is weakest where security is worst and the grid is absent", "EBITDA margin by state, 2026")
    mapimg(s, "margin", .55, 1.95, 5.6)
    st2 = st.sort_values("margin_ltm")
    rows = [[r.state, r.zone, f"{r.margin_ltm:.1f}%", f"{r.avail_ltm:.2f}%", f"{r.litres_per_site_month:,.0f}"] for r in st2.head(6).itertuples()]
    text(s, 6.9, 1.95, 5.8, .3, "Lowest-margin states", 13, True, PLUM, font=HF)
    tbl(s, 6.9, 2.35, 5.85, ["State", "Zone", "Margin", "Uptime", "L/site/mo"], rows, [1.35, 1.45, 1.0, 1.05, 1.0])
    best = st2.tail(3).iloc[::-1]
    insight(s, 6.9, 5.0, 5.85, 1.75, "Read it like this", f"Best: {', '.join(f'{r.state} {r.margin_ltm:.0f}%' for r in best.itertuples())}. The worst states pair high diesel burn with theft and access denial, so the fix is security and power, not price.")

    # site league
    B = M["board"]; tp = T("board_top_sites"); bt = T("board_bottom_sites"); qq = T("board_quartiles"); tb = T("board_tenancy_economics")
    s = frame(prs, nx(), "Site league", f"The best 20% of towers earn {B['top20_ebitda_share']:.0f}% of EBITDA; {B['loss_sites']} sites lose money", "Best and worst sites by 2026 EBITDA, with the reason behind each")
    text(s, .55, 1.95, 6.0, .3, "Top 6 sites: protect", 13, True, GRN, font=HF)
    tbl(s, .55, 2.3, 6.0, ["Site", "State", "#", "EBITDA", "Margin", "Why"], [[r.site_id, r.state, int(r.tenants), mn(r.ebitda), f"{r.margin:.0f}%", r.why.replace("meets SLA", "SLA met")] for r in tp.head(6).itertuples()], [1.05, .8, .4, .85, .6, 2.3], size=9, rh=.3)
    text(s, 6.75, 1.95, 6.0, .3, "Bottom 6 tenanted sites: fix or exit", 13, True, RED, font=HF)
    tbl(s, 6.75, 2.3, 6.0, ["Site", "State", "#", "EBITDA", "Margin", "Why"], [[r.site_id, r.state, int(r.tenants), mn(r.ebitda), f"{r.margin:.0f}%", ", ".join(r.why.split(", ")[:2])] for r in bt.head(6).itertuples()], [1.05, .8, .4, .85, .6, 2.3], size=9, rh=.3)
    add_chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, [f"{t} tenant{'s' if t != '1' else ''}" for t in tb.tband], [("EBITDA margin", tb.margin.round(1).tolist())], .55, 5.3, 4.2, 1.6, [VIO], fmt='0"%"', labels=True, label_fmt='0"%"', gap=60)
    tbl(s, 4.95, 5.35, 4.1, ["Quartile", "EBITDA share", "Margin", "Tenants"], [[r.quartile.replace(" (top 25%)", " top").replace(" (bottom 25%)", " bottom"), f"{r.ebitda_share:.0f}%", f"{r.margin:.0f}%", f"{r.tenants:.1f}"] for r in qq.itertuples()], [1.3, 1.1, .8, .9], size=9, rh=.3)
    insight(s, 9.25, 5.3, 3.5, 1.55, "So what", f"Margin climbs from {tb.margin.iloc[0]:.0f}% with one tenant to {tb.margin.iloc[-1]:.0f}% with four or more. Sell colocation on the bottom quartile.")

    # 6 waterfall
    s = frame(prs, nx(), "Where every naira goes", f"{bn(L['revenue'])} of lease revenue became {bn(L['ebitda'])} of EBITDA in 2026", "Revenue to EBITDA bridge, all sites, Jan – Dec 2026")
    steps = [("Revenue", agg.revenue, 1), ("SLA credits", -agg.penalty, 0), ("Diesel", -agg.diesel_cost, 0), ("Grid power", -agg.grid_cost, 0), ("Maintenance", -agg.maint, 0),
             ("Security", -agg.security, 0), ("Vandalism", -agg.vandal, 0), ("Site rent", -agg.rent, 0), ("Levies", -agg.levies, 0), ("EBITDA", agg.ebitda, 1)]
    run, base, val = 0, [], []
    for k, v, tot in steps:
        if tot: base.append(0); val.append(v / 1e9); run = v
        else: run += v; base.append(run / 1e9); val.append(-v / 1e9)
    ch = add_chart(s, XL_CHART_TYPE.COLUMN_STACKED, [f"{k}\n{'' if tot else '−'}{bn(abs(v))}" for k, v, tot in steps], [("base", base), ("value", val)], .55, 1.95, 8.4, 4.8, [WHITE, PINK], fmt='₦#,##0"bn"', gap=40)
    ch.series[0].format.fill.background()
    for i, (k, v, tot) in enumerate(steps):
        pt = ch.series[1].points[i]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = PLUM if tot else PINK
    ch.category_axis.tick_labels.font.size = Pt(9)
    insight(s, 9.25, 1.95, 3.5, 4.8, "What stands out", [f"Diesel is the biggest cost: {bn(agg.diesel_cost)}, {100*agg.diesel_cost/agg.revenue:.0f}% of revenue.",
                                                         f"SLA credits handed back {bn(agg.penalty)}.", f"Security plus vandalism repairs: {bn(agg.security + agg.vandal)}.",
                                                         "Rent and levies are contracted and hard to move; diesel, credits and theft are not."])

    # 7 diesel shock
    s = frame(prs, nx(), "Energy & diesel", f"Diesel spiked to ₦3,277/L in May 2026 and still sits near ₦{nw.diesel_ngn_per_litre.iloc[-1]:,.0f}", "National diesel retail price, ₦ per litre: NBS Diesel Price Watch to May 2026; Jun – Dec 2026 market-tracker prices (NBS not yet published)")
    add_chart(s, XL_CHART_TYPE.LINE, [ML(m) for m in nw.month], [("Diesel ₦/L", nw.diesel_ngn_per_litre.round(0).tolist())], .55, 1.95, 8.4, 4.8, [PINK], fmt='₦#,##0')
    ev = [("Aug 2024", "MTN–IHS lease renewal adds a diesel-indexed fee"), ("Feb 2025", "Lagos diesel truckers' strike"), ("Aug 2025", "Union blockade of diesel to towers"),
          ("Apr – May 2026", "NBS: ₦2,475 → ₦3,277 per litre"), ("Jun – Dec 2026", f"Back to ₦{nw.diesel_ngn_per_litre.iloc[6+24]:,.0f}–{nw.diesel_ngn_per_litre.iloc[-1]:,.0f} at the pump")]
    box(s, 9.25, 1.95, 3.5, 4.8, fill=LIL)
    text(s, 9.5, 2.12, 3.1, .35, "Events in the data", 13, True, PLUM, font=HF)
    for i, (d, e) in enumerate(ev):
        text(s, 9.5, 2.6 + i * .8, 3.1, .3, d, 11, True, PINK)
        text(s, 9.5, 2.88 + i * .8, 3.1, .5, e, 10.5, False, INK)

    # 8 exposure
    sens = T("diesel_sensitivity")
    s = frame(prs, nx(), "Diesel exposure", f"Each ₦100/L still costs ₦{M['sensitivity_per_100']/1e9:.2f}bn a year after the diesel index", "Next-12-month diesel bill net of the diesel-indexed fee, at 2026 litres")
    add_chart(s, XL_CHART_TYPE.BAR_CLUSTERED, [f"₦{p:,.0f}/L" for p in sens.price][::-1], [("Net exposure", (sens.net_exposure / 1e9).round(1).tolist()[::-1])], .55, 1.95, 7.4, 4.8, [PINK], fmt='₦#,##0"bn"', labels=True, label_fmt='₦#,##0.0"bn"', gap=70)
    cfg = T("by_power_config").sort_values("litres_per_site_month", ascending=False)
    text(s, 8.3, 1.95, 4.4, .3, "Litres per site per month, by power set-up", 13, True, PLUM, font=HF)
    tbl(s, 8.3, 2.35, 4.45, ["Set-up", "L/site/mo", "Margin"], [[r.config_now, f"{r.litres_per_site_month:,.0f}", f"{r.ebitda_margin_pct:.0f}%"] for r in cfg.itertuples()], [2.35, 1.1, 1.0])
    insight(s, 8.3, 4.65, 4.45, 2.1, "So what", f"Diesel-only sites burn {cfg.litres_per_site_month.iloc[0]/cfg.litres_per_site_month.iloc[-1]:.1f}× the litres of converted solar sites and earn {cfg.ebitda_margin_pct.iloc[-1]-cfg.ebitda_margin_pct.iloc[0]:.0f} points less margin. Power set-up is the lever the towerco controls.")

    # 9 litres map
    s = frame(prs, nx(), "Energy & diesel", "The north-east and the creeks burn the most diesel per site", "Litres per site per month, Jan 2024 – Dec 2026")
    statebars(s, st, "litres_per_site_month", .55, 1.95, 5.9, 4.85, PINK, "#,##0", "#,##0\" L\"", title="Litres per site per month: 8 highest states")
    hi = st.sort_values("litres_per_site_month", ascending=False).head(6)
    text(s, 6.9, 1.95, 5.8, .3, "Grid supply and diesel price in those states", 13, True, PLUM, font=HF)
    tbl(s, 6.9, 2.35, 5.85, ["State", "Zone", "Grid h/day", "₦/L paid", "Sites"], [[r.state, r.zone, f"{r.avg_grid_hours_per_day:.1f}", f"{r.diesel_price:,.0f}", f"{int(r.sites):,}"] for r in hi.itertuples()], [1.35, 1.4, 1.0, 1.05, 1.05])
    insight(s, 6.9, 5.0, 5.85, 1.75, "Why", "Few grid hours plus longer, riskier refuel routes. These states are first in line for solar-battery hybrids and armoured fuel logistics.")

    # 10 fuel
    s = frame(prs, nx(), "Fuel integrity", f"{L['unexplained_litres']/1e6:.2f}m litres of diesel in 2026 can't be explained by run-hours", "Unexplained diesel value per site, 2026")
    statebars(s, st, "unexpl_value_per_site_ltm", .55, 1.95, 5.9, 4.85, RED, "₦0.0\"m\"", "₦0.00\"m\"", scale=1e-6, title="Unexplained diesel per site, 2026: 8 highest states")
    stat(s, 6.9, 1.95, 2.8, 1.35, bn(L["unexplained_value"]), "at the prices paid", PINK)
    stat(s, 9.9, 1.95, 2.85, 1.35, f"{100*L['unexplained_litres']/agg.litres_used:.1f}%", "of litres consumed")
    fr = T("fuel_site_ranking_6m").head(5)
    tbl(s, 6.9, 3.55, 5.85, ["Site", "State", "Vendor", "Unexplained", "Value"], [[r.site_id, r.state, r.vendor, f"{r.unexplained_pct:.0f}%", mn(r.value_ngn)] for r in fr.itertuples()], [1.25, 1.3, 1.1, 1.15, 1.05])
    text(s, 6.9, 5.75, 5.85, .9, f"Expected litres = {M['fuel_model_coef']['per_dg_hour']} L + {M['fuel_model_coef']['per_dg_hour_per_kw']} L per kW + {M['fuel_model_coef']['per_dg_hour_per_gen_year']} L per generator-year, per run-hour (robust regression). Investigation list: last 6 months.", 10.5, False, MUT)

    # 11 vendors + detectors
    vd = T("vendor_shortfill").sort_values("short_pct")
    s = frame(prs, nx(), "Fuel integrity", "Two vendors short-fill, and a plain rule beats ML at catching theft", "Litres invoiced that never reached the tank, Jan 2024 – Dec 2026 · detectors scored on hidden truth, Jan – Dec 2026")
    add_chart(s, XL_CHART_TYPE.BAR_CLUSTERED, vd.vendor.tolist(), [("Short-fill %", vd.short_pct.clip(lower=0).round(2).tolist())], .55, 1.95, 5.6, 4.6, [PINK], fmt='0.0"%"', labels=True, label_fmt='0.00"%"', gap=60)
    tm = T("theft_model_comparison")
    text(s, 6.6, 1.95, 6.1, .3, "Which detector to trust", 13, True, PLUM, font=HF)
    tbl(s, 6.6, 2.35, 6.15, ["Method", "Precision", "Stolen litres caught"], [[r.method.replace(" (recommended)", " ★"), f"{100*r.precision:.0f}%", f"{100*r.litres_caught_share:.0f}%"] for r in tm.itertuples()], [3.75, 1.0, 1.4], size=10, rh=.5)
    sv = T("vendor_shortfill").set_index("vendor")
    insight(s, 6.6, 4.5, 6.15, 2.05, "Action", f"Vendor F short-filled {sv.loc['Vendor F'].short_pct:.1f}% ({mn(sv.loc['Vendor F'].short_value_ngn)}) and Vendor C {sv.loc['Vendor C'].short_pct:.1f}%. Put both on sensor-verified delivery, withhold disputed litres, and send field audits to the rule's flagged sites first.")

    # 12 SLA
    s = frame(prs, nx(), "Uptime & SLA", f"{L['availability_pct']:.2f}% availability is under the 99.95% SLA, and credits cost {bn(L['penalty'])}", "Monthly network power availability vs the SLA, and 2026 credits by tenant")
    add_chart(s, XL_CHART_TYPE.LINE, [ML(m) for m in av.index], [("Availability", av.round(3).tolist()), ("SLA 99.95%", [99.95] * len(av))], .55, 1.95, 7.4, 4.8, [SKY, RED], legend=True, fmt='0.00"%"')
    tl = ten[ten.month >= "2026-01"].groupby("tenant")[["revenue", "penalty"]].sum().sort_values("penalty", ascending=False)
    text(s, 8.3, 1.95, 4.4, .3, "Service credits by tenant, 2026", 13, True, PLUM, font=HF)
    tbl(s, 8.3, 2.35, 4.45, ["Tenant", "Credits", "% of fees"], [[k, bn(r.penalty) if r.penalty > 1e9 else mn(r.penalty), f"{100*r.penalty/r.revenue:.2f}%"] for k, r in tl.iterrows()], [1.6, 1.5, 1.35])
    insight(s, 8.3, 4.75, 4.45, 2.0, "Credit bands", "≥ 99.95% no credit · 99.5–99.95% 5% · 99–99.5% 10% · 98–99% 20% · < 98% 30% of that tenancy's monthly fee. Third-party events are excluded.")

    # 13 SLA map
    s = frame(prs, nx(), "Uptime & SLA", "A few northern states drag network availability down", "Average monthly availability by state, 2026")
    statebars(s, st.assign(gap=99.95 - st.avail_ltm), "gap", .55, 1.95, 5.9, 4.85, RED, "0.00", "0.00\" pts\"", title="Points below the 99.95% SLA, 2026: 8 weakest states")
    ws = T("sql_worst_sites_ltm_ebitda") if False else pd.read_csv(C.TABLES / "site_ltm_pnl.csv").sort_values("avail").head(7)
    text(s, 6.9, 1.95, 5.8, .3, "Sites that broke the SLA most, 2026", 13, True, PLUM, font=HF)
    tbl(s, 6.9, 2.35, 5.85, ["Site", "State", "Set-up", "Tenants", "Uptime"], [[r.site_id, r.state, r.config, int(r.tenants), f"{r.avail:.2f}%"] for r in ws.itertuples()], [1.2, 1.15, 1.75, .85, .9])
    text(s, 6.9, 5.3, 5.85, 1.3, "Multi-tenant sites cost the most when they fail: one outage triggers a credit on every tenancy. Prioritise power redundancy where tenants ≥ 3.", 12, False, INK)

    # 14 root causes
    rc = T("root_causes"); rc = rc[rc.affects_power & (rc.chargeable_share > 0)].copy()
    zc = T("fact_zone_month_cause"); zc = zc[zc.month >= "2026-01"].groupby("root_cause")[["hours", "incidents"]].sum() if "root_cause" in zc else None
    rc["ch_h"] = rc.hours * rc.chargeable_share; rc = rc.sort_values("ch_h")
    s = frame(prs, nx(), "Outages", "Theft and generator failure drive the downtime we pay credits on", "Towerco-accountable (chargeable) downtime hours by root cause, Jan 2024 – Dec 2026")
    short = lambda c: c.replace(" (community / landlord)", "").replace(" / power-system fault", "").replace(" (levies)", "")
    add_chart(s, XL_CHART_TYPE.BAR_CLUSTERED, [short(c) for c in rc.root_cause], [("Chargeable hours", rc.ch_h.round(0).tolist())], .55, 1.95, 7.4, 4.8, [VIO], fmt='#,##0', labels=True, gap=55)
    text(s, 8.3, 1.95, 4.4, .3, "Time to restore", 13, True, PLUM, font=HF)
    rr = rc.sort_values("mttr_h", ascending=False)
    tbl(s, 8.3, 2.35, 4.45, ["Cause", "Median h", "P90 h"], [[short(r.root_cause), f"{r.mttr_h:.1f}", f"{r.p90_h:.0f}"] for r in rr.itertuples()], [2.45, 1.0, 1.0], size=10)
    insight(s, 8.3, 5.25, 4.45, 1.5, "So what", "Faster access and spares, not more technicians: access denial and theft take the longest to restore.")

    # 15 security map
    s = frame(prs, nx(), "Security", "Borno, Zamfara and the Delta lead theft, vandalism and access denial", "Incidents per 100 sites per year, Jan 2024 – Dec 2026")
    mapimg(s, "security", .55, 1.95, 5.6)
    sc = st.sort_values("vandal_per100", ascending=False).head(8)
    add_chart(s, XL_CHART_TYPE.BAR_CLUSTERED, sc.state.tolist()[::-1], [("Per 100 sites/yr", sc.vandal_per100.round(0).tolist()[::-1])], 6.9, 1.95, 5.85, 3.3, [RED], fmt='0', labels=True, gap=50)
    insight(s, 6.9, 5.4, 5.85, 1.35, "Action", "Guards, alarms and community MoUs where incidents cluster, and use the CNII order with state security agencies for the worst sites.")

    # 16 tenancy
    tr = T("tenancy_ratio_month"); last = tr.iloc[-1]
    s = frame(prs, nx(), "Tenancy & revenue", f"{int(last.tenancies):,} tenancies on {int(last.sites):,} towers: a {last.tenancy_ratio:.2f}× ratio with room to grow", "Revenue by contract component, 2026 (₦bn per month)")
    fl = ltm.groupby("month")[["rev_usd", "rev_ngn", "rev_dsl"]].sum() / 1e9
    add_chart(s, XL_CHART_TYPE.COLUMN_STACKED, [ML(m) for m in fl.index], [("USD (US-CPI)", fl.rev_usd.round(2).tolist()), ("NGN (NG-CPI, capped)", fl.rev_ngn.round(2).tolist()), ("Diesel-indexed", fl.rev_dsl.round(2).tolist())], .55, 1.95, 6.9, 4.8, [VIO, SKY, PINK], legend=True, fmt='₦#,##0"bn"', gap=45)
    op = T("colocation_opportunities").head(6)
    text(s, 7.8, 1.95, 4.95, .3, "Best colocation targets (single tenant, ≥ 30 m)", 13, True, PLUM, font=HF)
    tbl(s, 7.8, 2.35, 4.95, ["Site", "State", "Height", "Margin"], [[r.site_id, r.state, f"{r.height_m} m", f"{r.ebitda_margin_pct:.0f}%"] for r in op.itertuples()], [1.35, 1.35, 1.0, 1.25])
    insight(s, 7.8, 4.95, 4.95, 1.8, "So what", f"A second tenant shares the same power, land and guards. {M['vacant_towers']} towers have no tenant and still cost {mn(M['vacant_opex_ltm'])} a year: market or decommission them.")

    # 17 solar event study
    es = T("hybrid_event_study")
    s = frame(prs, nx(), "Solar ROI", f"Converted sites cut diesel by a median {Hy['median_litre_reduction_pct']:.0f}% against diesel-only peers", f"Average litres per site per month around conversion (month 0) · {Hy['converted_sites']} sites converted since Jan 2024")
    add_chart(s, XL_CHART_TYPE.LINE, [("Switch" if r == 0 else f"{r:+d}") for r in es.rel], [("Litres per site-month", es.litres_invoiced.round(0).tolist())], .55, 1.95, 8.0, 4.8, [AMB], fmt='#,##0" L"')
    stat(s, 8.9, 1.95, 3.85, 1.4, f"{Hy['median_litre_reduction_pct']:.1f}%", "median litre reduction (difference-in-differences)", AMB)
    stat(s, 8.9, 3.5, 3.85, 1.4, f"{M['hybrid_share_end_pct']:.1f}%", "of sites on solar hybrid by Dec 2026")
    insight(s, 8.9, 5.05, 3.85, 1.7, "Why it's believable", "Each converted site is compared with diesel-only sites over the same months, so price moves and seasons cancel out.")

    # 18 solar business case
    cc = T("hybrid_candidates")
    s = frame(prs, nx(), "Solar ROI", f"Convert the best 500 sites: {bn(Hy['top500_capex'])} capex for {bn(Hy['top500_npv'])} of 8-year NPV", f"Sites where solar pays back (positive 8-year NPV at 22%, diesel ₦{Hy['fwd_price']:,.0f}/L, the 2026 average)")
    statebars(s, st, "npv_sites", .55, 1.95, 5.9, 4.85, GRN, "#,##0", "#,##0", title="Positive-NPV solar sites: 8 leading states")
    stat(s, 6.9, 1.95, 2.8, 1.35, f"{Hy['positive_npv']:,}", "sites with positive NPV", GRN)
    stat(s, 9.95, 1.95, 2.8, 1.35, f"{Hy['top500_median_payback']:.1f} yrs", "median payback, top 500", PLUM)
    tbl(s, 6.9, 3.55, 5.85, ["#", "Site", "State", "Capex", "Payback", "NPV"], [[int(r.rank), r.site_id, r.state, mn(r.capex_ngn), f"{r.payback_yrs:.1f} y", mn(r.npv_ngn_8y)] for r in cc.head(5).itertuples()], [.45, 1.25, 1.1, 1.05, .95, 1.05])
    text(s, 6.9, 5.75, 5.85, .9, f"Capex ≈ ₦1.6m per kWp solar + ₦0.65m per kWh lithium + ₦8m balance of system. Cumulative NPV peaks at about {int(cc.loc[cc.cum_npv.idxmax(), 'rank']):,} sites; beyond that, extra sites destroy value.", 10.5, False, MUT)

    # 19 predictive
    gb = T("genfail_by_pm_band")
    s = frame(prs, nx(), "Predictive maintenance", f"Skipped servicing makes a generator {gb.failure_rate.iloc[0]/gb.failure_rate.iloc[-1]:.0f}× likelier to fail next month", "Next-month failure rate by share of due services done (test months, Mar – Nov 2026) · mean predicted risk by state")
    add_chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, [b.replace(" (on schedule)", "").replace(" of due services", "") for b in gb.pm_band], [("Failure rate", (100 * gb.failure_rate).round(2).tolist())], .55, 1.95, 5.4, 3.6, [PINK], fmt='0"%"', labels=True, label_fmt='0.0"%"', gap=55)
    statebars(s, st.merge(pd.read_csv(C.TABLES / "genfail_by_state.csv")[["state", "mean_risk"]], on="state", how="left"), "mean_risk", 6.2, 1.95, 3.8, 3.6, PINK, "0.0%", "0.0%", n=6, title="Riskiest states, Jan 2027")
    stat(s, 10.2, 1.95, 2.55, 1.3, f"{mmg['roc_auc']:.2f}", "test ROC-AUC (gradient boosting)")
    stat(s, 10.2, 3.4, 2.55, 1.3, f"{100*mmg['recall_top10']:.0f}%", f"of failures in the top 10% of sites ({mmg['lift_top10']:.1f}× lift)", PINK)
    insight(s, .55, 5.75, 12.2, 1.0, "Action", "Send the monthly watch-list to field teams first: visiting the riskiest 10% of sites catches about half of next month's generator failures.")

    # 20 forecast + trust
    fc = T("forecast_metrics"); dq = T("dq_detection_recall")
    s = frame(prs, nx(), "Trust the numbers", f"Diesel demand forecast within {fc.MAPE.iloc[0]:.1f}%; {100*dq.detected.clip(upper=dq.injected).sum()/dq.injected.sum():.2f}% of planted defects caught", "Forecast tested on Jul – Dec 2026 (6 months × 6 zones) · defects planted in the raw data with a fixed seed")
    text(s, .55, 1.95, 5.9, .3, "Zone diesel-demand forecast", 13, True, PLUM, font=HF)
    tbl(s, .55, 2.35, 5.9, ["Method", "MAPE", "Bias"], [[r.method, f"{r.MAPE:.2f}%", f"{r.bias_pct:+.1f}%"] for r in fc.itertuples()], [3.6, 1.1, 1.2])
    text(s, 6.9, 1.95, 5.8, .3, "Data-quality checks", 13, True, PLUM, font=HF)
    tbl(s, 6.9, 2.35, 5.85, ["Defect", "Planted", "Found", "Recall"], [[r.defect.replace("_", " "), f"{r.injected:,}", f"{min(r.detected, r.injected):,}", f"{r.recall_pct:.1f}%"] for r in dq.itertuples()], [2.85, 1.0, 1.0, 1.0])
    insight(s, .55, 4.75, 12.2, 2.0, "How the work is checked", ["SQL and pandas compute availability and chargeable downtime independently; both match. Integrity checks (orphan tenancies, duplicate tickets, negative litres, availability outside 0–100) return zero violations.",
                                                                "Models are tested only on months they never saw. Where machine learning did not beat a simple rule (fuel theft), the rule is what I recommend."])

    # board & cash
    ue = T("board_unit_economics"); ag = T("board_ageing")
    s = frame(prs, nx(), "Board & cash", f"Each tower earns {mn(B['rev_tower_month'])} a month; {B['cash_conversion_pct']:.1f}% of invoices turned into cash", "Unit economics per tower, US$ earnings and receivables by tenant, 2026")
    stat(s, .55, 1.85, 2.9, 1.25, mn(B["rev_tower_month"]), f"revenue per tower per month (+{100*(B['rev_tower_month']/B['rev_tower_month_prior']-1):.0f}% on 2025)")
    stat(s, 3.65, 1.85, 2.9, 1.25, mn(B["ebitda_tower_month"]), "EBITDA per tower per month", GRN)
    stat(s, 6.75, 1.85, 2.9, 1.25, f"${B['revenue_usd_2026']/1e6:,.0f}m", f"revenue in US$ at the CBN rate (+{100*(B['revenue_usd_2026']/B['revenue_usd_2025']-1):.0f}%)", VIO)
    stat(s, 9.85, 1.85, 2.9, 1.25, f"{B['dso_network']:.0f} days", f"DSO · {bn(B['receivable_end'])} owed at Dec 2026", PINK)
    u2 = ue[ue.month >= "2026-01"]
    add_chart(s, XL_CHART_TYPE.LINE, [ML(m) for m in u2.month], [("Revenue / tower", (u2.rev_tower / 1e6).round(2).tolist()), ("Opex / tower", (u2.opex_tower / 1e6).round(2).tolist()), ("EBITDA / tower", (u2.ebitda_tower / 1e6).round(2).tolist())], .55, 3.3, 6.2, 3.5, [VIO, PINK, GRN], legend=True, fmt='₦0.0"m"')
    ag = ag.set_index("tenant").loc[["Globacom", "MTN", "Airtel", "T2", "ISP / 5G"]]
    add_chart(s, XL_CHART_TYPE.BAR_STACKED, ag.index.tolist()[::-1], [(c, (ag[c] / 1e9).round(2).tolist()[::-1]) for c in ag.columns], 7.0, 3.3, 3.2, 3.5, [GRN, SKY, AMB, RED], legend=True, fmt='₦0"bn"', gap=50)
    dso = B["dso_by_tenant"]
    insight(s, 10.4, 3.3, 2.35, 3.5, "Credit risk", f"Globacom {dso['Globacom']:.0f} and T2 {dso['T2']:.0f} days to pay vs MTN {dso['MTN']:.0f}. MTN + Airtel are {B['mtn_airtel_share']:.0f}% of revenue. Escalate before 90 days.")

    # 21 plan
    s = frame(prs, nx(), "90-day plan", "What I would do first, in order of speed to cash")
    cols = [("Days 0–30", "Stop the leaks", [f"Field audits at the rule's flagged sites (top {min(100, len(T('fuel_site_ranking_6m')))} by value)", "Sensor-verified delivery for vendors F and C", "Weekly generator watch-list to field teams"]),
            ("Days 31–60", "Protect uptime", ["Guards and alarms in the top-8 security states", "Spares stocked for generator and rectifier faults", "Access MoUs with communities and landlords"]),
            ("Days 61–90", "Invest", [f"Approve the first solar tranche from the top-500 list ({bn(Hy['top500_capex'])} in total)", "Market single-tenant towers ≥ 30 m to T2 and ISPs", f"Decide on the {M['vacant_towers']} empty towers"])]
    for i, (a, b, items) in enumerate(cols):
        x = .55 + i * 4.12
        box(s, x, 1.75, 3.92, 4.95, fill=LIL if i != 1 else PINKL)
        text(s, x + .25, 1.95, 3.4, .3, a.upper(), 11, True, PINK)
        text(s, x + .25, 2.3, 3.4, .45, b, 20, True, PLUM, font=HF)
        for j, it in enumerate(items):
            box(s, x + .25, 3.05 + j * 1.15, .32, .32, fill=PLUM, shape=MSO_SHAPE.OVAL)
            text(s, x + .25, 3.05 + j * 1.15, .32, .32, str(j + 1), 10, True, WHITE, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
            text(s, x + .7, 3.02 + j * 1.15, 3.0, 1.0, it, 12.5, False, INK)

    # 22 close
    s = frame(prs, nx(), "", "", dark=True)
    text(s, .7, .8, 7, .8, "What I built", 36, True, WHITE, font=HF)
    items = ["Daily simulation of 5,000 sites over 36 months: grid, solar, battery, generator hours, fuel burn, refuels, theft, wear and failures",
             "Cleaning with planted defects, a SQLite warehouse and SQL KPI queries cross-checked against pandas",
             "Indexed lease fees, SLA credit bands, a fuel-integrity model, a difference-in-differences solar study and an NPV ranking",
             "Generator-failure and diesel-demand models tested on unseen months",
             "A 10-page web dashboard with data labels, a site league and a board cash view, this deck and a Power BI project"]
    text(s, .7, 1.75, 7.0, 4.2, [[("•  ", True), (t, False)] for t in items], 13.5, False, rgb("#E9D5FF"), space=10)
    text(s, .7, 5.75, 7.2, .35, "Live dashboard", 11, True, rgb("#FBCFE8"))
    text(s, .7, 6.05, 7.2, .3, C.LIVE_URL, 11, False, WHITE)
    text(s, .7, 6.4, 7.2, .3, "Code, data and methodology: " + C.REPO_URL, 10, False, rgb("#B9A6DD"))
    for i, (bv, lv) in enumerate([(f"{M['board']['top20_ebitda_share']:.0f}%", "of EBITDA from the best 20% of towers"), (bn(L["unexplained_value"]), "of diesel to recover"), (f"{Hy['positive_npv']:,}", "sites where solar pays back"), (f"{M['board']['dso_network']:.0f} days", "to collect cash, on average")]):
        box(s, 8.1, .9 + i * 1.0, 4.7, .85, fill=rgb("#3B1675"))
        text(s, 8.35, .98 + i * 1.0, 1.9, .7, bv, 22, True, WHITE, anchor=MSO_ANCHOR.MIDDLE, font=HF)
        text(s, 10.3, .98 + i * 1.0, 2.4, .7, lv, 11, False, rgb("#E9D5FF"), anchor=MSO_ANCHOR.MIDDLE)
    text(s, 8.1, 5.0, 4.7, .5, "Olumuyiwa Ayomide Olorunfemi", 18, True, rgb("#FBCFE8"), PP_ALIGN.CENTER, font=HF)
    text(s, 8.1, 5.5, 4.7, .6, "Novacrest Towers Nigeria is fictional; site data is synthetic. Boundaries: geoBoundaries / GRID3, CC BY 4.0.", 10, False, rgb("#B9A6DD"), PP_ALIGN.CENTER)

    assert n == TOTAL, n
    out = C.OUT / "TowerSight_Board_Deck.pptx"; prs.save(out); print("deck:", out)


if __name__ == "__main__":
    build()
