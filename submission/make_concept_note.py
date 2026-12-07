"""Builds the 2-3 page concept note from the measured results.

    python submission/make_concept_note.py   -> submission/JalRakshak_Concept_Note.pdf   (needs Google Chrome)
"""
import base64
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
MODELS = HERE.parent / "backend" / "models"
M = json.loads((MODELS / "metrics.json").read_text())
B = json.loads((MODELS / "baselines.json").read_text())
O = json.loads((MODELS / "outcomes.json").read_text())
T = M["P20+DMA"]["test"]
S = M["P20+DMA"]["stress"]


def p(v, d=1):
    return f"{v * 100 + 1e-9:.{d}f}%"


def table(rows, widths):
    cols = "".join(f'<col style="width:{w}%">' for w in widths)
    head = "".join(f"<th>{c}</th>" for c in rows[0])
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows[1:])
    return f"<table>{cols}<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


shot = HERE / "screens" / "04-leaklab.png"
image = base64.b64encode(shot.read_bytes()).decode()
flow = "".join(f'<div class="box"><b>{h}</b><span>{b}</span></div>' + ('<i>&#8594;</i>' if k < 4 else "") for k, (h, b) in enumerate([
    ("Field", "Pressure loggers, district flow meters, valves"), ("Gateway", "Small JSON packet with a device key to /api/ingest"),
    ("Intelligence", "Water-balance features, GRU network, isolation planner on EPANET"), ("Service", "FastAPI, SQLite, roles, audit trail"),
    ("People", "Control room, dispatch board, public report page")]))

