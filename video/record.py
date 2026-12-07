"""Records the narrated 1080p demo: real app, real clicks, AI voiceover.

    python video/record.py        (needs the built dashboard, Google Chrome and internet for the voice)
"""
import asyncio
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import edge_tts
import imageio_ffmpeg
from playwright.sync_api import expect, sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = Path(tempfile.mkdtemp(prefix="jalvideo"))
OUT = HERE / "JalRakshak_Demo_1080p.mp4"
BASE = "http://127.0.0.1:8402"
VOICE, RATE = "en-US-BrianMultilingualNeural", "-9%"  # calm, unhurried delivery
MARKS = {}  # when each word is spoken, for the subtitles
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

METRICS = json.loads((ROOT / "backend" / "models" / "metrics.json").read_text())
M = METRICS["P20+DMA"]
T = M["test"]
OUTCOME = json.loads((ROOT / "backend" / "models" / "outcomes.json").read_text())


def pct(v):
    return f"{v * 100:.1f} percent"


SAY = {
    "title": "This is JalRakshak A I, from team HackBots. It watches a city water network, finds the leak, and shows the operator which valves to close.",
    "problem": "Indian cities lose a large share of the water they treat. A 2025 estimate by the Observer Research Foundation puts water that earns no revenue near thirty eight percent, and leaks are a big part of it. Residents lose supply, and the utility loses water and money.",
    "idea": "Our approach is simple. A few pressure loggers, and the flow meters at zone boundaries, report every two hours. A neural network with memory perceives what changed, decides where the leak is, and plans the action.",
    "landing": "This is the working product. It runs on E P A net, the standard water network simulator, with a research network of ninety two junctions.",
    "resident": "It starts on the street. A resident needs no account. They tap their area on the map, say there is no water, and send. They get a reference number, in English, Hindi or Marathi.",
    "signin": "The utility team signs in with a role.",
    "overview": "This is the control room. Open alarms, water being lost right now, people affected, a live map, and the action queue, all on one screen.",
    "lab": "Now we break a pipe ourselves. We put a leak at junction thirty five, starting at four in the morning, and let the model read the day, one check at a time.",
    "alarm": "An alarm needs two abnormal checks in a row, so one noisy reading does not send a crew out. It names the zone, estimates the flow being lost, ranks the likely junctions, and shows the water balance that gave it away.",
    "plans": "Then it plans the response. Close the whole zone, or only the pipes around the suspect. Each option is simulated again, so you see the water saved, and who would lose supply.",
    "incident": "A person approves the plan. The system never closes a valve on its own. The resident report is linked to the alarm, the crew message is ready in three languages, and every action is recorded.",
    "board": "The dispatch board moves each job from detected, to approved, to isolated, to repaired. Crews are assigned right on the card.",
    "live": "Real field devices can send readings to the same model through a secure A P I. Here a virtual sensor node streams a leak day, packet by packet.",
    "risk": "The system also looks ahead. It shows which single pipes would cut people off if they failed, so the utility can add valves or spares before that day.",
    "models": f"On {M['test_days']} simulated days it never saw in training, it separates leak from no leak with {pct(T['single_check']['accuracy'])} accuracy, and its first guess for the zone is right {pct(T['zone_top1'])} of the time. That beats a simple threshold rule, and our own earlier network that had no memory.",
    "limits": f"We also tried to break it. With neighbourhood demand three times more unpredictable than in training, detection falls to {pct(M['stress']['demand_x3']['detect'])}. So a real city must retrain it on its own data.",
    "planner": f"Our most useful finding is about money. With the same twenty loggers, adding district flow meters lifts the right zone score from {pct(METRICS['P20']['test']['zone_top1'])} to {pct(T['zone_top1'])}.",
    "outcome": f"The outcome of the whole loop, on {OUTCOME['leak_days']} new leak days. {pct(OUTCOME['detected_and_right_zone'])} were caught with the right zone, typically within {OUTCOME['median_hours_to_alarm']:.0f} hours. With a crew closing the valves two hours later, {OUTCOME['share_of_days_leak_water_saved']['2'] * 100:.0f} percent of that day's leaking water is saved.",
    "reality": "To go real, we add battery pressure loggers and electromagnetic flow meters, sending over mobile networks to an ordinary computer. First we calibrate one district, run silently beside current practice, retrain, and test with a hydrant. Today this is technology readiness level four.",
    "close": "JalRakshak A I. Find the leak, and close the right valves, before it becomes a burst.",
}

