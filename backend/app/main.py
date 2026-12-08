"""Local API for comparing field-service allocation strategies."""
from __future__ import annotations

from datetime import time
from functools import lru_cache
from math import hypot
from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator

app = FastAPI(title="DispatchLab API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"], allow_headers=["*"],
)


class Point(BaseModel):
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)


class Technician(BaseModel):
    id: str
    name: str
    location: Point
    skills: list[str]
    shift_start: int = Field(ge=0, le=23)
    shift_end: int = Field(ge=1, le=24)

    @model_validator(mode="after")
    def valid_shift(self):
        if self.shift_end <= self.shift_start:
            raise ValueError("shift_end must be later than shift_start")
        return self


class Job(BaseModel):
    id: str
    title: str
    location: Point
    required_skill: str
    start_hour: int = Field(ge=0, le=23)
    end_hour: int = Field(ge=1, le=24)
    priority: Literal["Critical", "High", "Normal"] = "Normal"

    @model_validator(mode="after")
    def valid_window(self):
        if self.end_hour <= self.start_hour:
            raise ValueError("end_hour must be later than start_hour")
        return self


class Scenario(BaseModel):
    technicians: list[Technician]
    jobs: list[Job]


class AllocationRequest(Scenario):
    algorithm: Literal["greedy", "optimal"] = "greedy"


DEFAULT_SCENARIO = Scenario(
    technicians=[
        Technician(id="t1", name="Maya Chen", location=Point(x=19, y=24), skills=["HVAC", "Electrical"], shift_start=8, shift_end=17),
        Technician(id="t2", name="Noah Patel", location=Point(x=58, y=18), skills=["Plumbing"], shift_start=8, shift_end=16),
        Technician(id="t3", name="Elena Rossi", location=Point(x=72, y=67), skills=["Electrical", "Network"], shift_start=9, shift_end=18),
        Technician(id="t4", name="Sam Wilson", location=Point(x=36, y=74), skills=["HVAC", "Plumbing"], shift_start=10, shift_end=19),
    ],
    jobs=[
        Job(id="j1", title="Server room outage", location=Point(x=67, y=57), required_skill="Network", start_hour=10, end_hour=12, priority="Critical"),
        Job(id="j2", title="Leaking valve", location=Point(x=45, y=49), required_skill="Plumbing", start_hour=9, end_hour=11, priority="High"),
        Job(id="j3", title="AC inspection", location=Point(x=22, y=62), required_skill="HVAC", start_hour=11, end_hour=14, priority="Normal"),
        Job(id="j4", title="Panel fault", location=Point(x=28, y=30), required_skill="Electrical", start_hour=8, end_hour=10, priority="High"),
        Job(id="j5", title="Office rewiring", location=Point(x=88, y=82), required_skill="Electrical", start_hour=13, end_hour=16, priority="Normal"),
    ],
)

PRIORITY = {"Critical": 0, "High": 1, "Normal": 2}


def distance(a: Point, b: Point) -> float:
    return round(hypot(a.x - b.x, a.y - b.y), 1)


def eligible(technician: Technician, job: Job) -> tuple[bool, str]:
    if job.required_skill not in technician.skills:
        return False, f"Missing {job.required_skill} skill"
    if technician.shift_start > job.start_hour or technician.shift_end < job.end_hour:
        return False, "Outside shift availability"
    return True, "Eligible"


def candidate(technician: Technician, job: Job) -> dict:
    ok, reason = eligible(technician, job)
    miles = distance(technician.location, job.location)
    # Soft cost: distance dominates; a small priority factor favors critical work in a batch tie.
    cost = round(miles + PRIORITY[job.priority] * 0.25, 2)
    return {"technician_id": technician.id, "job_id": job.id, "eligible": ok,
            "reason": reason, "distance": miles, "cost": cost}


