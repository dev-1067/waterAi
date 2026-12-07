"""Builds the pitch deck from the real metrics and real screenshots.

    python submission/make_deck.py      -> submission/JalRakshak_Pitch_Deck.pptx
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import qrcode  # noqa: E402
import wntr  # noqa: E402
from PIL import Image  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.chart.data import CategoryChartData  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SHOTS = HERE / "screens"
ART = HERE / "art"
ART.mkdir(exist_ok=True)
METRICS = json.loads((ROOT / "backend" / "models" / "metrics.json").read_text())
M = (METRICS.get("layouts") or METRICS)
LAYOUT = M["P20+DMA"]
T = LAYOUT["test"]

NAVY, TEAL, MINT = RGBColor(16, 22, 32), RGBColor(30, 70, 216), RGBColor(134, 164, 255)
INK, MUTED, LINE = RGBColor(18, 32, 45), RGBColor(84, 101, 116), RGBColor(218, 227, 234)
SOFT, WHITE = RGBColor(242, 247, 250), RGBColor(255, 255, 255)
AMBER, RED, GREEN = RGBColor(176, 98, 0), RGBColor(196, 55, 45), RGBColor(30, 132, 88)
pc = lambda v: f"{v * 100 + 1e-9:.1f}%"  # noqa: E731


def network_png(path):
    """The Net3 network drawn from the simulator's own coordinates."""
    wn = wntr.network.WaterNetworkModel("Net3")
    pos = {n: wn.get_node(n).coordinates for n in wn.node_name_list}
    fig, ax = plt.subplots(figsize=(8, 8), dpi=220)
    for name in wn.link_name_list:
        link = wn.get_link(name)
        (x1, y1), (x2, y2) = pos[link.start_node_name], pos[link.end_node_name]
        ax.plot([x1, x2], [y1, y2], color="#5a6c96", lw=1.4, zorder=1)
    ax.scatter(*zip(*[pos[n] for n in wn.junction_name_list]), s=26, color="#86a4ff", zorder=2)
    ax.scatter(*zip(*[pos[n] for n in wn.tank_name_list + wn.reservoir_name_list]), s=120, marker="s", color="#eaf7fa", zorder=3)
    x, y = pos["35"]
    for size, alpha in ((1500, .12), (700, .22), (260, .4)):
        ax.scatter([x], [y], s=size, color="#ff6b5e", alpha=alpha, lw=0, zorder=3)
    ax.scatter([x], [y], s=90, color="#ff6b5e", edgecolors="white", linewidths=1.5, zorder=4)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(path, transparent=True, bbox_inches="tight")
    plt.close(fig)


def crop(name, box):
    out = ART / f"{name}-crop.png"
    im = Image.open(SHOTS / f"{name}.png")
    w, h = im.size
    im.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h))).save(out)
    return out


prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)


def new(bg=WHITE):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = bg
    return s


def box(s, x, y, w, h, fill=SOFT, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=.08):
    b = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        b.adjustments[0] = min(.5, radius / min(w, h))
    b.fill.solid()
    b.fill.fore_color.rgb = fill
    if line is None:
        b.line.fill.background()
    else:
        b.line.color.rgb = line
        b.line.width = Pt(1.25)
    b.shadow.inherit = False
    return b


def text(s, x, y, w, h, runs, size=20, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.05, gap=0):
    """runs: a string, or a list of paragraphs; each paragraph a string or (string, {size,color,bold})."""
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, para in enumerate([runs] if isinstance(runs, str) else runs):
        value, style = para if isinstance(para, tuple) else (para, {})
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment, p.line_spacing = align, spacing
        p.space_after = Pt(style.get("gap", gap))
        r = p.add_run()
        r.text = value
        f = r.font
        f.name = "Segoe UI Semibold" if style.get("bold", bold) else "Segoe UI"
        f.size = Pt(style.get("size", size))
        f.bold = style.get("bold", bold)
        f.color.rgb = style.get("color", color)
    return tb


def head(kicker, title, bg=WHITE):
    s = new(bg)
    box(s, 0, 0, .16, 7.5, TEAL, shape=MSO_SHAPE.RECTANGLE)
    text(s, .6, .34, 11, .3, kicker.upper(), 14, TEAL, True)
    text(s, .6, .66, 12.2, .8, title, 33, INK, True)
    text(s, 10.4, .34, 2.4, .3, "JalRakshak AI", 14, MUTED, align=PP_ALIGN.RIGHT)
    return s


def picture(s, path, x, y, w, border=True):
    im = Image.open(path)
    h = w * im.height / im.width
    if border:
        box(s, x - .05, y - .05, w + .1, h + .1, WHITE, LINE, radius=.06)
    s.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w))
    return h