def fonts():
    """The title cards are loaded as bare HTML, so the app's fonts are embedded in them."""
    base = ROOT / "frontend" / "node_modules" / "@fontsource"
    faces = ""
    for family, name, weight in (("Fraunces", "fraunces", 700), ("Mukta", "mukta", 400), ("Mukta", "mukta", 700)):
        data = base64.b64encode((base / name / "files" / f"{name}-latin-{weight}-normal.woff2").read_bytes()).decode()
        faces += f"@font-face{{font-family:'{family}';font-weight:{weight};src:url(data:font/woff2;base64,{data}) format('woff2')}}"
    return faces


CARD_CSS = "<style>" + fonts() + """*{margin:0;box-sizing:border-box}body{width:100vw;height:100vh;overflow:hidden;font-family:'Mukta','Segoe UI',sans-serif;color:#221f19;
background:#f6f1e6;display:flex;flex-direction:column;justify-content:center;padding:0 110px}
.k{font-size:19px;letter-spacing:.18em;text-transform:uppercase;color:#a9520f;font-weight:700;animation:up .7s both}
h1{font-family:'Fraunces',Georgia,serif;font-size:80px;line-height:1.1;letter-spacing:-.025em;margin:20px 0 26px;text-wrap:balance;animation:up .7s .15s both}h1 em{font-style:normal;color:#e0762a}
p{font-size:29px;line-height:1.45;color:#5f5949;max-width:1060px;animation:up .7s .35s both}small{position:absolute;left:110px;bottom:46px;font-size:17px;color:#6d6656}
.row{display:flex;gap:24px;margin-top:44px}.box{flex:1;background:#fff;border:1px solid #e8ddc8;border-radius:22px;padding:30px;box-shadow:0 18px 40px -26px rgba(36,31,25,.4);animation:up .7s both}
.box b{display:block;font-family:'Fraunces',Georgia,serif;font-size:32px;margin-bottom:10px;color:#14606b}.box span{font-size:22px;color:#5f5949;line-height:1.4}.box i{font-style:normal;color:#a9520f;font-weight:700;font-size:19px}
@keyframes up{from{opacity:0;transform:translateY(22px)}to{opacity:1;transform:none}}</style>"""