HTML = f"""<!doctype html><meta charset="utf-8"><style>
body{{font:10.3pt/1.45 'Segoe UI',sans-serif;color:#15191f;margin:0}}
h1{{font-size:18pt;margin:0 0 3pt;line-height:1.2}}h2{{font-size:12pt;color:#1e46d8;margin:11pt 0 4pt;break-after:avoid}}
p{{margin:0 0 5pt}}ul{{margin:0 0 5pt;padding-left:15pt}}li{{margin-bottom:2pt}}.meta{{color:#4c5666;border-bottom:2px solid #1e46d8;padding-bottom:6pt;margin-bottom:7pt}}
table{{width:100%;border-collapse:collapse;margin:3pt 0 6pt;font-size:9.2pt;break-inside:avoid}}th,td{{border:1px solid #c9d0db;padding:3pt 6pt;text-align:left;vertical-align:top}}th{{background:#eef1f8}}
.flow{{display:flex;align-items:stretch;gap:4pt;margin:4pt 0 6pt;break-inside:avoid}}.box{{flex:1;border:1px solid #1e46d8;border-radius:5pt;padding:5pt;font-size:8.6pt}}.box b{{display:block;color:#1e46d8}}.flow i{{align-self:center;color:#1e46d8;font-style:normal}}
figure{{margin:5pt 0;break-inside:avoid}}img{{width:100%;border:1px solid #c9d0db;border-radius:4pt}}figcaption{{font-size:8.5pt;color:#4c5666}}.small{{font-size:8.8pt;color:#4c5666}}
</style>
<h1>JalRakshak AI: Leak Detection, Location and Isolation Planning for City Water Networks</h1>
<div class="meta"><b>Track:</b> AI in Water Management &nbsp;·&nbsp; <b>Team HackBots:</b> Devaansh Sharma, Nitin Singh<br>
<b>Event:</b> TiH Physical AI Hackathon, IIT Bombay &nbsp;·&nbsp; <b>Code:</b> github.com/dev-1067/waterAi &nbsp;·&nbsp; <b>Technology readiness:</b> TRL 4</div>

<h2>1. Problem and who it affects</h2>
<p>Indian cities lose a large part of the water they treat and pump. One 2025 estimate puts average urban non-revenue water near 38%, against a 15-20% benchmark [1]; physical leaks are one part of that figure. Leaks are often noticed only when water reaches the road or residents complain. The control room then has to work out where the leak is, which valves to close and who will lose supply.</p>
<ul><li><b>Residents</b> face low pressure, interrupted supply and flooded streets.</li>
<li><b>Municipal water utilities</b> lose treated water, pumping energy and revenue.</li>
<li><b>Field crews</b> search large areas with little information.</li></ul>

<h2>2. Approach: perceive, decide, act</h2>
{table([["Stage", "What the system does"],
        ["Perceive", "Reads pressure loggers and district flow meters every two hours. Compares them with the healthy network and computes the water balance of ten zones, with city-wide demand swings removed."],
        ["Decide", "A two-layer recurrent network (GRU), which remembers earlier readings and never sees later ones, predicts leak or no leak, the zone and the most likely junctions. Two abnormal checks in a row are required before an alarm."],
        ["Act", "Builds isolation plans, re-simulates each one, and shows water saved and junctions cut off. An operator approves; the job moves to a crew on the dispatch board. Nothing closes by itself."]], [14, 86])}
<p>Residents can report a problem on a public page (English, Hindi, Marathi). A report in an alarmed zone is linked to that job; one with no alarm is flagged for a visit.</p>

<h2>3. System architecture</h2>
<div class="flow">{flow}</div>
<p><b>Simulation environment:</b> EPANET, the standard hydraulic simulator for water networks, driven through the WNTR library, on the Net3 benchmark (92 junctions). Leaks are pressure-dependent, demand is uncertain and sensor noise is added. The same twin creates the training data and tests each valve plan before anyone acts.</p>
<figure><img src="data:image/png;base64,{image}"><figcaption>The running product: a leak drill with the alarm, suspected junctions, valves to close and the zone water balance.</figcaption></figure>

<h2>4. Simulation results</h2>
<p>40,000 simulated days: 28,000 to train, 6,000 to tune, 6,000 held out to score. Default layout: 20 pressure loggers and 27 flow meters.</p>
{table([["Measure", "Result"],
        ["Leak / no leak accuracy (single check)", f"{p(T['single_check']['accuracy'])} (precision {p(T['single_check']['precision'])}, recall {p(T['single_check']['recall'])})"],
        ["Right zone, first guess / exact junction in top five", f"{p(T['zone_top1'])} / {p(T['junction_top5'])}"],
        ["Same test days: threshold rule, logistic regression, random forest, network without memory", ", ".join(p(B[k]["detect"]) for k in ("Threshold alarm", "Logistic regression", "Random forest", "Neural network without memory"))],
        ["Tiny leaks flagged (hardest case)", p(T["recall_by_size"]["tiny"])]], [52, 48])}
<p><b>Outcome of the whole loop</b>, on {O['leak_days']} further leak days and {O['quiet_days']} leak-free days:</p>
{table([["Outcome", "Result"],
        ["Task completion: leak alarmed and correct zone named", p(O["detected_and_right_zone"])],
        ["Time from leak start to alarm", f"typical {O['median_hours_to_alarm']:.1f} hours; {p(O['within_4_hours'], 0)} within 4 hours"],
        ["Leak-free days with a false alarm", p(O["quiet_days_with_alarm"])],
        ["Water saved, as a share of what the leak would lose that day", f"{p(O['share_of_days_leak_water_saved']['0'], 0)} if valves close at once, {p(O['share_of_days_leak_water_saved']['2'], 0)} after 2 hours, {p(O['share_of_days_leak_water_saved']['4'], 0)} after 4 hours"],
        ["Cost of the zone plan", f"typically {p(O['median_demand_cut'], 0)} of network demand is without supply until repair"]], [52, 48])}
<p class="small">"Doing nothing" is taken as the leak running until midnight of the same day. A real leak often runs far longer, which this comparison does not count.</p>

<h2>5. Path to reality: hardware choices</h2>
{table([["Part", "Choice and reason", "Planning price"],
        ["Pressure loggers (10-20)", "Battery data logger, 0-10 bar transducer of 0.25% full scale or better (about 0.26 m, inside the 0.35 m noise used in training), IP68 because chambers flood", "₹25,000 each"],
        ["District flow meters (27)", "Electromagnetic meters, full bore where the pipe can be cut and insertion type where not; accuracy to be checked against the 0.5 L/s + 1% assumed", "₹1,50,000 each"],
        ["Communication", "NB-IoT or 4G, LoRaWAN where coverage is poor; one small packet per reading to save battery", "in pilot quote"],
        ["Computer", "An ordinary control-room PC; no GPU. A whole day of readings is scored in about 2 ms on a laptop", "existing"],
        ["Valves", "Existing manual valves closed by a crew; motorised valves only later, still approved by a person", "existing"]], [19, 63, 18])}
<p>The smallest good layout, 10 loggers and 27 meters, reaches {p(M['P10+DMA']['test']['zone_top1'])} zone accuracy and costs about ₹43 lakh at these assumed prices, which are not quotations and exclude installation. Without district meters, zone accuracy drops to {p(M['P10']['test']['zone_top1'])}.</p>
<p><b>Four steps to a real district:</b> (1) calibrate the hydraulic model to its pipes and readings; (2) run in shadow mode, acting on nothing; (3) retrain on local demand and noise; (4) verify with controlled hydrant draws, which act as known leaks without damaging anything.</p>

<h2>6. Expected impact and what is new</h2>
<ul><li>Hours instead of days to notice and place a leak, with the evidence shown to the operator.</li>
<li>Less water lost, and a clear view of who loses supply before a valve is touched.</li>
<li>A purchase rule for utilities: meter district boundaries before buying more pressure loggers.</li></ul>
<p>Leak detection itself is not new. Our contribution is the full, explainable loop in one system: alarm, location, re-simulated valve plans with the people affected, dispatch, resident reports as a second net, a pipe-risk map and measured advice on which sensors to buy.</p>

<h2>7. Technology readiness and limits</h2>
<p><b>TRL 4 (our assessment):</b> the integrated system works and is validated in a laboratory setting, here a hydraulic simulation. It is not TRL 5: nothing has been tested with physical sensors in a real network. The field node in the demo is virtual.</p>
<p><b>Limits:</b> with double sensor noise, detection falls to {p(S['double_noise']['detect'])}; with demand three times less predictable than in training, to {p(S['demand_x3']['detect'])}. Two leaks at once and a failed flow meter are untested.</p>

<h2>Open-source components and attribution</h2>
<p class="small">EPANET and the Net3 example (US EPA); WNTR (US EPA and Sandia National Laboratories); Python, NumPy, PyTorch, scikit-learn, NetworkX; FastAPI, Uvicorn, SQLite, bcrypt; React, React Router, Vite; IBM Plex fonts (IBM, Open Font License). The video narration is a synthetic voice.</p>
<p class="small">[1] D. Desai, "The cost of leakage: how water losses fuel unsustainable choices", Observer Research Foundation, 2025.</p>
"""

out = HERE / "JalRakshak_Concept_Note.pdf"
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page()
    page.set_content(HTML, wait_until="load")
    page.pdf(path=str(out), format="A4", print_background=True, margin={"top": "14mm", "bottom": "15mm", "left": "16mm", "right": "16mm"},
             display_header_footer=True, header_template="<span></span>",
             footer_template='<div style="font-size:7pt;width:100%;text-align:center;color:#777">JalRakshak AI · Concept note · <span class="pageNumber"></span> / <span class="totalPages"></span></div>')
    browser.close()
print("saved", out)