def notes(s, value):
    s.notes_slide.notes_text_frame.text = value


def table(s, x, y, w, rows, widths, row_h=.5, size=16, highlight=None):
    t = s.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(row_h * len(rows))).table
    for i, cw in enumerate(widths):
        t.columns[i].width = Inches(cw)
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            cell = t.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if r == 0 else (RGBColor(228, 235, 255) if c == highlight else (WHITE if r % 2 else SOFT))
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = cell.margin_right = Inches(.12)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
            run = p.add_run()
            run.text = value
            run.font.size, run.font.name = Pt(size), "Segoe UI"
            run.font.bold = r == 0 or c == 0
            run.font.color.rgb = WHITE if r == 0 else INK


network_png(ART / "network.png")

# 1 ─ title
s = new(NAVY)
box(s, 8.0, -1.2, 7.4, 9.9, RGBColor(27, 36, 54), shape=MSO_SHAPE.OVAL)
s.shapes.add_picture(str(ART / "network.png"), Inches(7.5), Inches(.75), height=Inches(6.0))
text(s, .8, .8, 7, .35, "TiH PHYSICAL AI HACKATHON  ·  IIT BOMBAY", 15, MINT, True)
text(s, .8, 1.75, 7.4, 1.2, "JalRakshak AI", 66, WHITE, True)
text(s, .8, 3.05, 6.6, 1.5, ["Find the leak. Close the right valves.", ("Before it becomes a burst.", {"color": MINT})], 28, WHITE, True, spacing=1.15)
text(s, .8, 4.7, 6.2, .9, "AI leak detection, location and isolation planning for city water networks", 19, RGBColor(196, 205, 224))
text(s, .8, 6.35, 7, .7, ["Team HackBots  ·  Devaansh Sharma, Nitin Singh", ("Track: AI in Water Management", {"color": RGBColor(140, 152, 176), "size": 15})], 17, WHITE)
notes(s, "We are team HackBots. JalRakshak means protector of water. In one line: it finds a leak in a city network, says where, and shows which valves to close.")

# 2 ─ problem
s = head("The problem", "Cities lose water they have already paid to treat and pump")
box(s, .6, 1.75, 5.0, 5.15, NAVY)
text(s, .95, 2.05, 4.4, 1.9, "38%", 120, MINT, True)
text(s, .95, 4.1, 4.3, 1.5, "average non-revenue water in Indian cities, against a 15–20% global acceptable benchmark", 21, WHITE)
text(s, .95, 5.95, 4.3, .8, "Observer Research Foundation, 2025. Includes leaks, unbilled and unauthorised use.", 12.5, RGBColor(140, 152, 176))
for i, (title, body, color) in enumerate([
    ("Found late", "Many leaks are noticed only when water reaches the road or residents complain. Underground, they can run for days.", RED),
    ("Small becomes big", "A running leak washes away soil around the pipe. The next stage can be a burst, a flooded street and no supply.", AMBER),
    ("Blind response", "Even after an alarm, the crew must work out where to dig and which valves to shut, and who will lose water.", TEAL),
]):
    y = 1.75 + i * 1.76
    box(s, 5.95, y, 6.8, 1.62)
    box(s, 5.95, y, .12, 1.62, color, shape=MSO_SHAPE.RECTANGLE)
    text(s, 6.35, y + .2, 6.2, .4, title, 23, INK, True)
    text(s, 6.35, y + .66, 6.15, .9, body, 16.5, MUTED)
notes(s, "Say the number and the source. Be precise: non-revenue water is not only leaks. Our product targets the physical leak part.")