CARDS = {
    "title": '<div class="k">TiH Physical AI Hackathon · IIT Bombay · AI in Water Management</div><h1>JalRakshak <em>AI</em></h1><p>Leak detection, location and valve isolation planning for city water networks.</p><small>Team HackBots</small>',
    "problem": '<div class="k">The problem</div><h1>About <em>38%</em> of treated water<br>earns the city nothing.</h1><p>Leaks run unseen for days. By the time water surfaces, the loss has happened and the pipe may burst.</p><small>Average urban non-revenue water in India, as estimated by Observer Research Foundation (2025). Non-revenue water also includes unbilled and unauthorised use.</small>',
    "idea": '<div class="k">The idea</div><h1>Few sensors. <em>Clear answers.</em></h1><div class="row"><div class="box"><i>01</i><b>Sense</b><span>Pressure loggers and district flow meters, read every two hours</span></div><div class="box" style="animation-delay:.9s"><i>02</i><b>Think</b><span>A network with memory answers: leak? which zone? which junction?</span></div><div class="box" style="animation-delay:1.8s"><i>03</i><b>Act</b><span>Valve plans with water saved and who loses supply. A person approves.</span></div></div>',
    "outcome": f'<div class="k">Outcome · simulation</div><h1>From leak to action, <em>in hours.</em></h1><div class="row"><div class="box"><b>{OUTCOME["detected_and_right_zone"] * 100:.1f}%</b><span>of leaks alarmed with the correct zone</span></div><div class="box" style="animation-delay:.9s"><b>{OUTCOME["median_hours_to_alarm"]:.1f} hours</b><span>typical time from leak start to alarm</span></div><div class="box" style="animation-delay:1.8s"><b>{OUTCOME["share_of_days_leak_water_saved"]["2"] * 100:.0f}%</b><span>of that day\'s leak water saved, valves closed 2 hours after the alarm</span></div></div><small>{OUTCOME["leak_days"]} simulated leak days. Compared with the leak running until midnight.</small>',
    "reality": '<div class="k">Path to reality</div><h1>The hardware, <em>and the steps.</em></h1><div class="row"><div class="box"><i>SENSE</i><b>Loggers and meters</b><span>0 to 10 bar battery loggers, IP68. Electromagnetic district flow meters.</span></div><div class="box" style="animation-delay:.9s"><i>CONNECT</i><b>NB-IoT or 4G</b><span>LoRaWAN where coverage is poor. An ordinary PC, no GPU. Existing valves.</span></div><div class="box" style="animation-delay:1.8s"><i>PROVE</i><b>Four steps</b><span>Calibrate, shadow mode, retrain on local data, hydrant test.</span></div></div><small>TRL 4: validated in simulation. This hardware has not yet been bought or tested.</small>',
    "close": '<div class="k">JalRakshak AI</div><h1>Find the leak. Close the right valves.<br><em>Before it becomes a burst.</em></h1><p>Next step: a pilot on one real district metered area, retrained on its own readings.</p><small>Team HackBots · All results shown are from simulation · github.com/dev-1067/waterAi</small>',
}

OVERLAY = """
addEventListener('DOMContentLoaded', () => {
  if (!document.querySelector('.k')) {
    const c = document.createElement('div'); c.id = 'rec-cursor';
    c.style.cssText = 'position:fixed;left:0;top:0;width:22px;height:22px;margin:-11px 0 0 -11px;border-radius:50%;background:rgba(255,170,40,.55);border:2px solid #fff;box-shadow:0 2px 8px rgba(0,0,0,.4);z-index:99999;pointer-events:none;transition:left .55s ease,top .55s ease,transform .15s;';
    c.style.left = (sessionStorage.cx || 900) + 'px'; c.style.top = (sessionStorage.cy || 500) + 'px';
    document.body.appendChild(c);
    addEventListener('mousemove', e => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; sessionStorage.cx = e.clientX; sessionStorage.cy = e.clientY }, true);
    addEventListener('mousedown', () => c.style.transform = 'scale(.7)', true);
    addEventListener('mouseup', () => c.style.transform = '', true);
  }
});
"""


