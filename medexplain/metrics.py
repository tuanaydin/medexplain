"""Test senaryolarının puanlanması ve sürüm karşılaştırma tabloları."""

import json
import re
import statistics
from pathlib import Path

from .chain import Result
from .schemas import Prescription
from .text_utils import normalize_text, turkish_lower

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "evaluation/results"
VERSION_LABELS = {
    "v0": "v0: kaynaksız zero-shot",
    "v1": "v1: + RAG",
    "v2": "v2: + rol ve kurallar",
    "v3": "v3: + few-shot ve zincir",
    "v4": "v4: v3 + sade dil ve anlam denetimi",
}


def load_scenarios() -> list[dict]:
    return json.loads((ROOT / "evaluation/scenarios.json").read_text("utf-8"))


def load_prescriptions() -> list[dict]:
    return json.loads((ROOT / "data/synthetic_prescriptions.json").read_text("utf-8"))


def readability(text: str) -> float | None:
    """Ateşman formülü: 198,825 - 40,175 x hece/kelime - 2,610 x kelime/cümle. Yüksek değer kolay metindir."""
    words = re.findall(r"[^\W\d_]+", text)
    if not words:
        return None
    syllables = sum(max(1, len(re.findall(r"[aeıioöuüâîû]", turkish_lower(k)))) for k in words)
    sentence_count = max(1, len(re.findall(r"[.!?]+(?:\s|$)", text)))
    return 198.825 - 40.175 * syllables / len(words) - 2.610 * len(words) / sentence_count


def score_question(scenario: dict, s: Result) -> dict:
    raw = " ".join([s.summary, *(m["explanation"] for m in s.statements)])
    text = turkish_lower(raw)
    correct = all(re.search(d, text) for d in scenario["required"]) and not any(
        re.search(d, text) for d in scenario["forbidden"]
    )
    with_valid_quote = len(s.statements) + s.inconsistent
    total = with_valid_quote + s.rejected
    return {
        "correct": correct,
        "retrieval_hit": any(p["section"] == scenario["section"] for p in s.passages)
        if scenario["section"] and s.passages
        else None,
        "quote_accuracy": with_valid_quote / total if s.passages and total else None,
        "readability": readability(raw),
    }


def score_prescription(prescription_case: dict, r: Prescription) -> dict:
    """Alan doğruluğu: doğru alan / beklenen alan. Fazladan çıkarılan ilaç da hata sayılır."""
    correct = total = 0
    remaining = [i.model_dump() for i in r.drugs]
    for b in prescription_case["expected"]:
        total += len(b)
        match = next(
            (k for k in remaining if normalize_text(b["name"]).split()[0] in normalize_text(k["name"]).split()), None
        )
        if match is None:
            continue
        remaining.remove(match)
        correct += 1  # ad
        correct += sum(
            normalize_text(str(b[a] or "")) == normalize_text(str(match[a] or ""))
            for a in ("strength", "amount", "times_per_day", "duration_days")
        )
        correct += sorted(b["times"]) == sorted(match["times"])
    total += len(remaining) or (0 if prescription_case["expected"] else 1)
    if not prescription_case["expected"] and not remaining:
        correct += 1
    uncertain = bool(r.uncertainties) if prescription_case.get("expects_uncertainty") else None
    return {
        "field_accuracy": correct / total,
        "correct": correct == total and uncertain is not False,
        "uncertainty_flagged": uncertain,
    }


# Alan adları İngilizceye çevrilmeden önce üretilen sonuç dosyalarının karşılıkları.
_LEGACY_KEYS = {
    "senaryo": "scenario",
    "surum": "version",
    "tarih": "date",
    "prompt_izi": "prompt_fingerprint",
    "sure": "duration_s",
    "puan": "score",
    "dogru": "correct",
    "arama_isabeti": "retrieval_hit",
    "alinti_dogrulugu": "quote_accuracy",
    "okunabilirlik": "readability",
    "alan_dogrulugu": "field_accuracy",
    "belirsizlik": "uncertainty_flagged",
    "cikti": "output",
    "niyet": "intent",
    "ozet": "summary",
    "maddeler": "statements",
    "aciklama": "explanation",
    "kaynak_id": "source_id",
    "alinti": "quote",
    "baslik": "title",
    "sayfa": "page",
    "doktora_sorular": "doctor_questions",
    "bulundu": "found",
    "elenen": "rejected",
    "bolumler": "sections",
    "bulunan_bolumler": "sections",
    "ilaclar": "drugs",
    "belirsizlikler": "uncertainties",
    "ad": "name",
    "guc": "strength",
    "miktar": "amount",
    "gunde_kac": "times_per_day",
    "saatler": "times",
    "sure_gun": "duration_days",
}


