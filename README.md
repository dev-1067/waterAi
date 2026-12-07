# JalRakshak AI

**Find the leak. Close the right valves. Before it becomes a burst.**

Leak detection, location and isolation planning for city water networks.
Built by team HackBots for the TiH Physical AI Hackathon, IIT Bombay (track: AI in Water Management).

![Dashboard](docs/screens/dashboard.png)

## What it does

1. **Detects** a leak from pressure loggers and district flow meters, read every two hours.
2. **Locates** it: the zone, and the five most likely junctions.
3. **Confirms** with a second abnormal check before raising an alarm.
4. **Plans** the isolation, re-simulates it, and shows the water saved and who would lose supply.
5. **Leaves the decision to a person**, with an incident record, crew message (English, Hindi, Marathi) and audit trail.

## Results (simulation only)

Scored on 6,000 simulated days that were not used in training. Default layout: 20 pressure loggers, 27 flow meters.

| Measure | Result |
|---|---|
| Leak / no leak accuracy (single check) | 97.1% (precision 99.1%, recall 92.8%) |
| With the two-check alarm rule | precision 99.7%, recall 78.9% |
| Leak events caught | 95.4% |
| Right zone, first guess | 96.8% |
| Exact junction in top five (of 92) | 94.1% |

**Compared with simpler methods** on the same inputs and test days (leak / no leak): threshold alarm 86.4%, logistic regression 92.9%, random forest 95.2%, this network 97.1%.

**Sensor layouts:** with the same 10 pressure loggers, adding district flow meters raises zone accuracy from 66.0% to 96.9%.

**Limits:** nothing here has been validated on a real pipeline. Tiny leaks are flagged 56.7% of the time. When demand is three times less predictable than in training, detection falls to 66.0%.

## Run it

Needs Python 3.12 and Node 20 or newer.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Mac/Linux: source .venv/bin/activate
pip install -r backend/requirements.txt
cd frontend && npm install && npm run build && cd ../backend
python run.py
```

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
```

## Layout

```
backend/app/        hydraulics, features, NumPy inference, database, FastAPI
backend/scripts/    data generation, training, stress tests, baselines
backend/models/     trained weights and measured results
backend/tests/      API tests and browser end-to-end test
frontend/src/       React console (landing, sign-in, operations, admin)
submission/         pitch deck and abstract
video/              script that records the narrated demo
docs/round1/        the round 1 concept note (older model and numbers)
```

## Data note

The network is EPANET's Net3 example, a research benchmark, not a real city. All readings, leaks and incidents are simulated.
