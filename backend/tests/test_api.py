"""API, database and model tests. Run from backend/:  python -m pytest -q"""
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

os.environ["JAL_DB"] = str(Path(tempfile.mkdtemp()) / "test.db")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from app import db  # noqa: E402
from app.main import app, state  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def auth(client, role):
    r = client.post("/api/auth/login", json={"email": f"{role}@jalrakshak.app", "password": db.DEMO_PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="module")
def admin(client):
    return auth(client, "admin")


@pytest.fixture(scope="module")
def operator(client):
    return auth(client, "operator")


@pytest.fixture(scope="module")
def viewer(client):
    return auth(client, "viewer")


def big_leak(client, headers, **extra):
    body = {"mode": "junction", "junction": "35", "area_m2": 0.008, "start_hour": 4, "seed": 5, **extra}
    r = client.post("/api/simulate", json=body, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_health_and_public(client):
    assert client.get("/api/health").json()["status"] == "ok"
    p = client.get("/api/public").json()
    assert 0.5 < p["detect_accuracy"] <= 1 and len(p["topology"]["nodes"]) == 97


@pytest.mark.parametrize("path", ["/api/topology", "/api/metrics", "/api/incidents", "/api/dashboard", "/api/events", "/api/settings",
                                  "/api/analytics", "/api/criticality", "/api/crews", "/api/reports"])
def test_pages_need_a_session(client, admin, path):
    assert client.get(path).status_code == 401
    assert client.get(path, headers=admin).status_code == 200


def test_register_login_logout(client):
    new = {"email": "new.person@example.com", "password": "Water1234", "name": "New Person"}
    r = client.post("/api/auth/register", json=new)
    assert r.status_code == 200 and r.json()["user"]["role"] == "operator"
    assert "password" not in r.json()["user"]
    head = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.post("/api/auth/register", json=new).status_code == 400
    assert client.post("/api/auth/register", json={**new, "email": "bad", }).status_code == 400
    assert client.post("/api/auth/register", json={**new, "email": "x@example.com", "password": "short"}).status_code == 400
    assert client.patch("/api/auth/me", json={"name": "Renamed"}, headers=head).json()["name"] == "Renamed"
    assert client.patch("/api/auth/me", json={"old_password": "nope", "new_password": "Water5678"}, headers=head).status_code == 400
    assert client.patch("/api/auth/me", json={"old_password": "Water1234", "new_password": "Water5678"}, headers=head).status_code == 200
    assert client.post("/api/auth/login", json={"email": new["email"], "password": "Water5678"}).status_code == 200
    client.post("/api/auth/logout", headers=head)
    assert client.get("/api/auth/me", headers=head).status_code == 401


def test_wrong_password_locks_out(client):
    creds = {"email": "locked@example.com", "password": "wrong-1234"}
    codes = [client.post("/api/auth/login", json=creds) for _ in range(6)]
    assert all(c.status_code == 401 for c in codes) and "Too many" in codes[-1].json()["detail"]


def test_big_leak_is_detected_in_the_right_zone(client, operator):
    r = big_leak(client, operator)
    assert r["alarm"], "an 80 cm2 leak must raise an alarm"
    assert r["alarm"]["zone"] == r["truth"]["zone"]
    assert r["alarm"]["hour"] >= r["truth"]["start_hour"]
    assert {p["kind"] for p in r["alarm"]["plans"]} == {"zone", "pinpoint"}
    assert r["incident_id"]
    for plan in r["alarm"]["plans"]:
        assert 0 <= plan["saved_litres"] <= r["no_action_litres"] + 1


def test_quiet_day_raises_nothing(client, operator):
    r = client.post("/api/simulate", json={"mode": "none", "seed": 3}, headers=operator).json()
    assert r["alarm"] is None and r["incident_id"] is None and r["no_action_litres"] == 0


def test_bad_simulation_input(client, operator):
    for body in ({"mode": "junction"}, {"mode": "junction", "junction": "nope"}, {"mode": "bogus"}, {"area_m2": 5}):
        assert client.post("/api/simulate", json=body, headers=operator).status_code in (400, 422)


def test_dead_logger_and_noise_still_work(client, operator):
    lay = client.get("/api/topology", headers=operator).json()["loggers"][0]
    assert big_leak(client, operator, dead_logger=lay, noise=2, save=False)["alarm"]


def test_incident_workflow_and_roles(client, admin, operator, viewer):
    iid = big_leak(client, operator)["incident_id"]
    url = f"/api/incidents/{iid}/action"
    assert client.post(url, json={"action": "approve", "plan": "zone"}, headers=viewer).status_code == 403
    assert client.post(url, json={"action": "repair"}, headers=operator).status_code == 409
    for action, status in (("approve", "approved"), ("isolate", "isolated"), ("repair", "repaired"), ("reopen", "detected"), ("dismiss", "dismissed")):
        r = client.post(url, json={"action": action, "plan": "zone" if action == "approve" else None}, headers=operator)
        assert r.status_code == 200 and r.json()["status"] == status, (action, r.text)
    assert client.post(url, json={"action": "note", "text": ""}, headers=operator).status_code == 400
    assert client.post(url, json={"action": "assign", "text": "=HACK()"}, headers=operator).status_code == 400
    assert client.post(url, json={"action": "assign", "text": "Crew B"}, headers=operator).json()["assignee"] == "Crew B"
    db.execute("UPDATE incidents SET assignee='=HACK()' WHERE id=?", (iid,))
    csv = client.get("/api/incidents.csv", headers=viewer).text
    assert "'=HACK()" in csv
    assert client.delete(f"/api/incidents/{iid}", headers=operator).status_code == 403
    assert client.delete(f"/api/incidents/{iid}", headers=admin).status_code == 200
    assert client.get(f"/api/incidents/{iid}", headers=admin).status_code == 404


def test_viewer_cannot_create_or_configure(client, viewer, operator):
    assert big_leak(client, viewer)["incident_id"] is None
    assert client.put("/api/settings", json={"water_cost_per_kl": 1}, headers=operator).status_code == 403
    assert client.get("/api/users", headers=viewer).status_code == 403
    assert "device_key" not in client.get("/api/settings", headers=viewer).json()


def test_admin_settings_and_team(client, admin):
    assert client.put("/api/settings", json={"layout": "nope"}, headers=admin).status_code == 400
    assert client.put("/api/settings", json={"layout": "P10"}, headers=admin).json()["layout"] == "P10"
    assert len(client.get("/api/topology", headers=admin).json()["loggers"]) == 10
    client.put("/api/settings", json={"layout": "P20+DMA"}, headers=admin)
    uid = client.post("/api/auth/register", json={"email": "temp@example.com", "password": "Water1234"}).json()["user"]["id"]
    assert client.patch(f"/api/users/{uid}", json={"role": "viewer"}, headers=admin).status_code == 200
    assert client.patch("/api/users/1", json={"role": "viewer"}, headers=admin).status_code == 400
    assert client.delete(f"/api/users/{uid}", headers=admin).status_code == 200


def test_device_ingest(client, admin):
    cfg = client.get("/api/node-config", headers=admin).json()
    svc = state["svc"]
    lay, _ = svc.layout("P20+DMA")
    packet = {"check": 0, "pressures": svc.base_p[0, lay.p_idx].tolist(), "flows": svc.base_q[0, lay.q_idx].tolist()}
    assert len(packet["pressures"]) == len(cfg["loggers"])
    assert client.post("/api/ingest", json=packet).status_code == 401
    key = {"X-Device-Key": client.get("/api/settings", headers=admin).json()["device_key"]}
    r = client.post("/api/ingest", json=packet, headers=key)
    assert r.status_code == 200 and r.json()["probability"] < 0.5
    assert client.post("/api/ingest", json={**packet, "flows": [1]}, headers=key).status_code == 400
    assert client.get("/api/live", headers=admin).json()


def test_virtual_node_stream(client, operator):
    out = [client.post(f"/api/live/demo?check={i}", json={"mode": "random", "seed": 11}, headers=operator).json() for i in range(11)]
    assert any(o["confirmed"] for o in out)
    assert client.post("/api/live/demo?check=99", json={"seed": 1}, headers=operator).status_code == 400


def test_isolation_graph():
    svc = state["svc"]
    assert svc.cut_off([]) == []
    for z in range(10):
        lost = svc.cut_off(svc.zone_valves(z))
        assert set(lost) <= set(svc.net.junctions)


def test_features_are_causal():
    """A reading must never change because of a later one (no peeking into the future)."""
    svc = state["svc"]
    lay, _ = svc.layout("P20+DMA")
    P = svc.base_p[:, lay.p_idx][None].copy()
    Q = svc.base_q[:, lay.q_idx][None].astype(np.float32)
    first = lay.features(P, Q, svc.base_p, svc.base_q)[0]
    P2, Q2 = P.copy(), Q.copy()
    P2[0, 6:] -= 5
    Q2[0, 6:] += 0.1
    second = lay.features(P2, Q2, svc.base_p, svc.base_q)[0]
    assert np.allclose(first[:6], second[:6]) and not np.allclose(first[6:], second[6:])


def test_model_is_causal():
    """The answer for a check must not change when later readings change."""
    svc = state["svc"]
    lay, model = svc.layout("P20+DMA")
    x = np.random.default_rng(0).normal(0, 1, (11, len(model.w["mean"]))).astype(np.float32)
    x2 = x.copy()
    x2[6:] += 3
    a, b = model(x), model(x2)
    assert np.allclose(a[0][:6], b[0][:6]) and np.allclose(a[1][:6], b[1][:6]) and not np.allclose(a[1][6:], b[1][6:])
    batch = model(np.stack([x, x2]))
    assert np.allclose(batch[0][0], a[0], atol=1e-5) and np.allclose(batch[0][1], b[0], atol=1e-5)


def test_dashboard_served_and_no_path_escape(client):
    assert "JalRakshak" in client.get("/").text
    assert "JalRakshak" in client.get("/app/incidents").text
    assert client.get("/api/nothing").status_code == 404
    assert "def " not in client.get("/%2e%2e/%2e%2e/backend/app/db.py").text


# ----------------------------------------------------------- residents
def test_resident_report_links_to_the_alarm(client, operator, viewer):
    state["hits"].clear()
    r = big_leak(client, operator)
    zone_junction = r["truth"]["leak"]
    filed = client.post("/api/public/report", json={"kind": "leak", "junction": zone_junction, "note": "Road is wet"}).json()
    assert filed["ref"].startswith("JR-") and filed["matched"]
    assert client.get(f"/api/public/report/{filed['ref'].lower()}").json()["status"] == "linked"
    inc = client.get(f"/api/incidents/{r['incident_id']}", headers=viewer).json()
    assert inc["reports"] and inc["crew_order"]
    url = f"/api/incidents/{r['incident_id']}/action"
    client.post(url, json={"action": "approve", "plan": "zone"}, headers=operator)
    status = client.get("/api/public/status").json()
    assert status["zones"][r["alarm"]["zone"]]["state"] in ("shutoff planned", "supply off")
    plan = next(p for p in r["alarm"]["plans"] if p["kind"] == "zone")
    assert set(plan["cut_off"]) <= set(status["junctions"])
    client.post(url, json={"action": "isolate"}, headers=operator)
    client.post(url, json={"action": "repair"}, headers=operator)
    assert client.get(f"/api/public/report/{filed['ref']}").json()["status"] == "closed"


def test_resident_report_input_and_limit(client, operator):
    state["hits"].clear()
    assert client.post("/api/public/report", json={"kind": "leak", "junction": "nowhere"}).status_code == 400
    assert client.post("/api/public/report", json={"kind": "fire", "junction": "35"}).status_code == 422
    assert client.post("/api/public/report", json={"kind": "leak", "junction": "35", "note": "x" * 500}).status_code == 422
    codes = [client.post("/api/public/report", json={"kind": "dirty_water", "junction": "35"}).status_code for _ in range(8)]
    assert codes[-1] == 429
    assert client.get("/api/public/report/JR-000000").status_code == 404
    rid = client.get("/api/reports", headers=operator).json()[0]["id"]
    assert client.post(f"/api/reports/{rid}/close", headers=operator).status_code == 200


# --------------------------------------------------- crews and insights
def test_crews(client, admin, operator, viewer):
    assert client.post("/api/crews", json={"name": "Crew D", "base_zone": 2}, headers=operator).status_code == 403
    assert client.post("/api/crews", json={"name": "Crew D", "base_zone": 2}, headers=admin).status_code == 200
    assert client.post("/api/crews", json={"name": "Crew D", "base_zone": 2}, headers=admin).status_code == 400
    assert client.post("/api/crews", json={"name": "=bad", "base_zone": 2}, headers=admin).status_code == 422
    crew = next(c for c in client.get("/api/crews", headers=viewer).json() if c["name"] == "Crew D")
    assert client.patch(f"/api/crews/{crew['id']}", json={"on_duty": False}, headers=operator).status_code == 200
    iid = big_leak(client, operator)["incident_id"]
    assert client.post(f"/api/incidents/{iid}/action", json={"action": "assign", "text": "Crew D"}, headers=operator).status_code == 400


def test_analytics_and_criticality(client, viewer):
    a = client.get("/api/analytics", headers=viewer).json()
    assert len(a["weeks"]) == 8 and a["saved_litres"] > 0 and a["person_days"] == a["saved_litres"] / a["litres_per_person"]
    assert a["response"][0]["median_minutes"] is not None
    c = client.get("/api/criticality", headers=viewer).json()
    assert len(c) == len(state["svc"].net.links) and c[0]["demand_share"] >= c[-1]["demand_share"]


def test_evidence_matches_the_alarm(client, operator):
    r = big_leak(client, operator, save=False)
    a = r["alarm"]
    row = next(t for t in r["timeline"] if t["hour"] == a["hour"])
    assert max(range(10), key=lambda z: row["zone_excess"][z]) == a["zone"]
    assert a["flow_lps"] > 25 and a["priority"] in ("P1", "P2") and len(a["loggers_down"]) == 3


def test_system_and_backup(client, admin, operator):
    assert client.get("/api/system", headers=operator).status_code == 403
    s = client.get("/api/system", headers=admin).json()
    assert s["database"]["integrity"] == "ok" and s["database"]["journal"] == "wal" and s["database"]["schema_version"] == len(db.MIGRATIONS)
    b = client.get("/api/system/backup", headers=admin)
    assert b.status_code == 200 and b.content.startswith(b"SQLite format 3")


def test_two_operators_cannot_both_approve(client, operator):
    from concurrent.futures import ThreadPoolExecutor
    iid = big_leak(client, operator)["incident_id"]
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda _: client.post(f"/api/incidents/{iid}/action", json={"action": "approve", "plan": "zone"},
                                                    headers=operator).status_code, range(8)))
    assert codes.count(200) == 1 and codes.count(409) == 7


def test_old_database_is_migrated(tmp_path, monkeypatch):
    import sqlite3
    old = tmp_path / "old.db"
    con = sqlite3.connect(old)
    con.executescript(db.MIGRATIONS[0])
    con.execute("INSERT INTO incidents(created,status,zone,confidence,detected_hour,saved_litres,affected,data) VALUES(1,'detected',0,1,4,1,0,'{}')")
    con.commit()
    con.close()
    monkeypatch.setattr(db, "DB_PATH", old)
    db.init()
    row = db.one("SELECT * FROM incidents")
    assert row["priority"] == "P2" and row["sample"] == 0
    db.init()          # running it twice changes nothing