# 3 ─ three questions
s = head("The gap", "A control room needs three answers, fast")
for i, (n, q, today, ours) in enumerate([
    ("1", "Is there a leak?", "Wait for a complaint, or compare night flows by hand", f"A model checks every reading. {pc(T['single_check']['accuracy'])} leak / no-leak accuracy"),
    ("2", "Where is it?", "Walk the area with listening equipment", f"Right zone first time {pc(T['zone_top1'])}; exact junction in top five {pc(T['junction_top5'])}"),
    ("3", "What do I close?", "Rely on the memory of an experienced valve operator", "Ranked valve plans with water saved and every junction that loses supply"),
]):
    x = .6 + i * 4.1
    box(s, x, 1.75, 3.9, 5.15)
    box(s, x + .3, 2.05, .75, .75, TEAL, shape=MSO_SHAPE.OVAL)
    text(s, x + .3, 2.05, .75, .75, n, 26, WHITE, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    text(s, x + .3, 3.0, 3.4, .6, q, 28, INK, True)
    text(s, x + .3, 3.8, 3.4, .3, "OFTEN TODAY", 13, MUTED, True)
    text(s, x + .3, 4.15, 3.35, 1.0, today, 17, MUTED)
    box(s, x + .18, 5.25, 3.54, 1.45, WHITE, MINT)
    text(s, x + .36, 5.37, 3.2, .3, "WITH JALRAKSHAK", 13, TEAL, True)
    text(s, x + .36, 5.68, 3.2, 1.0, ours, 15.5, INK)
notes(s, "Frame everything around these three questions. Results are from simulation.")

# 4 ─ solution
s = head("The solution", "Perceive, decide, act: one loop from reading to valve plan")
for i, (title, body) in enumerate([
    ("Perceive", "Pressure loggers plus flow meters at zone boundaries, read every 2 hours"),
    ("Decide", "A network with memory answers: leak or not, which zone, which junction"),
    ("Confirm", "Alarm only after two abnormal checks in a row"),
    ("Act", "Valve plans, re-simulated. A person approves; the crew gets a message"),
]):
    y = 1.75 + i * 1.3
    box(s, .6, y, 4.55, 1.16)
    text(s, .85, y + .14, 4.1, .35, f"0{i + 1}  {title}", 20, TEAL, True)
    text(s, .85, y + .54, 4.15, .6, body, 14.5, INK)
h = picture(s, crop("04-leaklab", (.058, .135, .995, .99)), 5.5, 1.82, 7.3)
text(s, 5.5, 1.82 + h + .2, 7.3, .5, "Live product screen: a leak drill. Alarm raised, zone named, suspects ranked on the map.", 15, MUTED, align=PP_ALIGN.CENTER)
notes(s, "This is the product, not a mock-up. We can run this drill live.")

# 5 ─ architecture
s = head("Architecture", "Real sensors can replace the simulator without a rewrite")
layers = [
    ("FIELD", "Pressure loggers\nDistrict flow meters\nValves", "Simulated today (EPANET)", AMBER),
    ("GATEWAY", "POST /api/ingest\nJSON packet\nDevice key", "Virtual node included", AMBER),
    ("INTELLIGENCE", "Feature builder\nMemory network (GRU)\nIsolation planner", "PyTorch → NumPy · WNTR", GREEN),
    ("SERVICE", "FastAPI\nSQLite + migrations\nRoles + audit trail", "Working", GREEN),
    ("CONTROL ROOM", "Control room\nDispatch board\nPublic report page", "Working", GREEN),
]
for i, (name, body, status, color) in enumerate(layers):
    x = .6 + i * 2.47
    box(s, x, 1.85, 2.15, 3.45, SOFT, LINE)
    box(s, x, 1.85, 2.15, .62, NAVY)
    text(s, x, 1.85, 2.15, .62, name, 15, WHITE, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    text(s, x + .1, 2.75, 1.95, 1.8, body.split("\n"), 15.5, INK, align=PP_ALIGN.CENTER, gap=9)
    text(s, x + .08, 4.65, 1.99, .6, status, 12.5, color, True, PP_ALIGN.CENTER)
    if i < 4:
        box(s, x + 2.19, 3.38, .24, .3, TEAL, shape=MSO_SHAPE.RIGHT_ARROW)
box(s, .6, 5.6, 12.15, 1.3, NAVY)
text(s, .95, 5.78, 11.6, .35, "DIGITAL TWIN LOOP", 14, MINT, True)
text(s, .95, 6.15, 11.6, .6, "The same hydraulic model creates training data, tests each valve plan before anyone touches a valve, and reports who would lose water.", 18, WHITE)
notes(s, "Amber means simulated, green means working software. Say this clearly; judges respect it.")

# 6 ─ AI
s = head("The AI", "Physics inputs, a network with memory, three answers")
box(s, .6, 1.75, 4.0, 5.15)
text(s, .9, 2.0, 3.5, .4, "What goes in", 22, TEAL, True)
text(s, .9, 2.6, 3.45, 4.2, [
    "Pressure drop against the healthy network at each logger",
    "Water balance of each zone: in minus out",
    "City-wide demand swing removed, so a hot day does not look like a leak",
    "Readings arrive in order and are remembered; it never sees a future one",
], 17, INK, gap=16)
box(s, 4.85, 1.75, 3.85, 5.15, NAVY)
text(s, 5.15, 2.0, 3.3, .4, "Memory network", 22, MINT, True)
for i, label in enumerate(["Water-balance inputs", "Input layer · 192 units", "GRU memory layer 1", "GRU memory layer 2"]):
    box(s, 5.15, 2.65 + i * .74, 3.25, .58, RGBColor(36, 47, 70))
    text(s, 5.15, 2.65 + i * .74, 3.25, .58, label, 14.5, WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
for i, label in enumerate(["Leak?", "Zone\n(10)", "Junction\n(92)"]):
    box(s, 5.15 + i * 1.11, 5.8, 1.03, .85, MINT)
    text(s, 5.15 + i * 1.11, 5.8, 1.03, .85, label, 15, NAVY, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
box(s, 8.95, 1.75, 3.8, 5.15)
text(s, 9.25, 2.0, 3.3, .4, "How it was tested", 22, TEAL, True)
for i, (big, small) in enumerate([("40,000", "simulated network days"), ("28,000", "days used to train"), ("6,000", "unseen days used to score"), ("5", "sensor layouts, each trained and measured")]):
    y = 2.6 + i * 1.04
    text(s, 9.25, y, 3.3, .55, big, 33, INK, True)
    text(s, 9.25, y + .56, 3.3, .3, small, 13.5, MUTED)
notes(s, "Why memory: a leak is a change that persists, so evidence from earlier readings helps. Same inputs without memory score 97.1%; with memory 97.9%.")

# 7 ─ results
s = head("Results", "Measured on 6,000 simulated days the model never saw")
for i, (big, label, sub) in enumerate([
    (pc(T["single_check"]["accuracy"]), "leak / no-leak accuracy", f"precision {pc(T['single_check']['precision'])} · recall {pc(T['single_check']['recall'])}"),
    (pc(T["zone_top1"]), "right zone, first guess", f"top two {pc(T['zone_top2'])} · random guess 10%"),
    (pc(T["events_caught"]), "of leak events caught", f"false alarm on {pc(T['false_alarm_days'])} of leak-free days"),
    (pc(T["junction_top5"]), "exact junction in top five", f"first guess {pc(T['junction_top1'])} out of 92"),
]):
    x = .6 + i * 3.08
    box(s, x, 1.75, 2.92, 2.35, NAVY)
    text(s, x, 1.98, 2.92, .85, big, 50, MINT, True, PP_ALIGN.CENTER)
    text(s, x + .1, 2.92, 2.72, .4, label, 17, WHITE, True, PP_ALIGN.CENTER)
    text(s, x + .1, 3.42, 2.72, .6, sub, 12.5, RGBColor(180, 192, 218), align=PP_ALIGN.CENTER)
rs = T["recall_by_size"]
table(s, .6, 4.45, 6.6, [["Alarm rule", "Accuracy", "Precision", "Recall"],
                         ["Single check", pc(T["single_check"]["accuracy"]), pc(T["single_check"]["precision"]), pc(T["single_check"]["recall"])],
                         ["Two in a row (used)", pc(T["confirmed"]["accuracy"]), pc(T["confirmed"]["precision"]), pc(T["confirmed"]["recall"])]],
      [2.7, 1.3, 1.3, 1.3])
text(s, .6, 6.15, 6.6, .8, f"We trade some recall for trust: with two checks, {T['confirmed']['precision'] * 100:.1f} of every 100 alarmed readings are real leaks.", 15.5, MUTED)
table(s, 7.45, 4.45, 5.3, [["Leak size"] + [k.title() for k in rs], ["Flagged"] + [pc(v) for v in rs.values()]], [1.18] + [1.03] * len(rs), size=14)
text(s, 7.45, 5.65, 5.3, 1.2, "Tiny leaks sit close to sensor noise. We report them separately instead of hiding them inside one average.", 15.5, MUTED)
notes(s, f"If asked which number is the accuracy: {pc(T['single_check']['accuracy'])} is per reading with a single check. The alarm rule used in the product is stricter.")

# 7b ─ baselines
B = json.loads((ROOT / "backend" / "models" / "baselines.json").read_text())
s = head("Why a neural network with memory?", "We tested simpler methods on the same test days")
rows = ("Threshold alarm", "Logistic regression", "Random forest", "Neural network without memory", "JalRakshak (memory network)")
table(s, .6, 1.85, 8.3, [["Method", "Leak / no leak", "Right zone"]] + [
    [k.replace("JalRakshak (memory network)", "Ours: network with memory"), pc(B[k]["detect"]), "cannot say" if B[k]["zone_top1"] is None else pc(B[k]["zone_top1"])]
    for k in rows], [4.3, 2.0, 2.0], row_h=.7, size=20)
text(s, .6, 6.2, 8.3, .7, "Logistic regression and random forest were fitted on 60,000 training readings; every method was scored on the same unseen days.", 14, MUTED)
box(s, 9.2, 1.85, 3.55, 5.0, NAVY)
text(s, 9.5, 2.15, 3.0, .4, "What we learned", 20, MINT, True)
ours, before = B["JalRakshak (memory network)"], B["Neural network without memory"]
text(s, 9.5, 2.75, 3.0, 4.0, [
    "Physics inputs do much of the work: even logistic regression finds the zone well.",
    f"Memory cuts detection mistakes from {100 - before['detect'] * 100:.1f} to {100 - ours['detect'] * 100:.1f} in every 100 readings.",
    f"A whole day of readings is scored in about {B['inference_ms']:.0f} ms on an ordinary processor.",
], 17, WHITE, gap=18)
notes(s, "Volunteering this shows we tested our own claim. The edge over simpler methods on zone is small; say so.")

# 8 ─ key finding
s = head("Our key finding", "District flow meters beat extra pressure sensors")
order = ["P10", "P20", "P10+DMA", "P20+DMA", "P30+DMA"]
names = ["10 loggers", "20 loggers", "10 loggers\n+ flow meters", "20 loggers\n+ flow meters", "30 loggers\n+ flow meters"]
data = CategoryChartData()
data.categories = names
data.add_series("Right zone, first guess", [M[k]["test"]["zone_top1"] for k in order])
data.add_series("Leak / no-leak accuracy", [M[k]["test"]["single_check"]["accuracy"] for k in order])
frame = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(.5), Inches(1.6), Inches(8.9), Inches(5.5), data)
chart = frame.chart
chart.font.size, chart.font.name, chart.font.color.rgb = Pt(14), "Segoe UI", INK
chart.has_legend = True
chart.legend.position, chart.legend.include_in_layout = XL_LEGEND_POSITION.TOP, False
axis = chart.value_axis
axis.minimum_scale, axis.maximum_scale, axis.has_major_gridlines = 0, 1.1, False
axis.visible = False
for series, color in zip(chart.plots[0].series, (TEAL, RGBColor(168, 183, 214))):
    series.format.fill.solid()
    series.format.fill.fore_color.rgb = color
plot = chart.plots[0]
plot.gap_width, plot.overlap = 60, -5
plot.has_data_labels = True
plot.data_labels.number_format, plot.data_labels.number_format_is_linked = "0%", False
plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
plot.data_labels.font.size = Pt(14)
box(s, 9.7, 1.75, 3.05, 5.15, NAVY)
text(s, 10.0, 2.05, 2.5, .4, "Same 10 loggers", 18, WHITE)
text(s, 10.0, 2.55, 2.6, .8, f"{M['P10']['test']['zone_top1'] * 100:.0f} → {M['P10+DMA']['test']['zone_top1'] * 100:.0f}%", 40, MINT, True)
text(s, 10.0, 3.4, 2.5, .9, "zone accuracy after adding district flow meters", 16, WHITE)
text(s, 10.0, 4.7, 2.55, 2.0, "Advice to a utility: meter your district boundaries first. Buying more pressure loggers is the weaker spend.", 18, RGBColor(196, 205, 224))
notes(s, "This is the most useful thing we learned, and it changes how money should be spent. 27 flow meters are used in the metered layouts.")

# 9 ─ product
s = head("The product", "A working control room, not a slide")
w = 6.0
h = picture(s, crop("03-dashboard", (.058, .07, .995, .885)), .6, 1.75, w)
picture(s, crop("18-board", (.058, .07, .995, .885)), 6.75, 1.75, w)
text(s, .6, 1.75 + h + .12, w, .4, "Overview: live map, water escaping now, action queue", 15, MUTED, align=PP_ALIGN.CENTER)
text(s, 6.75, 1.75 + h + .12, w, .4, "Dispatch board: every job from alarm to repair", 15, MUTED, align=PP_ALIGN.CENTER)
for i, label in enumerate(["Accounts and 3 roles", "Leak Lab drills", "Virtual sensor node", "Pipe-risk map", "English · हिन्दी · मराठी", "Light, dark, phone"]):
    x = .6 + i * 2.05
    box(s, x, 5.95, 1.92, .9, SOFT, LINE)
    text(s, x + .06, 5.95, 1.8, .9, label, 14.5, INK, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
notes(s, "Switch to the live demo here if the jury allows.")

# 10 ─ isolation
s = head("From alarm to action", "Every plan shows the water saved and who pays for it")
h = picture(s, crop("05-plans", (.062, .503, .99, .842)), .6, 1.75, 8.1)
h2 = picture(s, crop("05-plans", (.228, .205, .775, .49)), .6, 1.75 + h + .2, 8.1)
text(s, .6, 1.75 + h + h2 + .32, 8.1, .4, "Live screens: the valve plans, and the zone water balance behind the alarm", 14, MUTED, align=PP_ALIGN.CENTER)
for i, (title, body) in enumerate([
    ("Two plans compared", "Close the whole zone, or only the pipes at the top suspect"),
    ("Checked before action", "The day is simulated again with those valves shut"),
    ("Honest trade-off", "Lists junctions that would lose supply"),
    ("Human decides", "Nothing closes by itself. Every step is logged with a name and time"),
]):
    y = 1.7 + i * 1.3
    box(s, 9.0, y, 3.75, 1.18)
    text(s, 9.22, y + .12, 3.4, .35, title, 18, TEAL, True)
    text(s, 9.22, y + .5, 3.4, .65, body, 14, INK)
notes(s, "A wrong automatic valve closure can cut water to a hospital. That is why approval is manual.")

# 10a ─ outcomes
O = json.loads((ROOT / "backend" / "models" / "outcomes.json").read_text())
share = O["share_of_days_leak_water_saved"]
s = head("Outcomes", f"The whole loop, tested on {O['leak_days']} new leak days")
for i, (big, label, sub_) in enumerate([
    (pc(O["detected_and_right_zone"]), "task completed", "leak alarmed and the correct zone named"),
    (f"{O['median_hours_to_alarm']:.1f} h", "typical time to alarm", f"{O['within_4_hours'] * 100:.0f}% within 4 hours of the leak starting"),
    (f"{share['2'] * 100:.0f}%", "leak water saved that day", "when a crew closes the valves 2 hours after the alarm"),
    (pc(O["quiet_days_with_alarm"]), "false alarm days", f"on {O['quiet_days']} days with no leak"),
]):
    x = .6 + i * 3.08
    box(s, x, 1.75, 2.92, 2.45, NAVY)
    text(s, x, 1.98, 2.92, .85, big, 50, MINT, True, PP_ALIGN.CENTER)
    text(s, x + .1, 2.95, 2.72, .4, label, 16, WHITE, True, PP_ALIGN.CENTER)
    text(s, x + .18, 3.45, 2.56, .7, sub_, 13, RGBColor(180, 192, 218), align=PP_ALIGN.CENTER)
table(s, .6, 4.55, 7.9, [["Valves closed", "At once", "After 2 h", "After 4 h"],
                         ["Share of the day's leak water saved"] + [f"{share[k] * 100:.0f}%" for k in ("0", "2", "4")],
                         ["Typical water saved per leak"] + [f"{O['water_saved_litres_median'][k] / 1e6:.1f} ML" for k in ("0", "2", "4")]],
      [3.8, 1.35, 1.4, 1.35], row_h=.6, size=17)
box(s, 8.8, 4.55, 3.95, 1.8, RGBColor(253, 243, 228))
text(s, 9.05, 4.7, 3.5, 1.6, f"The price: closing a zone leaves about {O['median_demand_cut'] * 100:.0f}% of network demand without supply until repair. The operator sees this before approving.", 15, AMBER, True)
text(s, .6, 6.55, 12.1, .5, "Simulation. Compared with the leak running until midnight; speed of response matters as much as speed of detection.", 14, MUTED)
notes(s, "This is the outcome slide: task completion, time and resource saving. Say 'in simulation'.")

# 10b ─ residents
s = head("People in the loop", "Residents report, sensors confirm")
h = picture(s, crop("19-report", (.035, .08, .965, .875)), .6, 1.75, 6.0)
picture(s, crop("22-residents", (.062, .14, .99, .84)), 6.75, 1.75, 6.0)
text(s, .6, 1.75 + h + .12, 6.0, .4, "Public page: no account, three languages", 15, MUTED, align=PP_ALIGN.CENTER)
text(s, 6.75, 1.75 + h + .12, 6.0, .4, "Control room: each report matched or flagged", 15, MUTED, align=PP_ALIGN.CENTER)
for i, (title, body) in enumerate([
    ("Matched", "A report in an alarmed zone is linked to that repair job"),
    ("Unexplained", "No alarm? It may be a leak too small for the sensors, so someone checks"),
    ("Told back", "The resident tracks a reference and sees which zones are off"),
]):
    x = .6 + i * 4.1
    box(s, x, 5.7, 3.9, 1.25)
    text(s, x + .22, 5.82, 3.5, .35, title, 18, TEAL, True)
    text(s, x + .22, 6.2, 3.5, .7, body, 14, INK)
notes(s, "This covers our weakest case: tiny leaks. The public page is also the cheapest sensor a city has.")

# 11 ─ different
s = head("What is different", "More than an alarm")
table(s, .6, 1.75, 12.15, [
    ["Capability", "Complaint driven", "Acoustic survey", "Threshold alarm", "JalRakshak AI"],
    ["Watches all the time", "No", "No", "Yes", "Yes (every reading)"],
    ["Points to a place", "Where water shows", "Yes, very precise", "Rarely", "Zone + ranked junctions"],
    ["Handles a high demand day", "—", "—", "Can raise false alarms", "Removes city-wide swing"],
    ["Suggests valves to close", "No", "No", "No", "Yes, re-simulated"],
    ["Shows who loses water", "No", "No", "No", "Yes"],
    ["Tells you which sensors to buy", "No", "No", "No", "Yes, measured per layout"],
    ["Uses resident reports", "It is all it has", "No", "No", "Yes, matched to alarms"],
], [3.35, 2.1, 2.1, 2.1, 2.5], row_h=.52, size=14, highlight=4)
box(s, .6, 6.55, 12.15, .65, SOFT)
text(s, .85, 6.55, 11.8, .65, "We do not replace acoustic tools. We tell the team which few streets to take them to.", 19, INK, True, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "Columns describe typical practice, not every product. Commercial leak platforms exist; our edge is the open, explainable alarm-to-valve loop and the sensor budget advice.")

# 12 ─ sim to real
s = head("Simulation to reality", "We tried to break it, and we show where it breaks")
st = LAYOUT["stress"]
table(s, .6, 1.75, 6.5, [["Condition", "Detection", "Zone"],
                         ["As trained", pc(T["single_check"]["accuracy"]), pc(T["zone_top1"])],
                         ["Double sensor noise", pc(st["double_noise"]["detect"]), pc(st["double_noise"]["zone_top1"])],
                         ["One logger dead", pc(st["one_logger_dead"]["detect"]), pc(st["one_logger_dead"]["zone_top1"])],
                         ["Demand 2× less predictable", pc(st["demand_x2"]["detect"]), pc(st["demand_x2"]["zone_top1"])],
                         ["Demand 3× less predictable", pc(st["demand_x3"]["detect"]), pc(st["demand_x3"]["zone_top1"])]],
      [3.7, 1.4, 1.4], row_h=.6, size=17)
box(s, .6, 5.65, 6.5, 1.3, RGBColor(253, 243, 228))
text(s, .85, 5.78, 6.1, 1.1, "Not yet proven on a real pipe. Unpredictable demand is the biggest risk, so a field pilot must retrain on local data.", 17, AMBER, True)
text(s, 7.45, 1.75, 5.3, .4, "The bridge to a real network", 22, TEAL, True)
for i, (title, body) in enumerate([
    ("Calibrate", "Fit the hydraulic model to the pilot area's pipes and readings"),
    ("Shadow mode", "Run beside current practice; no valve advice is acted on"),
    ("Retrain", "Learn the area's own demand pattern and sensor noise"),
    ("Verify", "Controlled draw at a hydrant as a known 'leak'; measure hits"),
]):
    y = 2.35 + i * 1.16
    box(s, 7.45, y + .1, .72, .72, TEAL, shape=MSO_SHAPE.OVAL)
    text(s, 7.45, y + .1, .72, .72, str(i + 1), 22, WHITE, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    text(s, 8.4, y + .05, 4.35, .35, title, 19, INK, True)
    text(s, 8.4, y + .45, 4.35, .65, body, 14.5, MUTED)
notes(s, "The hydrant test is our answer to 'how will you validate without breaking a pipe'.")

# 12b ─ hardware
s = head("Path to reality", "Hardware we would deploy, and why")
table(s, .6, 1.75, 12.15, [["Part", "Choice", "Why this one", "Planning price"],
    ["Pressure loggers", "Battery logger, 0-10 bar, 0.25% full scale, IP68", "About 0.26 m error, inside the noise we trained with; chambers flood", "₹25,000 each"],
    ["District flow meters", "Electromagnetic; full bore, or insertion type", "No moving parts; accuracy checked against our assumption", "₹1.5 lakh each"],
    ["Communication", "NB-IoT or 4G; LoRaWAN in weak coverage", "One small packet per reading saves battery", "pilot quote"],
    ["Computer", "Ordinary control-room PC, no GPU", "A day of readings scored in about 2 ms on a laptop", "existing"],
    ["Valves", "Existing manual valves, closed by crew", "No new actuation risk; motorised only later", "existing"]],
    [2.25, 3.6, 4.5, 1.8], row_h=.7, size=14)
box(s, .6, 6.15, 12.15, .85, NAVY)
text(s, .9, 6.15, 11.6, .85, "Today: TRL 4, validated in simulation with a virtual sensor node. Next: calibrate, shadow mode, retrain, hydrant test.", 18, WHITE, True, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "Prices are planning assumptions, not quotations. We have not bought or tested this hardware.")

# 13 ─ feasibility
s = head("Feasibility", "Standard parts, modest computing, a clear first purchase")
cost = lambda k: (M[k]["pressure_loggers"] * 25000 + M[k]["flow_meters"] * 150000) / 1e5  # noqa: E731
table(s, .6, 1.75, 7.3, [["Layout for this 92-junction network", "Est. cost", "Zone"]] + [
    [f"{M[k]['pressure_loggers']} loggers + {M[k]['flow_meters']} flow meters", f"₹{cost(k):.1f} lakh", pc(M[k]["test"]["zone_top1"])] for k in order],
    [4.4, 1.6, 1.3], row_h=.58, size=17)
text(s, .6, 5.45, 7.3, 1.4, "Assumed prices: ₹25,000 per pressure logger, ₹1,50,000 per district flow meter. These are planning assumptions, not quotations; installation and communication are extra. Prices are editable in the product.", 14, MUTED)
for i, (title, body) in enumerate([
    ("Runs on an ordinary PC", "No GPU needed once trained; inference is plain NumPy"),
    ("Uses existing practice", "District metering is already how utilities audit water"),
    ("Open building blocks", "EPANET, WNTR, Python, FastAPI, React: no licence lock-in"),
    ("Plugs in by API", "A gateway or SCADA export sends one small JSON packet"),
]):
    y = 1.75 + i * 1.3
    box(s, 8.2, y, 4.55, 1.16)
    text(s, 8.45, y + .13, 4.15, .35, title, 18.5, TEAL, True)
    text(s, 8.45, y + .55, 4.15, .55, body, 14, INK)
notes(s, "The value of saved water depends on the city tariff; the dashboard lets the utility enter its own.")

# 14 ─ scale
s = head("Scale", "A city is many districts; we scale one district at a time")
for i, (phase, when, title, items, color) in enumerate([
    ("NOW", "TRL 4", "Digital proof", ["Net3 benchmark twin", "Trained and stress tested", "Full control-room software"], GREEN),
    ("PHASE 1", "0–6 months", "One district pilot", ["Calibrated local model", "Shadow mode", "Hydrant verification"], TEAL),
    ("PHASE 2", "6–18 months", "One ward", ["One model per district", "SCADA / IoT feed", "Crew mobile alerts"], TEAL),
    ("PHASE 3", "18 months +", "City platform", ["Shared server, many districts", "Retraining on field outcomes", "Motorised valves, still approved by a person"], NAVY),
]):
    x = .6 + i * 3.08
    y = 2.85 - i * .33
    box(s, x, y, 2.92, 6.9 - y, SOFT, LINE)
    box(s, x, y, 2.92, .14, color, shape=MSO_SHAPE.RECTANGLE)
    text(s, x + .25, y + .35, 2.5, .3, f"{phase}  ·  {when}", 13, color, True)
    text(s, x + .25, y + .75, 2.5, .8, title, 22, INK, True)
    text(s, x + .25, y + 1.75, 2.5, 6.8 - y - 1.75, items, 16.5, INK, gap=13)
text(s, .6, 1.62, 6.2, .9, "Each district gets its own twin and model, so adding a district never disturbs the others and training runs in parallel.", 16, MUTED)
notes(s, "Timelines are our plan, subject to a utility partner. Do not promise them as facts.")

# 15 ─ close
s = new(NAVY)
box(s, -2.6, 2.6, 7.2, 7.2, RGBColor(27, 36, 54), shape=MSO_SHAPE.OVAL)
text(s, .8, .8, 8, .35, "WHAT WE ASK FOR", 15, MINT, True)
text(s, .8, 1.35, 8.6, 2.0, ["One district to pilot.", ("Its pipes, its readings, six months.", {"color": MINT})], 40, WHITE, True, spacing=1.15)
text(s, .8, 3.65, 8.3, 1.2, "We bring the digital twin, the model, the control room and the test plan. The utility keeps every decision.", 21, RGBColor(196, 205, 224))
text(s, .8, 5.5, 8, .6, "JalRakshak AI: every drop, accounted for.", 26, WHITE, True)
text(s, .8, 6.4, 8, .5, "Team HackBots  ·  Devaansh Sharma, Nitin Singh  ·  Thank you", 17, RGBColor(140, 152, 176))
qr = qrcode.make("https://github.com/dev-1067/waterAi", border=2)
qr.save(ART / "qr.png")
box(s, 9.9, 2.0, 2.75, 3.3, WHITE)
s.shapes.add_picture(str(ART / "qr.png"), Inches(10.05), Inches(2.12), Inches(2.45))
text(s, 9.9, 4.68, 2.75, .4, "Source code", 17, NAVY, True, PP_ALIGN.CENTER)
text(s, 9.3, 5.45, 3.95, .4, "github.com/dev-1067/waterAi", 15, WHITE, align=PP_ALIGN.CENTER)
notes(s, "Close with the ask. Then stop talking and take questions.")

out = HERE / "JalRakshak_Pitch_Deck.pptx"
prs.save(out)
print("saved", out, len(prs.slides), "slides")
