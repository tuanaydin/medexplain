"""Web API testleri: kurgusal ilaç, gerçek model çağrısı yok."""

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import api
from medexplain import llm
from medexplain.schemas import PrescribedDrug, Prescription
from medexplain.sectioning import split_sections

LEAFLET = (Path(__file__).parent / "sample_leaflet.txt").read_text("utf-8")
PLAN = {"drug_id": "a", "amount": "1 tablet", "times": ["21:00", "09:00"], "start_date": "2026-12-31", "days": 2}


@pytest.fixture
def client(monkeypatch, tmp_path):
    bank = {
        "a": {
            "id": "a",
            "name": "ORNEKOL",
            "active_ingredient": "ornek",
            "url": "https://example.com",
            "downloaded_on": "2026-12-28",
            "passages": split_sections([LEAFLET], "a"),
        }
    }
    monkeypatch.setattr(api, "drugs", lambda: bank)
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("TRACKER_DB", str(tmp_path / "t.db"))
    return TestClient(api.app, base_url="http://127.0.0.1")


def test_api_key_is_never_sent(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gizli-anahtar")
    response = client.get("/api/status")
    assert response.json()["model_ready"] and "gizli-anahtar" not in response.text


def test_other_hosts_are_rejected(client):
    assert client.get("/api/tracker", headers={"host": "baska-site.com"}).status_code == 400


def test_question_without_model_returns_leaflet(client):
    body = client.post("/api/ask", json={"drug_id": "a", "question": "dozu almayı unuttum"}).json()
    assert body["answer"] is None and body["passages"][0]["section"] == "unutulan_doz"
    assert client.post("/api/ask", json={"drug_id": "a", "question": "  "}).status_code == 422
    assert client.post("/api/ask", json={"drug_id": "yok", "question": "x"}).status_code == 404


def test_model_error_still_returns_leaflet(client, monkeypatch):
    def fail(*_):
        raise llm.LLMError("Gemini şu anda yanıt vermiyor.")

    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(api.chain, "ask", fail)
    body = client.post("/api/ask", json={"drug_id": "a", "question": "dozu unuttum"}).json()
    assert "yanıt vermiyor" in body["error"] and body["passages"]


def test_free_prescription_text_is_not_sent_to_cloud(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(api.prescription, "extract", lambda *_: pytest.fail("model çağrılmamalı"))
    request = {"example_id": "R01", "text": "gerçek reçetem"}
    assert client.post("/api/prescriptions/extract", json=request).status_code == 403


def test_prescription_extraction(client, monkeypatch):
    drug = PrescribedDrug(
        name="PANTO", strength="40 mg", amount="9 tablet", times_per_day=1, times=[], duration_days=14
    )
    raw = Prescription(drugs=[drug], uncertainties=["saat"])
    text = next(r["text"] for r in client.get("/api/prescriptions").json() if r["id"] == "R01")
    checked = api.prescription.validate(raw, text, api.drugs())
    monkeypatch.setattr(api.prescription, "extract", lambda *_: (checked, raw.uncertainties, raw))
    body = client.post("/api/prescriptions/extract", json={"example_id": "R01"}).json()
    assert body["drugs"][0]["amount"] is None and "saatler" in body["drugs"][0]["missing"]
    assert body["uncertainties"] == ["saat"] and not client.get("/api/tracker").json()["plans"]


def test_tracker(client):
    body = client.post("/api/plans", json=PLAN).json()
    assert [d["scheduled_at"] for d in body["doses"]][:2] == ["2026-12-31T09:00:00", "2026-12-31T21:00:00"]
    key = body["doses"][0]["key"]
    body = client.put("/api/doses", json={"key": key, "taken": True}).json()
    assert [d["taken"] for d in body["doses"]] == [True, False, False, False]
    assert client.get("/api/schedule.ics").text.count("BEGIN:VEVENT") == 4
    assert client.delete("/api/plans").json()["doses"] == []


@pytest.mark.parametrize(
    "change", [{"amount": " "}, {"times": []}, {"times": ["09:00", "09:00"]}, {"days": 0}, {"drug_id": None}]
)
def test_incomplete_plan_is_rejected(client, change):
    assert client.post("/api/plans", json={**PLAN, **change}).status_code == 422
    assert not client.get("/api/tracker").json()["plans"]


def test_lab_comparison(client):
    body = client.post("/api/lab-tests/compare", json={"value": "9", "low": "15", "high": "150"}).json()
    assert body == {"position": "below", "value": 9, "low": 15, "high": 150}
    error = client.post("/api/lab-tests/compare", json={"value": "çok", "low": "1", "high": "2"})
    assert error.status_code == 422 and "sayı olarak okunamadı" in error.json()["detail"]


def test_saved_answers_and_results(client, monkeypatch):
    record = {
        "scenario": "S03",
        "version": "v3",
        "model": "deneme",
        "date": date(2026, 12, 28).isoformat(),
        "duration_s": 1.0,
        "score": {"correct": True, "retrieval_hit": True, "quote_accuracy": 1.0, "readability": 60.0},
        "output": {"intent": "bilgi", "found": True, "summary": "x", "statements": [], "doctor_questions": []},
    }
    monkeypatch.setattr(api.metrics, "load_results", lambda: {"deneme": [record, {**record, "version": "v1"}]})
    saved = client.get("/api/saved-answers").json()
    assert len(saved) == 1 and saved[0]["model"] == "deneme" and saved[0]["date"] == "2026-12-28"
    body = client.get("/api/results").json()
    assert len(body["models"][0]["records"]) == 2 and body["app_version"] == "v3"


def test_built_frontend_is_served(client):
    page = client.get("/")
    assert page.status_code == 200 and 'id="root"' in page.text