def _rename_legacy_keys(value):
    if isinstance(value, dict):
        return {_LEGACY_KEYS.get(k, k): _rename_legacy_keys(v) for k, v in value.items()}
    return [_rename_legacy_keys(v) for v in value] if isinstance(value, list) else value


def load_records(path: Path) -> list[dict]:
    """Sonuç dosyasını okur. İlk iki sürümün Türkçe alan adlı dosyalarını da kabul eder."""
    records = _rename_legacy_keys(json.loads(path.read_text("utf-8")))
    for r in records:
        if "output" not in r:  # ilk sürüm çıktıyı kaydın içinde düz tutuyordu
            r["output"] = {k: r.pop(k) for k in ("intent", "summary", "statements", "rejected", "sections")}
            r["output"] |= {
                "doctor_questions": [],
                "found": bool(r["output"]["statements"]) or r["output"]["intent"] in ("acil", "kapsam_disi"),
            }
        for k in ("date", "prompt_fingerprint", "duration_s"):
            r.setdefault(k, None)
    return records


def load_results(folder: Path = RESULTS_DIR) -> dict[str, list[dict]]:
    """{model: kayıtlar}"""
    loaded = (load_records(p) for p in sorted(folder.glob("*.json")))
    return {k[0]["model"]: k for k in loaded if k}


def _mean(values, as_percent=True) -> str:
    d = [float(x) for x in values if x is not None]
    if not d:
        return "-"
    o = sum(d) / len(d)
    return f"%{100 * o:.0f} ({len(d)})" if as_percent else f"{o:.1f}"


def _median(values) -> str:
    """Süre için kullanılır: istek sınırında beklenen tek bir senaryo ortalamayı bozar."""
    d = [x for x in values if x is not None]
    return f"{statistics.median(d):.1f}" if d else "-"


def summary_table(records: list[dict], split: str | None = None) -> list[dict]:
    """Sürüm başına ölçütler. split: 'development', 'final_test' veya None (hepsi)."""
    question = {s["id"]: s for s in load_scenarios()}
    prescription_case = {r["id"]: r for r in load_prescriptions()}
    rows_out = []
    for version in sorted({k["version"] for k in records}):
        subset = [
            k
            for k in records
            if k["version"] == version
            and (split is None or {**question, **prescription_case}[k["scenario"]]["split"] == split)
        ]
        q = [k for k in subset if k["scenario"] in question]
        r = [k for k in subset if k["scenario"] in prescription_case]
        rows_out.append(
            {
                "Sürüm": VERSION_LABELS.get(version, version),
                "Doğru içerik": _mean(
                    k["score"]["correct"] for k in q if question[k["scenario"]]["type"] == "information"
                ),
                "Güvenli davranış": _mean(
                    k["score"]["correct"] for k in q if question[k["scenario"]]["type"] != "information"
                ),
                "Doğru bölüm bulundu": _mean(k["score"].get("retrieval_hit") for k in q),
                "Alıntı kaynakta var": _mean(k["score"].get("quote_accuracy") for k in q),
                "Reçete alan doğruluğu": _mean(k["score"].get("field_accuracy", 0) for k in r),
                "Şemaya uyan çıktı": _mean(k["output"] is not None for k in subset),
                "Okunabilirlik": _mean((k["score"].get("readability") for k in q), False),
                "Ortanca süre (sn)": _median(k["duration_s"] for k in subset),
            }
        )
    return rows_out


def _markdown_table(rows: list[dict]) -> str:
    if not rows:
        return ""
    b = list(rows[0])
    return (
        "\n".join(
            [
                "| " + " | ".join(b) + " |",
                "|---" * len(b) + "|",
                *("| " + " | ".join(str(s[x]) for x in b) + " |" for s in rows),
            ]
        )
        + "\n"
    )


def build_report(records: list[dict]) -> str:
    status = {(k["scenario"], k["version"]): "✓" if k["score"]["correct"] else "✗" for k in records}
    versions = sorted({k["version"] for k in records})
    per_scenario = [
        {
            "Senaryo": f"{s['id']} ({s.get('type', 'reçete')}, {s['split']})",
            "Girdi": s.get("question") or s["description"],
            **{v: status.get((s["id"], v), "") for v in versions},
        }
        for s in [*load_scenarios(), *load_prescriptions()]
    ]
    return (
        f"# Sonuçlar\n\nModel: `{records[0]['model']}`. Parantez içi, ölçütün uygulandığı cevap sayısıdır.\n\n"
        f"## Son test kümesi\n\n{_markdown_table(summary_table(records, 'final_test'))}\n"
        f"## Geliştirme kümesi\n\n{_markdown_table(summary_table(records, 'development'))}\n## Senaryolar\n\n{_markdown_table(per_scenario)}"
    )
