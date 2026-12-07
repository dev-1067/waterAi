# JalRakshak AI

**Find the leak. Close the right valves. Before it becomes a burst.**

Leak detection, location and isolation planning for city water networks.
Built by team HackBots for the TiH Physical AI Hackathon, IIT Bombay (track: AI in Water Management).

![Dashboard](docs/screens/dashboard.png)

## What it does

1. **Detects** a leak from pressure loggers and district flow meters, read every two hours.
2. **Locates** it: the zone, the five most likely junctions, an estimate of the flow being lost, and the zone water balance behind the decision.
3. **Confirms** with a second abnormal check before raising an alarm.
4. **Plans** the isolation, re-simulates it, and shows the water saved and who would lose supply.
5. **Dispatches** crews on a board that moves each job from approval to repair. A person approves every plan.
6. **Listens to residents** through a public page in English, Hindi and Marathi. Reports are matched to alarms, and unexplained ones are flagged.
7. **Looks ahead** with a pipe-risk map: which single pipe would cut people off if it failed.

Also: accounts with three roles, an audit trail, impact and response-time reports, a device API with a virtual sensor node, database backup, light and dark themes, and phone layouts.

## Results (simulation only)

Scored on 6,000 simulated days that were not used in training. Default layout: 20 pressure loggers, 27 flow meters.

| Measure | Result |
|---|---|
| Leak / no leak accuracy (single check) | 97.9% (precision 99.3%, recall 94.7%) |
| With the two-check alarm rule | precision 99.7%, recall 81.0% |
| Leak events caught | 95.9% |
| Leak-free days with a false alarm | 0.6% |
| Right zone, first guess | 98.0% |
| Exact junction in top five (of 92) | 94.8% |

**The model** is a two-layer recurrent network (GRU) that remembers earlier readings and never sees later ones. It is trained with PyTorch and runs with NumPy only.

**Compared with simpler methods** on the same test days (leak / no leak): threshold alarm 86.4%, logistic regression 92.9%, random forest 95.3%, a neural network without memory 97.1%, this network 97.9%.

**Leak flow estimate:** on 116 simulated alarms the typical (median) error was 4.5%.

**Sensor layouts:** with the same 10 pressure loggers, adding district flow meters raises zone accuracy from 69.4% to 97.9%.

**Limits:** nothing here has been validated on a real pipeline. Tiny leaks are flagged 62.1% of the time. When demand is three times less predictable than in training, detection falls to 68.3%.

## Outcomes of the whole loop (simulation)

On 600 further leak days and 200 leak-free days (`python scripts/outcomes.py`):

| Outcome | Result |
|---|---|
| Leak alarmed and correct zone named | 96.8% |
| Time from leak start to alarm | typically 2.9 hours; 95% within 4 hours |
| Leak-free days with a false alarm | 1.0% |
| Share of that day's leak water saved | 85% if valves close at once, 73% after 2 hours, 61% after 4 hours |
| Price of the zone plan | typically 9% of network demand without supply until repair |

## Path to reality

**Hardware choices:** battery pressure loggers (0-10 bar, 0.25% full scale or better, IP68); electromagnetic district flow meters (full bore, or insertion type where the pipe cannot be cut); NB-IoT or 4G, with LoRaWAN where coverage is poor; an ordinary control-room PC; existing manual valves.

**Steps:** calibrate the hydraulic model to one district, run in shadow mode, retrain on local data, verify with controlled hydrant draws.

**Technology readiness:** TRL 4 in our assessment (integrated system validated in simulation). Not yet tested with physical sensors.

## Run it

Needs Python 3.12 and Node 20 or newer.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Mac/Linux: source .venv/bin/activate
pip install -r backend/requirements.txt
cd frontend && npm install && npm run build && cd ../backend
python run.py
```

On Windows, after the first setup you can simply double-click `START.bat`.

Open http://127.0.0.1:8400 and use one of the demo account buttons (admin, operator, viewer), or create your own. The trained models are included. The demo accounts are for local use: remove them before putting this on a network.

## Test it

```bash
pip install -r backend/requirements-dev.txt
cd backend
python -m pytest -q          # API, database and model tests
python tests/e2e.py          # clicks through every page in Google Chrome
```

## Retrain from scratch (optional)

```bash
cd backend
python scripts/generate.py       # 40,000 simulated days
python scripts/train.py          # needs PyTorch; GPU optional
python scripts/robustness.py     # demand stress tests
python scripts/baselines.py      # comparison with simpler methods
python scripts/outcomes.py       # time to alarm and water saved
```

## Layout

```
backend/app/        hydraulics, features, NumPy inference, database, API routes
backend/scripts/    data generation, training, stress tests, baselines
backend/models/     trained weights and measured results
backend/tests/      API tests and browser end-to-end test
frontend/src/       React app (public pages, control room, admin)
submission/         concept note, pitch deck and abstract
video/              script that records the narrated demo
docs/round1/        the round 1 concept note (older model and numbers)
```

## Submission checklist

| Jury criterion | Where it is answered |
|---|---|
| Problem relevance and impact (20%) | Concept note sections 1 and 6; video opening |
| Technical depth of AI (25%) | Concept note section 2; Insights > Model results in the app |
| Simulation quality and results (20%) | Concept note sections 3 and 4; Leak Lab; video |
| Sim-to-real feasibility (20%) | Concept note sections 5 and 7; deck "Path to reality" |
| Innovation and originality (10%) | Concept note section 6 |
| Presentation and clarity (5%) | Video, concept note, deck |

## Open-source components

EPANET and the Net3 example (US EPA), WNTR (US EPA and Sandia National Laboratories), Python, NumPy, PyTorch, scikit-learn, NetworkX, FastAPI, Uvicorn, SQLite, bcrypt, React, React Router, Vite, Playwright and Fraunces, Mukta and IBM Plex fonts (Open Font License). The video narration is a synthetic voice.

## Data note

The network is EPANET's Net3 example, a research benchmark, not a real city. All readings, leaks and incidents are simulated. The history shown on first run is generated sample data and is labelled `sample` in the app.
