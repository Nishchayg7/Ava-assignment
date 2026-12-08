# DispatchLab presentation & defense guide

## Explain it like a beginner

Imagine a coordinator has five jobs and four technicians. They must decide who goes where. A bad decision is sending the only person who can fix a network outage to a simple job someone else could do. This app makes those decisions visible.

Each circle on the map is a technician; each square is a job. A dotted line means “this technician was assigned this job.” The colors on jobs communicate urgency: pink is critical, yellow is high, blue is normal.

There are two kinds of rules:

- **Hard rules:** impossible choices. A plumber cannot repair a network outage, and someone off shift cannot take a job. The system rejects those before it scores anything.
- **Soft rules:** valid choices we prefer one way or another. Here we prefer shorter trips, because shorter trips mean lower cost and faster arrival.

## A 4-minute demo script

1. “This is DispatchLab, a local field-service resource allocation engine. I chose this domain because skills, geography, and working hours are easy to reason about.”
2. Point to the board: “The left and right cards use exactly the same technicians and jobs. The only thing changing is the decision strategy.”
3. “The left is greedy. It takes jobs in urgency order and immediately gives each the nearest qualified person still free. It is simple and quick.”
4. “The right is batch optimal. It looks at all valid pairings before committing. Its first target is fulfilling as many jobs as possible; only then does it minimize total travel.”
5. Point at the metrics: “These give us a fair comparison: fulfillment rate, total travel, and average trip. We do not only optimize distance—an unfulfilled critical job would be a worse outcome.”
6. “The log explains every chosen assignment. If a job is open, the app says whether no one meets the hard rules or a qualified person was allocated elsewhere.”
7. “The backend is FastAPI, the visual app is React, and the map is an SVG grid. Everything runs locally with no API key.”
8. “For production scale, I would replace exhaustive search with min-cost flow or an operations-research solver, and add job duration, routing travel times, and re-optimization as events change.”

## Architecture in one breath

React requests the current scenario and posts it to FastAPI's comparison endpoint. FastAPI validates the data with Pydantic, evaluates eligibility, runs both algorithms, returns assignments plus metrics and explanations, and React draws the results.

## Likely questions—and concise answers

**Why not just always use the optimizer?**  Greedy is much faster and works naturally for live, one-at-a-time arrivals. A batch optimizer is strongest when we can wait briefly to consider a group of requests.

**Is this really optimal?**  For the small demo batch, yes: it exhaustively checks every valid assignment combination and uses a clear lexicographic objective—maximum fulfilled jobs first, least distance second. It is intentionally not appropriate for thousands of jobs because exhaustive combinations grow rapidly.

**Why not Hungarian?**  Hungarian efficiently solves one-to-one weighted matching, but real dispatch needs support for unassigned jobs and hard eligibility constraints. This small exact solver keeps the objective readable for the assessment. At scale I would formulate it as min-cost max-flow or use OR-Tools.

**What exactly counts as availability?**  The job's start and end must be entirely inside the technician's shift. This demo assigns at most one job per technician; that simplifies scheduling so the comparison focuses on allocation.

**How would you improve distance accuracy?**  Swap Euclidean grid distance for road travel time from an open routing engine, cache the matrix, and use time as a cost. The allocation layer would remain the same.

**How is the decision explained?**  Every candidate is tagged either eligible or with a rejection reason. Every accepted pair includes its measured distance. Open jobs include a direct reason too.

**What did the tests prove?**  One test shows that an invalid skill match is never assigned. The other constructs the classic flexible-vs-specialist trap and proves batch allocation fulfils two jobs where greedy fulfils one.

## Be candid about limitations

The map is a local coordinate grid, not real roads. Travel does not change during the day, job duration is not modeled, and only one job may be assigned to a technician in a batch. These are purposeful boundaries for a clear, testable assessment prototype—not claims about a complete commercial dispatch system.

## Before recording/submitting

- Run `pytest -q` in `backend`.
- Run `npm run build` in `frontend`.
- Start both services and click “Re-run allocation.”
- Explain the limitation before a reviewer has to ask it; it demonstrates engineering judgment.
