# JalRakshak AI
### AI-Powered Leak Detection, Localization & Auto-Isolation for Urban Water Networks
**Track:** AI in Water Management · TiH Hackathon, E-Summit'26, IIT Bombay (TiH-IoT)

---

## 1. The Problem

Indian municipal water utilities lose an estimated 25-50% of treated water to
distribution-network leaks before it ever reaches a consumer - non-revenue
water that costs cities crores annually and accelerates groundwater
over-extraction. Leaks are typically found only after a visible surface
break or a consumer complaint, by which point a large volume has already
been lost and, often, a "burst" has caused service outages.

The core gap is not sensing - pressure loggers are cheap and widely
deployed - it is *interpretation*: turning a handful of noisy pressure
readings into an actionable answer to three questions utilities actually
need to answer in real time: **Is there a leak? Roughly where? And what do
I close right now to stop it?**

## 2. Our Solution

JalRakshak AI is a real-time leak detection, localization, and
auto-isolation system built and validated on a real hydraulic simulation
of a distribution network, not a toy dataset.

**Pipeline:**

1. **Simulate** the network hydraulically (EPANET/WNTR), including demand
   variation and sensor noise, to generate thousands of labelled
   leak/no-leak days.
2. **Detect**: a gradient-boosted classifier flags abnormal pressure
   residuals against each sensor's expected (no-leak) baseline.
3. **Confirm**: following real SCADA practice, an alarm is only raised
   after two consecutive abnormal readings - trading a short delay for
   far fewer false callouts.
4. **Localize**: a second classifier narrows a confirmed leak to one of
   10 graph-partitioned isolation zones.
5. **Isolate**: the system looks up that zone's real boundary pipes (the
   valves a utility would physically close) and proposes closing them.
6. **Quantify impact**: using the simulator's own leak-flow time series,
   we compute the litres actually saved by acting at the detection time
   versus letting the leak run the full day.

## 3. Why This Is Credible, Not a Toy Demo

We built this on **EPANET's Net3 benchmark network** (92 junctions, 117
pipes, 3 tanks, 2 reservoirs, 2 pumps) via **WNTR** - the same
research-grade hydraulic simulator and benchmark network used in published
leak-detection literature. This is a deliberate choice: it makes our
results reproducible and comparable to prior work, not dependent on a
hand-tuned toy network built just to look good in a demo.

The network is partitioned into **10 isolation zones** via graph-based
clustering, each with real candidate boundary pipes as its valve-isolation
points, and **10 pressure sensors** placed at each zone's highest-degree
("hub") junction - a realistic placement a utility would actually choose.

## 4. Honest, Real Results (not rounded up)

All numbers below are measured on a held-out test set of 16,500 labelled
readings (never seen during training), generated from 10,000 simulated
network-days with randomized leak location, size, timing, and day-to-day
demand variation:

| Model | Metric | Result |
|---|---|---|
| Leak detector (single reading) | Accuracy / Precision / Recall | 89.7% / 94.3% / 80.3% |
| Leak detector (confirmed alarm rule, used by the dashboard) | Accuracy / **Precision** / Recall | 84.1% / **98.2%** / 63.3% |
| Zone localizer (10 zones) | Accuracy | 55.5% |
| Exact-junction localizer (92 junctions) | Top-1 / Top-5 accuracy | 13.3% / 39.3% |

**Detection recall by leak severity** (test set): tiny leaks near the
sensor noise floor, 40%; small, 70%; medium, 89%; large bursts, 92%. This
pattern is physically genuine, not a bug we hid: a leak's detectability
depends on its distance from the nearest strong supply source as much as
its size, and tiny leaks genuinely sit near the sensor noise floor with
only 10 sensors on a 92-junction network - a limitation shared by every
pressure-based leak detection system, real or research.

We deliberately engineered out two dataset artifacts we found ourselves
during development (a model that implicitly learned "later in the day =
more likely leaking" from the random leak-start-time distribution, and a
model that inferred time-of-day from absolute - rather than
residual - pressure/flow readings). Both are documented in code comments
where they were fixed, because an honest system should be auditable, not
just a black box with a high accuracy headline.

**We are not claiming 95-97% across every task.** Zone-level localization
and leak detection (via the confirmed-alarm rule) are strong and
operationally useful. Exact single-junction localization from 10 sensors
is a genuinely hard, openly reported limitation - and still gives a
utility crew a short, ranked list of candidate junctions within an already
-isolated zone, which is a major head start over "somewhere in the city."

## 5. Technology Readiness Level

**TRL 4** - component/system validation in a relevant simulated
environment. We have:

- a working, trained, and tested ML pipeline running against a real
  hydraulic simulator (not mocked data anywhere in the stack),
- a functional end-to-end web application (auth, live network
  visualization, on-demand simulation, auto-isolation recommendation,
  and transparent model metrics),
- held-out generalization testing against unseen leak sizes, elevated
  sensor noise, and simulated sensor failure.

The natural next step (TRL 5) is validation against a real or
digital-twinned physical pilot network with real SCADA data, which is our
proposed post-hackathon roadmap.

## 6. Architecture

- **Simulation & ML (Python)**: WNTR/EPANET hydraulic engine, scikit-learn
  (HistGradientBoosting + RandomForest) models, trained via a
  multiprocessing-parallelized scenario generator.
- **Backend (FastAPI)**: serves the network topology, trained-model
  inference, and real-time simulation runs over a REST API; bearer-token
  authentication with bcrypt-hashed credentials.
- **Frontend (React + Tailwind)**: an original ocean-teal/navy visual
  identity (not a templated theme), with a live SVG network map, charted
  leak-probability timelines, and a fully transparent model-metrics page.

## 7. Team

**Team HackBots**

- Devaansh Sharma — Team Leader
- Nitin Singh

## 8. Repository & Demo

- GitHub: *[link to be added once repository access is confirmed]*
- Demo video (≤5 min): submitted alongside this concept note
