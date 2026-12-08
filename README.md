# DispatchLab — Resource Allocation Engine

DispatchLab is a local field-service dispatch application built for the technical assessment. It assigns technicians to incoming jobs while respecting skill and shift constraints, then compares two allocation strategies in a React dashboard.

## Quick start

Prerequisites: Python 3.10+ and Node.js 18+.

Open two terminals from this repository.

```bash
# terminal 1: API
cd backend
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

```bash
# terminal 2: UI
cd frontend
npm install
npm run dev
```

Visit the URL Vite prints (normally `http://localhost:5173`). No keys, paid services, or network map tiles are needed.

Run the backend tests:

```bash
cd backend
pytest -q
```

## Domain and data model

The selected domain is **field service**. A `Technician` has an ID, map position, skills, and shift start/end. A `Job` has a position, required skill, time window, and priority. An `Assignment` is returned as a technician/job pair with calculated travel distance, soft cost, and a human-readable eligibility explanation.

Coordinates are deliberately local 0–100 grid coordinates, rather than real GPS. This makes the demo deterministic and avoids external map dependencies.

## Constraints and scoring

Hard constraints (never broken):

- The technician possesses the job's required skill.
- The complete job time window falls inside that technician's shift.
- A technician can receive at most one job in this demonstration batch.

Soft objective: minimize straight-line travel distance. Priority determines the order used by Greedy and breaks batch ordering ties, but the batch optimizer's primary goal is to fulfil the maximum possible number of jobs.

## Strategies

| Strategy | How it works | Trade-off |
|---|---|---|
| Greedy | Sort urgent jobs first and give each the nearest currently unassigned eligible technician. | Fast and intuitive, but an early locally good choice can consume a flexible technician needed later. |
| Batch optimal | Exhaustively evaluates valid combinations for this small dispatch board. First maximize fulfilled jobs, then minimize total soft cost. | Better global decisions but grows exponentially; use Hungarian/min-cost flow or an OR solver at larger scale. |

The API exposes `GET /api/scenario`, `POST /api/allocate`, and `POST /api/compare`. The UI calls `/api/compare` and renders both maps side by side.

The dashboard includes a **Change the dispatch board** panel. Add a job or technician and it immediately re-runs both strategies against that in-memory scenario. Use **Reset sample** to restore the original data. This makes for a useful live demo without requiring a database.

## What the comparison teaches

Greedy is useful for streaming, real-time requests where milliseconds matter and assignments cannot wait. Batch optimization shines when several jobs arrive together and scarce flexible skills create competition. In the default data both strategies may fulfil the same number of jobs; the test fixture demonstrates the classic failure case where greedy assigns a flexible technician to an HVAC job and leaves an electrical-only job unserved, while batch allocation assigns the HVAC-only technician correctly.

## Presentation guide

See [PRESENTATION_GUIDE.md](PRESENTATION_GUIDE.md) for a plain-English walkthrough, demo script, likely defense questions, and honest limitations/future improvements.

## Submission verification checklist

- `pytest -q` reports five passing algorithm/API tests.
- `npm run build` creates the production frontend bundle.
- Start both services, load the dashboard, add one job, then use **Reset sample**.
- Do not include `frontend/node_modules`, `frontend/dist`, or `backend/.venv` in a zip submission (already covered by `.gitignore`).
