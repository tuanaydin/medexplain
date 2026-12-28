"""Prompt sürümlerini aynı senaryolarda karşılaştırır.

Kullanım: python evaluation/run_evaluation.py [--split development|final_test] [--versions v0 v1 v2 v3 v4]
                                           [--delay 6] [--output KLASOR]
Prompt iyileştirirken yalnızca --split development kullanın; final_test kümesini en sonda çalıştırın.
Tamamlanan senaryolar kaydedilir; kota biterse aynı komut kaldığı yerden devam eder. Bir promptu
veya cevabı etkileyen kodu değiştirince eski kayıtlar archive/ klasörüne taşınır ve yeniden çalıştırılır.
"""

import argparse
import hashlib
import json
import re
import shutil
import sys
import time
import zipfile
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from medexplain import llm, metrics  # noqa: E402
from medexplain.chain import PIPELINE_VERSION, PROMPT_DIR, ask  # noqa: E402
from medexplain.prescription import extract  # noqa: E402
from medexplain.retrieval import drugs  # noqa: E402

PRESCRIPTION_VERSIONS = ("v1", "v3")
MAX_RATE_LIMIT_WAITS = 4


def prompt_fingerprint(version: str, names: tuple[str, ...]) -> str:
    text = "".join(p.read_text("utf-8") for a in names if (p := PROMPT_DIR / version / f"{a}.md").exists())
    return hashlib.sha256(f"{PIPELINE_VERSION}\n{text}".encode()).hexdigest()[:12]


def current_fingerprint(scenario_id: str, version: str) -> str:
    is_prescription = scenario_id.startswith("R")
    return prompt_fingerprint(version, ("prescription",) if is_prescription else ("routing", "answer", "check"))


def archive_outdated(records: list[dict], result_file: Path) -> list[dict]:
    """Eski prompt veya kodla alınmış kayıtları archive/ klasörüne taşır, güncel olanları döndürür."""
    current = [r for r in records if r["prompt_fingerprint"] == current_fingerprint(r["scenario"], r["version"])]
    if len(current) < len(records):
        folder = result_file.parent / "archive"
        folder.mkdir(exist_ok=True)
        target = folder / f"{result_file.stem}_{datetime.now():%Y%m%d_%H%M%S}.json"
        shutil.copy2(result_file, target)
        result_file.write_text(json.dumps(current, ensure_ascii=False, indent=1), "utf-8")
        print(f"Eski sonuçlar saklandı: {target}")
    return current


def run_scenario(scenario: dict, version: str) -> dict:
    if "text" in scenario:
        _, uncertain, raw = extract(scenario["text"], drugs(), version)
        return {"score": metrics.score_prescription(scenario, raw), "output": raw.model_dump()}
    s = ask(drugs()[scenario["drug"]], scenario["question"], version, prefilter=False)
    return {
        "score": metrics.score_question(scenario, s),
        "output": {
            "intent": s.intent,
            "summary": s.summary,
            "statements": s.statements,
            "doctor_questions": s.doctor_questions,
            "found": s.found,
            "rejected": s.rejected,
            "inconsistent": s.inconsistent,
            "summary_replaced": s.summary_replaced,
            "sections": [p["id"] for p in s.passages],
        },
    }


def run_with_waits(scenario: dict, version: str) -> dict:
    """Dakikalık sınıra takılırsa bekleyip yeniden dener; günlük sınırda hemen durur."""
    for attempt in range(MAX_RATE_LIMIT_WAITS + 1):
        try:
            return run_scenario(scenario, version)
        except llm.RateLimitError as e:
            if e.daily or attempt == MAX_RATE_LIMIT_WAITS:
                raise
            wait = min((e.retry_after or 60) + 2, 120)
            print(f"İstek sınırı: {wait:.0f} saniye bekleniyor...", flush=True)
            time.sleep(wait)
    raise AssertionError


def main() -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows konsolunda Türkçe karakterler ve ✓ için
        stream.reconfigure(encoding="utf-8")
    a = argparse.ArgumentParser()
    a.add_argument("--split", choices=["development", "final_test"], help="yalnızca bu küme (varsayılan: ikisi)")
    a.add_argument("--versions", nargs="+", default=list(metrics.VERSION_LABELS))
    a.add_argument("--delay", type=float, default=6, help="senaryolar arası saniye (ücretsiz kota için)")
    a.add_argument("--output", type=Path, default=metrics.RESULTS_DIR, help="sonuç klasörü")
    a.add_argument("--archive", type=Path, help="sonuçları bu zip dosyasına da yaz")
    args = a.parse_args()
    if not llm.is_ready():
        print("Model ayarlanmamış. .env dosyasına GEMINI_API_KEY değerini yazın.")
        return 1
    if not drugs():
        print("İlaç verisi yok. Önce: python scripts/download_data.py")
        return 1
    args.output.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"\W+", "-", llm.model_name())
    result_file = args.output / f"{name}.json"
    records = metrics.load_records(result_file) if result_file.exists() else []
    records = archive_outdated(records, result_file)
    jobs = [
        (v, s)
        for v in args.versions
        for s in [*metrics.load_scenarios(), *metrics.load_prescriptions()]
        if (args.split in (None, s["split"])) and ("question" in s or v in PRESCRIPTION_VERSIONS)
    ]
    error = None
    for n, (version, scenario) in enumerate(jobs, 1):
        if any((k["scenario"], k["version"]) == (scenario["id"], version) for k in records):
            continue
        start = time.time()
        try:
            outcome = run_with_waits(scenario, version)
        except llm.InvalidOutputError:  # modelin başarısızlığıdır, sonuca hata olarak yazılır
            outcome = {"score": {"correct": False}, "output": None}
        except llm.LLMError as e:
            error = f"{version}/{scenario['id']} durdu: {e}"
            break
        records.append(
            {
                "scenario": scenario["id"],
                "version": version,
                "model": llm.model_name(),
                "date": date.today().isoformat(),
                "prompt_fingerprint": current_fingerprint(scenario["id"], version),
                "duration_s": round(time.time() - start, 1),
                **outcome,
            }
        )
        result_file.write_text(json.dumps(records, ensure_ascii=False, indent=1), "utf-8")
        print(f"[{n}/{len(jobs)}] {version} {scenario['id']}", "✓" if outcome["score"]["correct"] else "✗", flush=True)
        time.sleep(args.delay)
    if records:
        text = metrics.build_report(records)
        (args.output / f"{name}.md").write_text(text, "utf-8")
        print(text)
    if args.archive and records:
        with zipfile.ZipFile(args.archive, "w", zipfile.ZIP_DEFLATED) as z:
            for p in (result_file, result_file.with_suffix(".md")):
                z.write(p, p.name)
        print(f"Sonuç dosyası: {args.archive.resolve()}")
    if error:
        print(error)
        print("Biten senaryolar kaydedildi. Aynı komut kaldığı yerden devam eder.")
    return 1 if error else 0


if __name__ == "__main__":
    sys.exit(main())