def duration(path):
    err = subprocess.run([FFMPEG, "-i", str(path)], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


async def speak():
    for name, text in SAY.items():
        for attempt in range(5):  # the free voice service sometimes drops a request
            try:
                audio, words = bytearray(), []
                async for part in edge_tts.Communicate(text, VOICE, rate=RATE, boundary="WordBoundary").stream():
                    if part["type"] == "audio":
                        audio += part["data"]
                    elif part["type"] == "WordBoundary":
                        words.append((part["offset"] / 1e7, (part["offset"] + part["duration"]) / 1e7, part["text"]))
                if not audio or not words:
                    raise edge_tts.exceptions.NoAudioReceived("empty reply")
                (WORK / f"{name}.mp3").write_bytes(bytes(audio))
                MARKS[name] = words
                break
            except edge_tts.exceptions.EdgeTTSException:
                if attempt == 4:
                    raise
                await asyncio.sleep(4 * (attempt + 1))


def lines(text, limit=76):
    """Cut the script into short one-line pieces, preferring sentence ends, then commas."""
    out, at = [], 0
    for sentence in re.split(r"(?<=[.?!])\s+", text):
        rest = sentence
        while len(rest) > limit:
            aim = min(limit, len(rest) // 2 + 8) if len(rest) < 2 * limit else limit
            cut = rest.rfind(", ", 24, aim + 1) + 1 or rest.rfind(" ", 0, aim + 1)
            out.append(rest[:cut].strip())
            rest = rest[cut:].strip()
        out.append(rest)
    spans = []
    for piece in out:
        a = text.index(piece, at)
        at = a + len(piece)
        spans.append((a, at, piece))
    return spans


def cues(name):
    """(start, end, line) inside one narration clip, timed from the spoken words."""
    text, placed, at = SAY[name], [], 0
    for start, end, word in MARKS[name]:
        i = text.find(word, at)
        if i >= 0:
            placed.append((i, start, end))
            at = i + len(word)
    found = []
    for a, b, line in lines(text):
        times = [(start, end) for i, start, end in placed if a <= i < b]
        if times:
            found.append([times[0][0], times[-1][1], line.replace("A P I", "API").replace("A I", "AI")])
    for k, cue in enumerate(found):
        cue[1] = min(cue[1] + 0.45, found[k + 1][0] if k + 1 < len(found) else cue[1] + 0.45)
    return found


class Film:
    def __init__(self, page):
        self.page, self.starts, self.lengths = page, {}, {k: duration(WORK / f"{k}.mp3") for k in SAY}
        self.name = None

    def scene(self, name):
        self.finish()
        self.name, self.starts[name] = name, time.time()
        print("scene", name, f"{self.lengths[name]:.1f}s", flush=True)

    def finish(self):
        if self.name:
            left = self.starts[self.name] + self.lengths[self.name] + 1.1 - time.time()  # a breath between scenes
            if left > 0:
                self.page.wait_for_timeout(left * 1000)

    def wait(self, seconds):
        self.page.wait_for_timeout(seconds * 1000)

    def click(self, locator, pause=0.5):
        locator.scroll_into_view_if_needed()
        box = locator.bounding_box()
        self.page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        self.wait(0.65)
        locator.click()
        self.wait(pause)

    def scroll(self, y, wait=1.2):
        self.page.evaluate(f"window.scrollTo({{top: {y}, behavior: 'smooth'}})")
        self.wait(wait)

    def show(self, locator, wait=1.2):
        locator.evaluate("e => e.scrollIntoView({behavior: 'smooth', block: 'center'})")
        self.wait(wait)


def goto(film, page, path, ready=".page-head"):
    film.finish()
    page.goto(BASE + path)
    page.wait_for_selector(ready)


def story(film, page):
    for name in ("title", "problem", "idea"):
        film.finish()
        page.set_content(CARD_CSS + CARDS[name])
        film.scene(name)

    goto(film, page, "/", ".chart-art circle")
    film.scene("landing")
    film.wait(3.5)
    for y in (650, 1450, 2300):
        film.scroll(y, 1.8)

    goto(film, page, "/report", '[data-node="35"]')
    film.scene("resident")
    film.wait(2)
    film.click(page.locator('[data-node="35"]'), 1)
    film.click(page.get_by_role("button", name="No water"), 0.8)
    page.get_by_label("Anything else?").press_sequentially("No supply since morning", delay=45)
    film.click(page.get_by_role("button", name="Send report"), 1.2)
    for lang in ("हिन्दी", "मराठी", "English"):
        film.click(page.get_by_role("button", name=lang), 0.5)

    goto(film, page, "/login", ".auth-form")
    film.scene("signin")
    film.wait(3)
    film.click(page.get_by_role("button", name="Admin", exact=True))
    expect(page.get_by_role("heading", level=1)).to_contain_text("Overview")

    film.scene("overview")
    film.wait(2.5)
    film.click(page.get_by_role("button", name="Zone 3", exact=True), 1.2)
    film.scroll(480, 2)
    film.scroll(0, 0.6)

    film.finish()
    film.click(page.get_by_role("navigation", name="Main").get_by_role("link", name="Leak Lab"))
    film.scene("lab")
    film.click(page.get_by_role("button", name="Pick the spot"))
    page.locator(".controls select").first.select_option("35")
    page.get_by_label("Leak size").fill("0.008")
    page.get_by_label("Leak start hour").fill("4")
    film.wait(2)
    film.click(page.get_by_role("button", name="Run the day"))
    expect(page.locator(".verdict")).to_be_visible(timeout=60000)

    film.scene("alarm")
    expect(page.locator(".verdict.bad")).to_be_visible(timeout=40000)
    expect(page.get_by_role("heading", name="What really happened")).to_be_visible(timeout=40000)
    film.wait(3)
    film.show(page.get_by_role("heading", name="Why: unexplained inflow per zone"), 3)
    film.show(page.get_by_role("heading", name="What really happened"), 2)

    film.scene("plans")
    film.show(page.get_by_role("heading", name="Isolation options"), 5)
    film.scroll(page.evaluate("window.scrollY") + 220)

    film.finish()
    film.click(page.get_by_role("link", name="Open incident"))
    expect(page.get_by_role("heading", level=1)).to_contain_text("Incident #")
    film.scene("incident")
    film.wait(1.5)
    film.click(page.get_by_role("button", name="Approve this plan").first, 1)
    film.show(page.get_by_role("heading", name="Crew message"), 1)
    for lang in ("हिन्दी", "मराठी"):
        film.click(page.get_by_role("button", name=lang, exact=True), 0.9)
    film.show(page.get_by_role("heading", name="History"), 1.5)

    goto(film, page, "/app/incidents/board", ".column-board")
    film.scene("board")
    film.wait(1.5)
    fresh = page.locator('[data-column="detected"] .ticket')
    if fresh.count():
        fresh.first.get_by_role("combobox").select_option("Crew A")
        film.wait(1.2)
        fresh.first.drag_to(page.locator('[data-column="approved"]'))

    goto(film, page, "/app/lab/live")
    film.scene("live")
    film.click(page.get_by_role("button", name="Stream a leak day"))
    film.wait(4)
    film.scroll(240)

    goto(film, page, "/app/network/risk", "tbody tr")
    film.scene("risk")
    film.wait(2)
    film.click(page.locator("tbody tr").first, 2)

    goto(film, page, "/app/insights/models")
    film.scene("models")
    film.wait(5)
    film.show(page.get_by_role("heading", name="Compared with simpler methods"), 3)

    film.scene("limits")
    film.show(page.get_by_role("heading", name="Stress tests"), 2)

    goto(film, page, "/app/insights/planner")
    film.scene("planner")
    film.wait(2.5)
    film.show(page.locator("table"), 2)

    for name in ("outcome", "reality"):
        film.finish()
        page.set_content(CARD_CSS + CARDS[name])
        film.scene(name)

    film.finish()
    page.evaluate("localStorage.clear()")
    film.scene("close")
    page.set_content(CARD_CSS + CARDS["close"])
    film.finish()
    film.wait(1.2)


def assemble(frames, film, t_end):
    t0 = film.starts["title"]
    frames = [f for f in frames if f[0] <= t_end]
    first = max((i for i, f in enumerate(frames) if f[0] <= t0 + 0.2), default=0)
    frames = frames[first:]
    lines = []
    for i, (t, path) in enumerate(frames):
        nxt = frames[i + 1][0] if i + 1 < len(frames) else t_end
        lines += [f"file '{path.as_posix()}'", f"duration {max(nxt - max(t, t0), 0.001):.4f}"]
    lines.append(f"file '{frames[-1][1].as_posix()}'")
    (WORK / "frames.txt").write_text("\n".join(lines))

    inputs, chains, labels = [], [], []
    for i, (name, start) in enumerate(film.starts.items(), 1):
        inputs += ["-i", str(WORK / f"{name}.mp3")]
        ms = int((start - t0 + 0.25) * 1000)
        chains.append(f"[{i}:a]adelay={ms}|{ms}[a{i}]")
        labels.append(f"[a{i}]")
    total = t_end - t0
    graph = ";".join(chains) + ";" + "".join(labels) + f"amix=inputs={len(labels)}:normalize=0,highpass=f=70,equalizer=f=3000:t=q:w=1.1:g=2,acompressor=threshold=-18dB:ratio=2.5:attack=8:release=160,loudnorm=I=-16:TP=-1.5:LRA=9,apad[a];" \
        f"[0:v]fps=30,scale=1920:1010:flags=lanczos:in_range=pc:out_range=tv,pad=1920:1080:0:0:color=0xefe8d8,ass=subs.ass,fade=t=in:d=0.5,fade=t=out:st={total - 0.8:.2f}:d=0.8,format=yuv420p[v]"
    timed = [(start - t0 + 0.25 + a, start - t0 + 0.25 + b, line) for name, start in film.starts.items() for a, b, line in cues(name)]

    def stamp(s, comma=True):
        h, m, sec = int(s // 3600), int(s % 3600 // 60), s % 60
        return f"{h:02d}:{m:02d}:{int(sec):02d},{int(sec % 1 * 1000):03d}" if comma else f"{h}:{m:02d}:{sec:05.2f}"

    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Segoe UI,40,&H00191F22,&H00000000,&H00000000,0,1,0,0,2,60,60,13,1

[Events]
Format: Layer, Start, End, Style, Text
"""
    nl = chr(10)
    events = [f"Dialogue: 0,{stamp(a, False)},{stamp(b, False)},Default,{line}" for a, b, line in timed]
    (WORK / "subs.ass").write_text(head + nl.join(events) + nl, encoding="utf-8")
    blocks = [nl.join((str(n), f"{stamp(a)} --> {stamp(b)}", line, "")) for n, (a, b, line) in enumerate(timed, 1)]
    OUT.with_suffix(".srt").write_text(nl.join(blocks), encoding="utf-8")

    subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(WORK / "frames.txt"), *inputs,
                    "-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "slow", "-crf", "20",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-t", f"{total:.2f}", str(OUT)], check=True, cwd=WORK)
    print(f"wrote {OUT} ({total:.0f} s, {len(timed)} subtitle lines)")


def main():
    asyncio.run(speak())
    env = {**os.environ, "JAL_DB": str(WORK / "demo.db")}
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8402", "--log-level", "warning"], cwd=ROOT / "backend", env=env)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(BASE + "/api/health", timeout=1)
                break
            except OSError:
                time.sleep(1)
        with sync_playwright() as p:
            # 1536x808 at 1.25x is 1920x1010: text stays readable, and 70 px below is left for subtitles
            browser = p.chromium.launch(channel="chrome", args=["--force-device-scale-factor=1.25", "--hide-scrollbars"])
            context = browser.new_context(no_viewport=True, color_scheme="light")
            page = context.new_page()
            cdp = context.new_cdp_session(page)
            cdp.send("Emulation.setDeviceMetricsOverride", {"width": 1536, "height": 808, "deviceScaleFactor": 1.25, "mobile": False})
            page.add_init_script(OVERLAY)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            frames = []

            def frame(event):
                path = WORK / f"f{len(frames):06d}.jpg"
                path.write_bytes(base64.b64decode(event["data"]))
                frames.append((event["metadata"]["timestamp"], path))
                cdp.send("Page.screencastFrameAck", {"sessionId": event["sessionId"]})

            cdp.on("Page.screencastFrame", frame)
            page.set_content(CARD_CSS + CARDS["title"])
            cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 94, "maxWidth": 1920, "maxHeight": 1080})
            page.wait_for_timeout(500)
            film = Film(page)
            story(film, page)
            t_end = time.time()
            cdp.send("Page.stopScreencast")
            browser.close()
            assert not errors, errors
    finally:
        server.terminate()
    assemble(frames, film, t_end)
    shutil.rmtree(WORK, ignore_errors=True)


if __name__ == "__main__":
    main()