def result(algorithm: str, scenario: Scenario) -> dict:
    technicians, jobs = scenario.technicians, scenario.jobs
    candidates = {(t.id, j.id): candidate(t, j) for t in technicians for j in jobs}

    if algorithm == "greedy":
        assignments, used = [], set()
        # Sequential: urgent jobs first; select closest available eligible technician now.
        for job in sorted(jobs, key=lambda j: (PRIORITY[j.priority], j.start_hour, j.id)):
            options = [candidates[t.id, job.id] for t in technicians if t.id not in used and candidates[t.id, job.id]["eligible"]]
            if options:
                chosen = min(options, key=lambda c: (c["cost"], c["technician_id"]))
                assignments.append(chosen)
                used.add(chosen["technician_id"])
    else:
        # Exact exhaustive batch optimizer. Fine for a dispatch board's small batch;
        # maximizing completed jobs comes before minimizing total soft cost.
        ordered_jobs = sorted(jobs, key=lambda j: (PRIORITY[j.priority], j.start_hour, j.id))

        @lru_cache(maxsize=None)
        def solve(index: int, used: tuple[str, ...]):
            if index == len(ordered_jobs):
                return (), 0.0
            job = ordered_jobs[index]
            best_pairs, best_cost = solve(index + 1, used)  # leave unassigned
            best_key = (len(best_pairs), -best_cost)
            used_set = set(used)
            for tech in technicians:
                item = candidates[tech.id, job.id]
                if tech.id in used_set or not item["eligible"]:
                    continue
                pairs, cost = solve(index + 1, tuple(sorted((*used, tech.id))))
                proposed = (item,) + pairs
                proposed_cost = item["cost"] + cost
                key = (len(proposed), -proposed_cost)
                if key > best_key:
                    best_pairs, best_cost, best_key = proposed, proposed_cost, key
            return best_pairs, best_cost

        assignments, _ = solve(0, ())
        assignments = list(assignments)

    assigned_job_ids = {a["job_id"] for a in assignments}
    assigned_tech_ids = {a["technician_id"] for a in assignments}
    unassigned = []
    for job in jobs:
        if job.id not in assigned_job_ids:
            possible = [candidates[t.id, job.id] for t in technicians if candidates[t.id, job.id]["eligible"]]
            why = "All eligible technicians were allocated to other jobs" if possible else "No technician satisfies hard constraints"
            unassigned.append({"job_id": job.id, "reason": why})
    total_distance = round(sum(a["distance"] for a in assignments), 1)
    return {
        "algorithm": algorithm,
        "assignments": assignments,
        "unassigned": unassigned,
        "metrics": {"jobs_total": len(jobs), "fulfilled": len(assignments),
                    "unfulfilled": len(unassigned), "fulfillment_rate": round(100 * len(assignments) / len(jobs), 1) if jobs else 0,
                    "total_distance": total_distance,
                    "average_distance": round(total_distance / len(assignments), 1) if assignments else 0,
                    "technician_utilization": round(100 * len(assigned_tech_ids) / len(technicians), 1) if technicians else 0},
        "explanation": ("Jobs are considered one at a time by urgency; the nearest currently available qualified technician is selected."
                        if algorithm == "greedy" else
                        "All valid resource-job combinations are considered together. The optimizer first maximizes fulfilled jobs, then minimizes total travel distance."),
    }


@app.get("/api/scenario", response_model=Scenario)
def get_scenario() -> Scenario:
    return DEFAULT_SCENARIO


@app.get("/api/health")
def health() -> dict:
    """Small readiness check for local demos and deployment."""
    return {"status": "ok", "service": "DispatchLab API"}


@app.post("/api/allocate")
def allocate(request: AllocationRequest) -> dict:
    return result(request.algorithm, Scenario(technicians=request.technicians, jobs=request.jobs))


@app.post("/api/compare")
def compare(scenario: Scenario) -> dict:
    return {"greedy": result("greedy", scenario), "optimal": result("optimal", scenario)}
