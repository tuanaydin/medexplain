"""MedExplain web sunucusu: medexplain/ paketini JSON API olarak sunar ve derlenmiş React arayüzünü gösterir.

Çalıştırma: python api.py   ->   http://127.0.0.1:8000
API anahtarı yalnızca bu süreçte kalır; tarayıcıya modelin adı ve hazır olup olmadığı gönderilir.
"""

import json
import mimetypes
import os
import threading
import webbrowser
from dataclasses import asdict
from datetime import date, time
from pathlib import Path
from typing import Annotated, Iterator

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from medexplain import chain, data_source, lab, llm, metrics, prescription, schedule, storage
from medexplain.retrieval import drugs, search

FRONTEND = Path(__file__).resolve().parent / "frontend/dist"

# Windows kayıt defteri .js dosyasını text/plain sayabilir; tarayıcı o zaman arayüzü çalıştırmaz.
mimetypes.add_type("text/javascript", ".js")

app = FastAPI(title="MedExplain")
# Başka bir site, alan adını bu bilgisayara yönlendirip takip kayıtlarını okuyamasın.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class Question(BaseModel):
    drug_id: str
    question: Text


class PrescriptionInput(BaseModel):
    example_id: str
    text: str | None = Field(None, max_length=1500)


class PlanInput(BaseModel):
    drug_id: str | None = None
    name: Text | None = None
    amount: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    times: list[time] = Field(min_length=1, max_length=6)
    start_date: date
    days: int = Field(ge=1, le=90)


class DoseMark(BaseModel):
    key: str
    taken: bool


class LabInput(BaseModel):
    value: str = Field(max_length=12)
    low: str = Field("", max_length=12)
    high: str = Field("", max_length=12)


@app.exception_handler(llm.LLMError)
def show_model_error(_: Request, error: llm.LLMError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, 503)


def _drug(drug_id: str) -> dict:
    if drug_id not in drugs():
        raise HTTPException(404, "Bu ilaç bilgi bankasında yok.")
    return drugs()[drug_id]


@app.get("/api/status")
def status() -> dict:
    fields = ("id", "name", "active_ingredient", "url", "downloaded_on")
    return {
        "drugs": [{k: d[k] for k in fields} for d in drugs().values()],
        "model_ready": llm.is_ready(),
        "model_name": llm.model_name(),
        "is_local": llm.is_local(),
    }


@app.post("/api/leaflets")
def download_leaflets() -> StreamingResponse:
    """Talimatları indirir; her belge bitince bir JSON satırı gönderir."""

    def progress() -> Iterator[str]:
        total = len(data_source.sources())
        for done, (source, error) in enumerate(data_source.prepare(), 1):
            yield json.dumps({"done": done, "total": total, "name": source["name"], "error": error}) + "\n"
        drugs.cache_clear()

    return StreamingResponse(progress(), media_type="application/x-ndjson")


# --- Talimata sor ---


@app.post("/api/ask")
def ask(q: Question) -> dict:
    drug = _drug(q.drug_id)
    if not llm.is_ready():
        return {"answer": None, "error": None, "passages": search(drug, q.question)}
    try:
        result = asdict(chain.ask(drug, q.question))
    except llm.LLMError as e:  # model cevap veremese de resmî bölümler gösterilir
        return {"answer": None, "error": str(e), "passages": search(drug, q.question)}
    return {"answer": result, "error": None, "passages": result.pop("passages")}


@app.get("/api/saved-answers")
def saved_answers() -> list[dict]:
    """Testlerde gerçek modelden alınmış cevaplar; model ayarlı değilken örnek olarak gösterilir."""
    questions = {s["id"]: s for s in metrics.load_scenarios()}
    return [
        {
            "drug_id": questions[r["scenario"]]["drug"],
            "question": questions[r["scenario"]]["question"],
            "model": r["model"],
            "date": r["date"],
            "answer": r["output"],
        }
        for records in metrics.load_results().values()
        for r in records
        if r["version"] == chain.APP_VERSION and r["scenario"] in questions and r["output"]
    ]


# --- Reçete oku ---


@app.get("/api/prescriptions")
def prescriptions() -> list[dict]:
    return [{k: r[k] for k in ("id", "description", "text")} for r in metrics.load_prescriptions()]


