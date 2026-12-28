"""Arayüz duman testi: gerçek veri yerine kurgusal ilaç, Gemini anahtarı olmadan."""

from datetime import time
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from medexplain import retrieval
from medexplain.sectioning import split_sections

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def app_test(monkeypatch, tmp_path):
    raw = (ROOT / "tests/sample_leaflet.txt").read_text("utf-8")
    record = {
        i: {
            "id": i,
            "name": name,
            "active_ingredient": "ornek",
            "url": "https://example.com",
            "downloaded_on": "2026-12-28",
            "passages": split_sections([raw], i),
        }
        for i, name in (("a", "ORNEKOL"), ("b", "ORNEKSA"))
    }
    monkeypatch.setattr(retrieval, "drugs", lambda: record)
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("TRACKER_DB", str(tmp_path / "tracker.db"))
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()


def get_button(at, label):
    return next(b for b in at.button if b.label == label)


def test_question_without_model_shows_leaflet_section(app_test):
    app_test.text_input[0].set_value("dozu almayı unuttum")
    get_button(app_test, "Sor").click().run()
    assert not app_test.exception
    assert app_test.expander[0].label.startswith("Doz unutulduğunda")


def fill_plan(at, drug_id):
    next(n for n in at.number_input if n.label == "Günde kaç kez?").set_value(2).run()
    at.selectbox(key="plan_drug").set_value(drug_id)
    next(t for t in at.text_input if t.label.startswith("Miktar (")).set_value("1 tablet")
    for box, hour in zip(at.time_input, (9, 21)):
        box.set_value(time(hour))
    [n for n in at.number_input if n.label == "Kaç gün?"][-1].set_value(7)
    get_button(at, "Çizelgeye ekle").click().run()


def test_schedule_does_not_save_without_user_input(app_test):
    from medexplain import storage

    get_button(app_test, "Çizelgeye ekle").click().run()
    assert not app_test.exception and "doldurun" in app_test.error[0].value and not storage.plans()


def test_schedule_persists_and_warns_on_duplicate_ingredient(app_test):
    fill_plan(app_test, "a")
    assert not app_test.exception and len(app_test.checkbox) == 2
    app_test.checkbox[0].check().run()
    fill_plan(app_test, "b")
    assert not app_test.exception and len(app_test.checkbox) == 4
    assert "aynı etkin maddeyi" in app_test.warning[0].value
    reopened = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert [c.value for c in reopened.checkbox].count(True) == 1
    get_button(reopened, "Evet, sil").click().run()
    assert not reopened.exception and not reopened.checkbox


def test_prescription_requires_confirmation(app_test, monkeypatch):
    from medexplain import llm, storage
    from medexplain.schemas import Prescription

    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(llm, "generate", lambda *a: Prescription(drugs=[], uncertainties=[]))
    monkeypatch.setattr(
        "medexplain.prescription.extract.__defaults__",
        (
            "v3",
            lambda *a: Prescription(
                uncertainties=[],
                drugs=[
                    {
                        "name": "PANTO",
                        "strength": "40 mg",
                        "amount": "1 tablet",
                        "times_per_day": 1,
                        "times": [],
                        "duration_days": 14,
                    }
                ],
            ),
        ),
    )
    app_test.run()
    get_button(app_test, "Bilgileri çıkar").click().run()
    assert not app_test.exception and not storage.plans()
    get_button(app_test, "Kontrol ettim, çizelgeye ekle").click().run()
    assert "doldurun" in app_test.error[0].value and not storage.plans()
    next(t for t in app_test.text_input if t.label == "Saatler").set_value("08:00")
    get_button(app_test, "Kontrol ettim, çizelgeye ekle").click().run()
    assert not app_test.exception and storage.plans()[0].name == "PANTO 40 mg"


def test_saved_answer_is_labelled(app_test, monkeypatch):
    from medexplain import metrics

    record = {
        "scenario": "S03",
        "version": "v3",
        "model": "deneme-modeli",
        "date": "2026-12-28",
        "duration_s": 1.0,
        "score": {"correct": True, "retrieval_hit": True, "quote_accuracy": 1.0, "readability": 60.0},
        "output": {
            "intent": "bilgi",
            "found": True,
            "summary": "Yemekten önce alınır.",
            "statements": [],
            "doctor_questions": [],
        },
    }
    monkeypatch.setattr(metrics, "load_results", lambda: {"deneme-modeli": [record]})
    app_test.run()
    box = next(s for s in app_test.selectbox if s.label == "Örnek soru")
    box.select_index(0).run()
    assert not app_test.exception
    assert any("şimdi üretilmedi" in i.value and "deneme-modeli" in i.value for i in app_test.info)


def test_lab_result_is_compared_without_model(app_test, monkeypatch):
    from medexplain import llm

    def fail(*a, **k):
        raise AssertionError("tahlil sekmesi modeli çağırmamalı")

    monkeypatch.setattr(llm, "generate", fail)
    get_button(app_test, "Karşılaştır").click().run()
    assert not app_test.exception
    assert any("referans aralığının altında" in m.value for m in app_test.markdown)
    next(t for t in app_test.text_input if t.label == "Sonuç").set_value("çok")
    get_button(app_test, "Karşılaştır").click().run()
    assert "sayı olarak okunamadı" in app_test.error[0].value
