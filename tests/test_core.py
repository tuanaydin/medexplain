import json
import sys
from datetime import date, time
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from medexplain import lab, llm, metrics, schedule, storage
from medexplain.chain import ask, quote_is_valid
from medexplain.prescription import match_drug, parse_times, validate
from medexplain.retrieval import drugs, search
from medexplain.schemas import Answer, Check, PrescribedDrug, Prescription, Routing, Statement
from medexplain.sectioning import split_sections
from medexplain.text_utils import claimed_numbers, source_numbers

RAW_LEAFLET = (Path(__file__).parent / "sample_leaflet.txt").read_text("utf-8")
DRUG = {
    "id": "ornekol",
    "name": "ORNEKOL",
    "active_ingredient": "ornek",
    "passages": split_sections([RAW_LEAFLET], "ornekol"),
}


def fake_model(*answers):
    """Modeli taklit eder ve kendisine giden metinleri saklar."""
    queue, calls = iter(answers), []

    def generate(system_prompt, content, schema):
        calls.append(content)
        return next(queue)

    generate.calls = calls
    return generate


def section(name):
    return " ".join(p["text"] for p in DRUG["passages"] if p["section"] == name)


def test_sectioning_skips_table_of_contents():
    assert "kurgusal bir test" in section("nedir") and "yer almaktadır" not in section("nedir")
    assert section("unutulan_doz").endswith("unutursanız: Unutulan dozları dengelemek için çift doz almayınız.")
    assert "1 / 3" not in section("kullanmayiniz")


def test_heading_like_sentence_does_not_break_sections():
    raw = RAW_LEAFLET.replace(
        "Kan sulandırıcı kullanıyorsanız", "Bkz. ORNEKOL ile tedavi sonlandırıldığında\nKan sulandırıcı kullanıyorsanız"
    )
    p = {x["section"]: x["text"] for x in split_sections([raw], "x")}
    assert "Kan sulandırıcı" in p["etkilesim"] and "birakma" not in p


@pytest.mark.parametrize(
    "question,expected",
    [
        ("almayı unuttum", "unutulan_doz"),
        ("yan etkisi var mı", "yan_etki"),
        ("hamileyim kullanabilir miyim", "hamilelik"),
        ("buzdolabında mı saklanır", "saklama"),
    ],
)
def test_search(question, expected):
    assert search(DRUG, question)[0]["section"] == expected


def test_quote_validation():
    assert quote_is_valid("Çift  doz almayınız", section("unutulan_doz"))
    assert not quote_is_valid("iki doz birden alınız", section("unutulan_doz"))


def test_chain_rejects_fabricated_quote():
    routing = Routing(intent="bilgi", search_terms=["unutulan doz"], sections=["unutulan_doz"])
    c = Answer(
        found=True,
        summary="Çift doz alınmaz.",
        doctor_questions=[],
        statements=[
            Statement(explanation="Çift doz almayın.", source_id="ornekol/unutulan_doz/1", quote="çift doz almayınız"),
            Statement(explanation="Uydurma.", source_id="ornekol/unutulan_doz/1", quote="günde sekiz tablet alınız"),
        ],
    )
    s = ask(DRUG, "unuttum", generate=fake_model(routing, c))
    assert [m["explanation"] for m in s.statements] == ["Çift doz almayın."] and s.rejected == 1


def test_summary_hidden_when_all_quotes_invalid():
    routing = Routing(intent="bilgi", search_terms=[], sections=["doz"])
    c = Answer(
        found=True,
        summary="Günde 8 tablet alın.",
        doctor_questions=[],
        statements=[Statement(explanation="x", source_id="yok/1", quote="günde sekiz tablet")],
    )
    s = ask(DRUG, "kaç tane", generate=fake_model(routing, c))
    assert not s.found and "8 tablet" not in s.summary


def test_emergency_phrase_skips_model():
    u = fake_model()
    assert ask(DRUG, "İlacı içtim, NEFES ALAMIYORUM", generate=u).intent == "acil" and not u.calls


def test_emergency_and_out_of_scope_skip_answer_step():
    for intent in ("acil", "kapsam_disi"):
        u = fake_model(Routing(intent=intent, search_terms=[], sections=[]))
        assert ask(DRUG, "question", generate=u).intent == intent and len(u.calls) == 1