@app.post("/api/prescriptions/extract")
def extract_prescription(p: PrescriptionInput) -> dict:
    text = next((r["text"] for r in metrics.load_prescriptions() if r["id"] == p.example_id), None)
    if p.text is not None and p.text != text:
        if not llm.is_local():
            raise HTTPException(403, "Bulut modeline yalnızca hazır kurgusal reçeteler gönderilebilir.")
        text = p.text
    if not text:
        raise HTTPException(404, "Reçete bulunamadı.")
    found, uncertainties, _ = prescription.extract(text, drugs())
    return {
        "drugs": [
            {**d.drug.model_dump(), "drug_id": d.drug_id, "missing": d.missing, "warnings": d.warnings} for d in found
        ],
        "uncertainties": uncertainties,
    }


# --- İlaç takibi (model kullanılmaz) ---


@app.get("/api/tracker")
def tracker() -> dict:
    plans = storage.plans()
    taken = storage.taken_keys()
    return {
        "plans": [asdict(p) for p in plans],
        "doses": [{**d, "taken": d["key"] in taken} for d in schedule.build(plans)],
        "duplicates": schedule.duplicate_ingredients(plans),
    }


@app.post("/api/plans", status_code=201)
def add_plan(p: PlanInput) -> dict:
    if len(set(p.times)) < len(p.times):
        raise HTTPException(422, "Aynı saat birden fazla kez girilmiş.")
    if p.drug_id:
        drug = _drug(p.drug_id)
        identity = (p.drug_id, drug["name"], drug["active_ingredient"])
    elif p.name:
        identity = (f"ozel:{p.name}", p.name, "")
    else:
        raise HTTPException(422, "İlaç seçin.")
    storage.save_plan(schedule.Plan(*identity, p.amount, tuple(sorted(p.times)), p.start_date, p.days))
    return tracker()


@app.delete("/api/plans")
def delete_plans() -> dict:
    storage.clear()
    return tracker()


@app.put("/api/doses")
def mark_dose(d: DoseMark) -> dict:
    storage.set_taken(d.key, d.taken)
    return tracker()


@app.get("/api/schedule.ics")
def calendar() -> Response:
    headers = {"Content-Disposition": 'attachment; filename="medication_schedule.ics"'}
    return Response(schedule.ics(schedule.build(storage.plans())), media_type="text/calendar", headers=headers)


# --- Tahlil oku (model kullanılmaz, değer saklanmaz) ---


@app.get("/api/lab-tests")
def lab_tests() -> dict:
    return {"tests": list(lab.load_tests().values()), "guide_url": lab.GUIDE_URL}


@app.post("/api/lab-tests/compare")
def compare_lab(v: LabInput) -> dict:
    try:
        position = lab.compare(v.value, v.low, v.high)
        value, low, high = map(lab.parse_number, (v.value, v.low, v.high))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return {"position": position, "value": value, "low": low, "high": high}


# --- Test sonuçları ---


@app.get("/api/results")
def results() -> dict:
    cases = [*metrics.load_scenarios(), *metrics.load_prescriptions()]
    return {
        "labels": metrics.VERSION_LABELS,
        "app_version": chain.APP_VERSION,
        "cases": [
            {"id": c["id"], "split": c["split"], "input": c.get("question") or c["text"], "drug_id": c.get("drug")}
            for c in cases
        ],
        "models": [
            {
                "name": model,
                "tables": {s: metrics.summary_table(records, s) for s in ("final_test", "development")},
                "records": [{k: r[k] for k in ("scenario", "version", "score", "output")} for r in records],
            }
            for model, records in metrics.load_results().items()
        ],
    }


if FRONTEND.exists():
    app.mount("/", StaticFiles(directory=FRONTEND, html=True))


if __name__ == "__main__":
    port = int(os.getenv("PORT") or 8000)
    print(f"MedExplain açılıyor: http://127.0.0.1:{port}  (kapatmak için Ctrl+C)", flush=True)
    if not os.getenv("NO_BROWSER"):
        threading.Timer(1.5, webbrowser.open, [f"http://127.0.0.1:{port}"]).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
