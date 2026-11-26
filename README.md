# JalRakshak AI

AI-powered leak detection, localization, and auto-isolation for urban water
distribution networks. Built for the TiH Hackathon (Physical AI: From
Simulation to Reality), E-Summit'26, IIT Bombay - **AI in Water
Management** track.

Everything here runs against a real hydraulic simulation (EPANET/WNTR,
Net3 benchmark network) and real trained ML models - there is no mocked
data anywhere in the stack. See `docs/concept_note_draft.md` for the full
writeup, including honest (not inflated) model accuracy numbers.

## Running it locally (Windows/Mac/Linux)

### Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173, create an account, and explore. The venv and
node_modules folders are excluded from this archive since they're large
and machine-specific - the commands above regenerate them.

## Regenerating the dataset / retraining models (optional)

```bash
cd backend
python scripts/generate_dataset.py --scenarios 10000 --workers 4
python scripts/train_models.py
python scripts/analyze_detectability.py
```

Trained models are already included in `backend/models/` so this step is
optional unless you want to reproduce training from scratch.

## Project layout

```
backend/app/            FastAPI app: network sim, feature engineering, auth, API
backend/scripts/        Dataset generation + training scripts
backend/models/         Trained models + honest metrics reports (JSON)
backend/data/           Generated training/val/test CSVs + generalization sets
frontend/src/           React + Tailwind dashboard (landing, auth, ops dashboard)
docs/concept_note_draft.md   Hackathon concept note draft
video/out_1080p.mp4     Recorded demo walkthrough
```
