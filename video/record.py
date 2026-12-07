"""Records the narrated 1080p demo: real app, real clicks, AI voiceover.

    python video/record.py        (needs the built dashboard, Google Chrome and internet for the voice)
"""
import asyncio
import base64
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
VOICE, RATE = "en-IN-PrabhatNeural", "+3%"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

SAY = {
    "title": "This is JalRakshak A I, by team HackBots. It finds leaks in a city water network, and tells the operator which valves to close.",
    "problem": "Indian cities lose a large share of the water they treat. A 2025 estimate by the Observer Research Foundation puts water that earns no revenue near thirty eight percent, and leaks are a big part of it. Many are noticed only when water surfaces, or people complain.",
    "idea": "Our idea is simple. Place a few pressure loggers on the network, and read the flow meters at zone boundaries. Every two hours, a neural network compares what it reads with what a healthy network should read.",
    "landing": "Here is the working product. Everything you see runs on a hydraulic simulation of Net 3, a standard benchmark network with ninety two junctions.",
    "signin": "Each person signs in with a role. Admins configure, operators act, and viewers only look.",
    "dashboard": "The dashboard shows open incidents, the water saved in our drills, and the health of all ten zones.",
    "lab": "In the Leak Lab we create a leak ourselves. We choose junction thirty five, and start it at four in the morning. The model then reads the network, check by check.",
    "alarm": "An alarm needs two abnormal checks in a row, so one noisy reading does not send a crew out. It names the zone, ranks the most likely junctions, and then we compare that with the truth.",
    "plans": "Next it plans the response: close the whole zone, or only the pipes around the suspect. Each plan shows the water saved, and who would lose supply. Water saved comes from running the simulation again with those valves closed.",
    "incident": "A person approves the plan. The system never closes a valve on its own. The message for the crew is ready in English, Hindi and Marathi, and every action is logged.",
    "live": "Field devices can send readings to the same model through an A P I. Here a virtual sensor node streams a leak day, packet by packet.",
    "models": "On six thousand simulated days it never saw in training, it tells leak from no leak with ninety seven point one percent accuracy, and its first guess for the zone is right ninety six point eight percent of the time.",
    "limits": "We also tried to break it. It holds up with double sensor noise, or a dead logger. But when demand is three times more unpredictable than in training, detection falls to sixty six percent. A real city needs retraining on its own data.",
    "planner": "Our biggest finding is about money. Adding pressure loggers helped only a little. Adding district flow meters lifted zone accuracy from sixty six to ninety seven percent, with the same ten loggers.",
    "themes": "The console works in light and dark, with menus in three languages.",
    "close": "JalRakshak A I. Find the leak, close the right valves, before it becomes a burst. Our next step is a pilot on one real district of a city network.",
}

CARD_CSS = """<style>*{margin:0;box-sizing:border-box}body{width:100vw;height:100vh;overflow:hidden;font-family:'Segoe UI',sans-serif;color:#eaf7fa;
background:radial-gradient(circle at 82% 80%,#1f8f9c 0,transparent 42%),linear-gradient(145deg,#041d2b,#0a3f57 70%,#0f6670);display:flex;flex-direction:column;justify-content:center;padding:0 110px}
.k{font-size:19px;letter-spacing:.22em;text-transform:uppercase;color:#7fe0d4;font-weight:700;animation:up .7s both}
h1{font-size:86px;line-height:1.06;letter-spacing:-.025em;margin:22px 0 26px;text-wrap:balance;animation:up .7s .15s both}h1 em{font-style:normal;color:#5fd6c8}
p{font-size:29px;line-height:1.45;color:#bfe0e7;max-width:1060px;animation:up .7s .35s both}small{position:absolute;left:110px;bottom:46px;font-size:16px;color:#8fbcc6}
.row{display:flex;gap:26px;margin-top:44px}.box{flex:1;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.16);border-radius:20px;padding:32px;animation:up .7s both}
.box b{display:block;font-size:34px;margin-bottom:10px;color:#fff}.box span{font-size:22px;color:#bfe0e7;line-height:1.4}.box i{font-style:normal;color:#5fd6c8;font-weight:700;font-size:20px}
@keyframes up{from{opacity:0;transform:translateY(22px)}to{opacity:1;transform:none}}</style>"""