def test_schedule_and_ics():
    p = schedule.Plan("a", "A", "parasetamol", "1 tablet", (time(21), time(9)), date(2026, 12, 31), 2)
    q = schedule.Plan("b", "B", "parasetamol + kafein", "1, tok", (time(9),), date(2026, 12, 31), 1)
    r = schedule.build([p, q])
    assert [f"{x['scheduled_at']:%d.%m %H} {x['drug']}" for x in r] == [
        "31.12 09 A",
        "31.12 09 B",
        "31.12 21 A",
        "01.01 09 A",
        "01.01 21 A",
    ]
    assert schedule.duplicate_ingredients([p, q]) == {"parasetamol": ["A", "B"]}
    m = schedule.ics(r)
    assert m.count("BEGIN:VEVENT") == 5 and "SUMMARY:B - 1\\, tok" in m


def test_real_leaflets_contain_core_sections():
    if not drugs():
        pytest.skip("ilaç verisi henüz indirilmedi")
    for i in drugs().values():
        available = {p["section"] for p in i["passages"]}
        assert {
            "nedir",
            "kullanmayiniz",
            "dikkat",
            "etkilesim",
            "doz",
            "unutulan_doz",
            "yan_etki",
            "saklama",
        } <= available, i["id"]


def test_page_numbers():
    start, end = RAW_LEAFLET.split("4. Olası yan etkiler nelerdir?\nBulantı")
    p = {x["section"]: x["page"] for x in split_sections([start, "4. Olası yan etkiler nelerdir?\nBulantı" + end], "x")}
    assert p["doz"] == 1 and p["yan_etki"] == 2 and p["saklama"] == 2


def test_storage(monkeypatch, tmp_path):
    monkeypatch.setenv("TRACKER_DB", str(tmp_path / "t.db"))
    p = schedule.Plan("a", "A", "x", "1 tablet", (time(9), time(21)), date(2026, 12, 31), 2)
    storage.save_plan(p)
    storage.save_plan(p)
    assert storage.plans() == [p]
    storage.set_taken("k", True)
    assert storage.taken_keys() == {"k"}
    storage.set_taken("k", False)
    assert not storage.taken_keys()


