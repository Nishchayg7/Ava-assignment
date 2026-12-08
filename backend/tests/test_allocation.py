from fastapi.testclient import TestClient

from app.main import Job, Point, Scenario, Technician, app, result


def scenario(technicians, jobs):
    return Scenario(technicians=technicians, jobs=jobs)


def test_hard_skill_constraint_is_never_broken():
    data = scenario([Technician(id="t", name="A", location=Point(x=0, y=0), skills=["HVAC"], shift_start=8, shift_end=17)],
                    [Job(id="j", title="Wire", location=Point(x=1, y=1), required_skill="Electrical", start_hour=9, end_hour=10)])
    output = result("greedy", data)
    assert output["metrics"]["fulfilled"] == 0
    assert "hard constraints" in output["unassigned"][0]["reason"]


def test_optimal_can_beat_greedy_when_a_flexible_tech_is_needed_later():
    techs = [
        Technician(id="flex", name="Flexible", location=Point(x=0, y=0), skills=["HVAC", "Electrical"], shift_start=8, shift_end=17),
        Technician(id="hvac", name="HVAC only", location=Point(x=2, y=0), skills=["HVAC"], shift_start=8, shift_end=17),
    ]
    jobs = [
        Job(id="h", title="HVAC", location=Point(x=1, y=0), required_skill="HVAC", start_hour=9, end_hour=10, priority="High"),
        Job(id="e", title="Electrical", location=Point(x=0, y=1), required_skill="Electrical", start_hour=9, end_hour=10, priority="Normal"),
    ]
    data = scenario(techs, jobs)
    assert result("greedy", data)["metrics"]["fulfilled"] == 1
    assert result("optimal", data)["metrics"]["fulfilled"] == 2


def test_compare_api_returns_both_strategies_and_metrics():
    client = TestClient(app)
    sample = client.get("/api/scenario")
    assert sample.status_code == 200
    response = client.post("/api/compare", json=sample.json())
    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == {"greedy", "optimal"}
    assert payload["optimal"]["metrics"]["fulfilled"] >= payload["greedy"]["metrics"]["fulfilled"]


def test_health_endpoint_is_ready():
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_api_rejects_an_invalid_time_window():
    client = TestClient(app)
    sample = client.get("/api/scenario").json()
    sample["jobs"][0]["start_hour"] = 15
    sample["jobs"][0]["end_hour"] = 10
    response = client.post("/api/compare", json=sample)
    assert response.status_code == 422