CARDS = {
    "title": '<div class="k">TiH Physical AI Hackathon · IIT Bombay · AI in Water Management</div><h1>JalRakshak <em>AI</em></h1><p>Leak detection, location and valve isolation planning for city water networks.</p><small>Team HackBots</small>',
    "problem": '<div class="k">The problem</div><h1>About <em>38%</em> of treated water<br>earns the city nothing.</h1><p>Leaks run unseen for days. By the time water surfaces, the loss has happened and the pipe may burst.</p><small>Average urban non-revenue water in India, as estimated by Observer Research Foundation (2025). Non-revenue water also includes unbilled and unauthorised use.</small>',
    "idea": '<div class="k">The idea</div><h1>Few sensors. <em>Clear answers.</em></h1><div class="row"><div class="box"><i>01</i><b>Sense</b><span>Pressure loggers and district flow meters, read every two hours</span></div><div class="box" style="animation-delay:.9s"><i>02</i><b>Think</b><span>One neural network answers: leak? which zone? which junction?</span></div><div class="box" style="animation-delay:1.8s"><i>03</i><b>Act</b><span>Valve plans with water saved and who loses supply. A person approves.</span></div></div>',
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
                await edge_tts.Communicate(text, VOICE, rate=RATE).save(str(WORK / f"{name}.mp3"))
                break
            except edge_tts.exceptions.EdgeTTSException:
                if attempt == 4:
                    raise
                await asyncio.sleep(4 * (attempt + 1))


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
            left = self.starts[self.name] + self.lengths[self.name] + 0.6 - time.time()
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


def story(film, page):
    for name in ("title", "problem", "idea"):
        film.finish()
        page.set_content(CARD_CSS + CARDS[name])
        film.scene(name)

    film.finish()
    page.goto(BASE)
    page.wait_for_selector(".hero-net circle")
    film.scene("landing")
    film.wait(4)
    for y in (700, 1500, 2300):
        film.scroll(y, 1.8)

    film.finish()
    page.goto(BASE + "/login")
    page.wait_for_selector(".auth-form")
    film.scene("signin")
    film.wait(2.5)
    film.click(page.get_by_role("button", name="Admin", exact=True))
    expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()

    film.scene("dashboard")
    film.wait(1.5)
    film.click(page.get_by_role("button", name="Zone 7").first, 1)
    film.scroll(500, 1.5)
    film.scroll(0)

    film.scene("lab")
    film.click(page.get_by_role("link", name="Run a leak drill"))
    film.click(page.get_by_role("button", name="Pick the spot"))
    page.locator("select").first.select_option("35")
    sliders = page.locator(".controls input[type=range]")
    sliders.nth(0).fill("0.008")
    sliders.nth(1).fill("4")
    film.wait(2.5)
    film.click(page.get_by_role("button", name="Run the day"))
    expect(page.locator(".verdict")).to_be_visible(timeout=60000)
    film.scroll(210, 0.5)

    film.scene("alarm")
    expect(page.locator(".verdict.bad")).to_be_visible(timeout=40000)
    expect(page.get_by_text("What really happened")).to_be_visible(timeout=40000)
    film.wait(2)
    film.show(page.get_by_text("What really happened"), 2)

    film.scene("plans")
    film.show(page.get_by_text("Isolation options"), 5)
    film.scroll(page.evaluate("window.scrollY") + 260)

    film.scene("incident")
    film.click(page.get_by_role("link", name="Open incident"))
    expect(page.get_by_role("heading", level=1)).to_contain_text("Incident #")
    film.wait(1)
    film.click(page.get_by_role("button", name="Approve this plan").first, 1)
    for lang in ("हिन्दी", "मराठी"):
        film.click(page.get_by_role("button", name=lang), 1)
    film.show(page.get_by_placeholder("Add a note from the field"), 1)

    film.finish()
    page.goto(BASE + "/app/live")
    page.wait_for_selector(".page-head")
    film.scene("live")
    film.click(page.get_by_role("button", name="Stream a leak day"))
    film.wait(4)
    film.scroll(260)

    film.finish()
    page.goto(BASE + "/app/models")
    page.wait_for_selector(".stats")
    film.scene("models")
    film.wait(6)
    film.scroll(240)

    film.scene("limits")
    film.show(page.get_by_text("Stress tests"), 2)
    film.scroll(page.evaluate("document.body.scrollHeight"))

    film.finish()
    page.goto(BASE + "/app/planner")
    page.wait_for_selector(".page-head")
    film.scene("planner")
    film.wait(3)
    film.show(page.locator("table"), 2)

    film.scene("themes")
    film.scroll(0, 0.4)
    film.click(page.get_by_role("link", name="Dashboard"), 0.3)
    film.click(page.get_by_role("button", name="dark theme").first, 0.4)
    film.click(page.locator(".top .lang button").nth(2), 0.6)
    film.click(page.locator(".top .lang button").nth(0), 0.2)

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
    graph = ";".join(chains) + ";" + "".join(labels) + f"amix=inputs={len(labels)}:normalize=0,loudnorm=I=-16:TP=-1.5,apad[a];" \
        f"[0:v]fps=30,scale=1920:1080:flags=lanczos:in_range=pc:out_range=tv,fade=t=in:d=0.5,fade=t=out:st={total - 0.8:.2f}:d=0.8,format=yuv420p[v]"
    subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(WORK / "frames.txt"), *inputs,
                    "-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "slow", "-crf", "20",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-t", f"{total:.2f}", str(OUT)], check=True)

    def stamp(s):
        return f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{int(s % 60):02d},{int(s % 1 * 1000):03d}"

    srt, n = [], 0
    for name, start in film.starts.items():
        parts = re.split(r"(?<=[.?])\s+", SAY[name].replace("A I", "AI").replace("A P I", "API"))
        at, size = start - t0 + 0.25, sum(len(p) for p in parts)
        for p in parts:
            span = film.lengths[name] * len(p) / size
            n += 1
            srt.append(f"{n}\n{stamp(at)} --> {stamp(at + span)}\n{p}\n")
            at += span
    OUT.with_suffix(".srt").write_text("\n".join(srt), encoding="utf-8")
    print(f"wrote {OUT} ({total:.0f} s)")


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
            # 1536x864 at 1.25x is exactly 1920x1080, with text large enough to read on a projector
            browser = p.chromium.launch(channel="chrome", args=["--force-device-scale-factor=1.25", "--hide-scrollbars"])
            context = browser.new_context(no_viewport=True)
            page = context.new_page()
            cdp = context.new_cdp_session(page)
            cdp.send("Emulation.setDeviceMetricsOverride", {"width": 1536, "height": 864, "deviceScaleFactor": 1.25, "mobile": False})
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