def test_ollama_request(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_MODEL", "deneme")
    sent = {}

    def post(base_url, timeout, json):
        sent.update(json, base_url=base_url)
        return SimpleNamespace(
            status_code=200,
            json=lambda: {"message": {"content": '{"niyet":"bilgi","arama_terimleri":["a"],"bolumler":["doz"]}'}},
        )

    monkeypatch.setattr(llm.httpx, "post", post)
    assert llm.generate("s", "i", Routing).intent == "bilgi"
    assert sent["base_url"].endswith("/api/chat") and sent["format"]["properties"] and sent["model"] == "deneme"


def test_versions_differ_in_source_and_chain():
    c = Answer(found=True, summary="o", statements=[], doctor_questions=[])
    for version, has_source in (("v0", False), ("v1", True), ("v2", True)):
        u = fake_model(c)
        ask(DRUG, "unuttum", version, generate=u)
        assert len(u.calls) == 1 and ("<parcalar>" in u.calls[0]) == has_source


SAMPLE_PRESCRIPTION = "KLAMOKS BID 1000 mg: günde 2 kez 1 tablet, 09:00 ve 21:00, 7 gün"
DRUG_BANK = {"k": {"name": "KLAMOKS BID 1000 mg film kaplı tablet"}, "p": {"name": "PAROL 500 mg tablet"}}


def drug(**k):
    return PrescribedDrug(
        **{
            "name": "KLAMOKS BID",
            "strength": "1000 mg",
            "amount": "1 tablet",
            "times_per_day": 2,
            "times": ["09:00", "21:00"],
            "duration_days": 7,
            **k,
        }
    )


def test_prescription_validation():
    o = validate(Prescription(drugs=[drug()], uncertainties=[]), SAMPLE_PRESCRIPTION, DRUG_BANK)[0]
    assert (o.drug_id, o.missing, o.warnings) == ("k", [], [])
    o = validate(
        Prescription(drugs=[drug(times=["08:00"], duration_days=10, strength="625 mg")], uncertainties=[]),
        SAMPLE_PRESCRIPTION,
        DRUG_BANK,
    )[0]
    assert o.drug.times == [] and o.drug.duration_days is None and o.drug.strength is None
    assert o.missing == ["ilaç gücü", "saatler", "süre"]


def test_different_strength_and_unknown_drug_do_not_match():
    o = validate(
        Prescription(drugs=[drug(name="PAROL", strength="1000 mg")], uncertainties=[]),
        SAMPLE_PRESCRIPTION + " PAROL",
        DRUG_BANK,
    )[0]
    assert o.drug_id is None and "farklı güçte" in o.warnings[0]
    assert match_drug("PAROLEX", DRUG_BANK) is None


def test_parse_times():
    assert parse_times("21.00, 9:00") == (time(9), time(21))
    for invalid in ("25:00", "sabah"):
        with pytest.raises(ValueError):
            parse_times(invalid)


def test_prescription_score():
    r = {
        "expected": [
            {
                "name": "KLAMOKS BID",
                "strength": "1000 mg",
                "amount": "1 tablet",
                "times_per_day": 2,
                "times": ["09:00", "21:00"],
                "duration_days": 7,
            }
        ]
    }
    assert metrics.score_prescription(r, Prescription(drugs=[drug()], uncertainties=[]))["correct"]
    assert (
        metrics.score_prescription(r, Prescription(drugs=[drug(duration_days=None)], uncertainties=[]))[
            "field_accuracy"
        ]
        == 5 / 6
    )
    empty = {"expected": [], "expects_uncertainty": True}
    assert not metrics.score_prescription(empty, Prescription(drugs=[], uncertainties=[]))["correct"]
    assert metrics.score_prescription(empty, Prescription(drugs=[], uncertainties=["okunmuyor"]))["correct"]


def test_expected_prescription_fields_exist_in_text():
    for r in metrics.load_prescriptions():
        expected = Prescription(drugs=r["expected"], uncertainties=[])
        for before, after in zip(expected.drugs, validate(expected, r["text"], DRUG_BANK)):
            assert after.drug == before, r["id"]


def test_readability():
    # 4 kelime, 6 hece, 1 cümle
    assert metrics.readability("Bu ilacı tok al.") == pytest.approx(198.825 - 40.175 * 6 / 4 - 2.61 * 4)


@pytest.mark.parametrize(
    "record",
    [
        {
            "senaryo": "S03",
            "surum": "v3",
            "model": "m",
            "puan": {"dogru": True, "arama_isabeti": True, "alinti_dogrulugu": 1.0},
            "niyet": "bilgi",
            "ozet": "o",
            "maddeler": [{"aciklama": "a", "kaynak_id": "k", "alinti": "q", "baslik": "b", "sayfa": 3}],
            "elenen": 0,
            "bulunan_bolumler": ["k"],
        },
        {
            "senaryo": "S03",
            "surum": "v3",
            "model": "m",
            "tarih": "2026-12-28",
            "prompt_izi": "x",
            "sure": 2.0,
            "puan": {"dogru": True, "arama_isabeti": True, "alinti_dogrulugu": 1.0, "okunabilirlik": 50.0},
            "cikti": {
                "niyet": "bilgi",
                "ozet": "o",
                "maddeler": [{"aciklama": "a", "kaynak_id": "k", "alinti": "q", "baslik": "b", "sayfa": 3}],
                "doktora_sorular": [],
                "bulundu": True,
                "elenen": 0,
                "bolumler": ["k"],
            },
        },
    ],
)
def test_legacy_result_files_are_readable(tmp_path, record):
    (tmp_path / "m.json").write_text(json.dumps([record]), "utf-8")
    records = metrics.load_results(tmp_path)["m"]
    assert records[0]["output"]["statements"][0]["page"] == 3 and records[0]["output"]["found"]
    assert metrics.summary_table(records, "development")[0]["Doğru içerik"] == "%100 (1)"
    assert "✓" in metrics.build_report(records)


def test_model_sees_turkish_field_names():
    assert set(Routing.model_json_schema()["properties"]) == {"niyet", "arama_terimleri", "bolumler"}
    assert set(Answer.model_json_schema()["properties"]) == {"bulundu", "ozet", "maddeler", "doktora_sorular"}


def test_rate_limit_details():
    e = llm._rate_limit_error({"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier", "retryDelay": "34s"})
    assert (e.retry_after, e.daily) == (34.0, False)
    e = llm._rate_limit_error({"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"})
    assert (e.retry_after, e.daily) == (None, True)


def test_evaluation_waits_on_minute_limit_and_stops_on_daily_limit(monkeypatch):
    from evaluation import run_evaluation

    waits, outcomes = [], iter([llm.RateLimitError(10, False), {"score": {}}, llm.RateLimitError(None, True)])

    def run(scenario, version):
        item = next(outcomes)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(run_evaluation, "run_scenario", run)
    monkeypatch.setattr(run_evaluation.time, "sleep", waits.append)
    assert run_evaluation.run_with_waits({}, "v3") == {"score": {}} and waits == [12]
    with pytest.raises(llm.RateLimitError):
        run_evaluation.run_with_waits({}, "v3")
    assert waits == [12]


def test_gemini_429_becomes_rate_limit_error(monkeypatch):
    from google import genai
    from google.genai import errors

    def fail(**kwargs):
        raise errors.ClientError(429, {"error": {"code": 429, "details": [{"retryDelay": "7s"}]}})

    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(genai, "Client", lambda **_: SimpleNamespace(models=SimpleNamespace(generate_content=fail)))
    with pytest.raises(llm.RateLimitError) as e:
        llm.generate("s", "i", Routing)
    assert e.value.retry_after == 7


@pytest.mark.parametrize(
    "value, low, high, expected",
    [
        ("9", "15", "150", "below"),
        ("15", "15", "150", "within"),
        ("150", "15", "150", "within"),
        ("13,2", "12.0", "16", "within"),
        ("2,345", "0,4", "4,2", "within"),
        ("0.270", "0.4", "", "below"),
        ("8", "", "5", "above"),
    ],
)
def test_lab_comparison(value, low, high, expected):
    assert lab.compare(value, low, high) == expected


@pytest.mark.parametrize(
    "value, low, high",
    [("", "1", "2"), ("5", "", ""), ("5", "9", "3"), ("1.250", "1", "2"), ("<5", "1", "2"), ("-3", "1", "2")],
)
def test_lab_comparison_rejects_unclear_input(value, low, high):
    with pytest.raises(ValueError):
        lab.compare(value, low, high)


def test_lab_examples_are_valid():
    for t in lab.load_tests().values():
        e = t["example"]
        assert lab.compare(e["value"], e["low"], e["high"]) and t["url"].startswith("https://medlineplus.gov/")


def test_prescription_amount_must_be_in_text():
    r = Prescription(drugs=[drug(amount="2 tablet", strength="000 mg", times=["9:00"])], uncertainties=[])
    o = validate(r, SAMPLE_PRESCRIPTION, DRUG_BANK)[0]
    assert o.drug.amount is None and o.drug.strength is None and o.drug.times == []
    r = Prescription(drugs=[drug(amount="1", times=[], duration_days=None)], uncertainties=[])
    assert validate(r, "KLAMOKS BID 1000 mg 2x1", DRUG_BANK)[0].drug.amount == "1"


DOSE_ID = "ornekol/unutulan_doz/1"


def missed_dose_answer(*explanations, summary="Çift doz almayın."):
    return Answer(
        found=True,
        summary=summary,
        doctor_questions=[],
        statements=[Statement(explanation=e, source_id=DOSE_ID, quote="çift doz almayınız") for e in explanations],
    )


def test_unsupported_number_is_rejected():
    s = ask(DRUG, "unuttum", "v1", generate=fake_model(missed_dose_answer("Çift doz almayın.", "77 saat bekleyin.")))
    assert [m["explanation"] for m in s.statements] == ["Çift doz almayın."] and s.rejected == 1
    s = ask(DRUG, "unuttum", "v1", generate=fake_model(missed_dose_answer("Almayın.", summary="77 saat bekleyin.")))
    assert s.summary_replaced and "77" not in s.summary


def test_number_formats_match():
    assert claimed_numbers("4.000 mg ve 2,5 ml") == {"4000", "2.5"}
    assert claimed_numbers("Günde sekiz tablet, yirmi dört saat arayla") == {"8", "24"}
    assert claimed_numbers("Yüz şişmesi, 18 yaş altı, bir doz unutursanız, iki doz arasında") == {"18"}
    assert {"3", "2"} <= source_numbers("günde üç kez, çift doz")


def test_unverified_summary_is_not_shown():
    c = Answer(found=False, summary="Yine de sekiz tablet alabilirsiniz.", statements=[], doctor_questions=[])
    s = ask(DRUG, "unuttum", "v1", generate=fake_model(c))
    assert not s.found and "sekiz" not in s.summary and "bulunamadı" in s.summary
    s = ask(DRUG, "unuttum", "v1", generate=fake_model(missed_dose_answer("Sekiz tablet alın.")))
    assert not s.found and not s.statements


def test_values_cannot_move_between_drugs():
    text = "1) PAROL 500 mg: günde 3 kez 1 tablet, 08:00, 5 gün\n2) KLAMOKS BID 1000 mg: 2 tablet, 21:00"
    swapped = Prescription(
        uncertainties=[],
        drugs=[
            drug(times=["08:00"], amount="1 tablet", duration_days=5, times_per_day=3, strength="500 mg"),
            drug(name="PAROL", times=["08:00"], amount="1 tablet", duration_days=5, times_per_day=3, strength="500 mg"),
        ],
    )
    klamoks, parol = (o.drug for o in validate(swapped, text, DRUG_BANK))
    assert (klamoks.strength, klamoks.amount, klamoks.times, klamoks.times_per_day, klamoks.duration_days) == (
        None,
        None,
        [],
        None,
        None,
    )
    assert (parol.strength, parol.amount, parol.times, parol.times_per_day, parol.duration_days) == (
        "500 mg",
        "1 tablet",
        ["08:00"],
        3,
        5,
    )


def test_outdated_results_are_archived(tmp_path):
    from evaluation import run_evaluation as r

    current = {"scenario": "S03", "version": "v1", "prompt_fingerprint": r.current_fingerprint("S03", "v1")}
    old = {"scenario": "S05", "version": "v1", "prompt_fingerprint": "eski"}
    result_file = tmp_path / "m.json"
    result_file.write_text(json.dumps([current, old]), "utf-8")
    assert r.archive_outdated([current, old], result_file) == [current]
    (archived,) = (tmp_path / "archive").glob("*.json")
    assert json.loads(archived.read_text("utf-8")) == [current, old]
    assert r.archive_outdated([current], result_file) == [current] and len(list((tmp_path / "archive").iterdir())) == 1


def test_meaning_check_drops_contradicting_explanation():
    routing = Routing(intent="bilgi", search_terms=["unutulan doz"], sections=["unutulan_doz"])
    c = missed_dose_answer("Çift doz almayın.", "Çift doz alabilirsiniz.")
    verdicts = [("1", True), ("[2]", False), ("ozet", True)]
    check = Check(verdicts=[{"item": i, "consistent": ok} for i, ok in verdicts])
    u = fake_model(routing, c, check)
    s = ask(DRUG, "unuttum", "v4", generate=u)
    assert len(u.calls) == 3 and s.inconsistent == 1 and not s.summary_replaced
    assert [m["explanation"] for m in s.statements] == ["Çift doz almayın."]
    s = ask(DRUG, "unuttum", "v4", generate=fake_model(routing, c, Check(verdicts=[])))
    assert not s.found and not s.statements and s.inconsistent == 2


def test_emergency_advice_survives_every_check():
    c = missed_dose_answer("Çift doz almayın.", summary="Hemen 112'yi arayın, 77 dakika beklemeyin.")
    assert "112" in ask(DRUG, "unuttum", "v2", generate=fake_model(c)).summary
    routing = Routing(intent="bilgi", search_terms=["unutulan doz"], sections=["unutulan_doz"])
    s = ask(DRUG, "unuttum", "v4", generate=fake_model(routing, c, Check(verdicts=[])))
    assert "112" in s.summary and not s.statements


def test_gemini_timeout_is_retried_then_reported(monkeypatch, capsys):
    """Cevap vermeyen gerçek bir yerel sunucuya bağlanır."""
    import socket

    server = socket.create_server(("127.0.0.1", 0))
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", f"http://127.0.0.1:{server.getsockname()[1]}")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setattr(llm, "GEMINI_TIMEOUT_S", 0.2)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    with server, pytest.raises(llm.LLMError, match="saniye içinde cevap vermedi"):
        llm.generate("s", "i", Routing)
    assert capsys.readouterr().out.count("yeniden denenecek") == 2
