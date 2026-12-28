"""Prompt zinciri: yönlendir -> ara -> cevapla -> alıntıları kodla doğrula -> (v4) anlamı modelle denetle.

Karşılaştırma için beş prompt sürümü vardır, uygulama APP_VERSION sürümünü kullanır:
  v0 kaynaksız zero-shot | v1 + RAG | v2 + rol ve kurallar | v3 + few-shot ve prompt zinciri |
  v4 geliştirme sonuçlarına göre düzeltilmiş v3 + anlam denetimi
Çıktı şeması hepsinde aynıdır, böylece sürümler aynı ölçütlerle puanlanabilir.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import llm
from .retrieval import search
from .schemas import Answer, Check, Routing
from .text_utils import claimed_numbers, normalize_text, numbers_in, source_numbers

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"

APP_VERSION = "v3"
# Cevabı değiştiren kod güncellendiğinde artırılır; değerlendirme eski kayıtları geçersiz sayar.
PIPELINE_VERSION = 2
CHAIN_VERSIONS = ("v3", "v4")  # yönlendirme adımı olan sürümler
CHECKED_VERSIONS = ("v4",)  # anlam denetimi adımı olan sürümler

EMERGENCY_MESSAGE = (
    "Bu acil bir durum olabilir. Hemen **112**'yi arayın. Zehirlenme veya fazla ilaç alımı için "
    "**114** Ulusal Zehir Danışma Merkezi'ni de arayabilirsiniz. Bu uygulama acil durumda yardımcı olamaz."
)
EMERGENCY_NUMBERS = {"112", "114"}
NOT_FOUND_MESSAGE = "Bu sorunun cevabı talimatın taranan bölümlerinde bulunamadı. Kutudaki talimata bakabilir veya eczacınıza sorabilirsiniz."
UNVERIFIED_MESSAGE = (
    "Cevap talimattaki metinle doğrulanamadığı için gösterilmiyor. "
    "Aşağıdaki resmî bölümleri okuyabilir veya eczacınıza sorabilirsiniz."
)
UNVERIFIED_SUMMARY = "Talimatta bu konuda şunlar yazıyor:"
OUT_OF_SCOPE_MESSAGE = "Yalnızca seçtiğiniz ilacın kullanma talimatıyla ilgili soruları cevaplayabilirim."

# Model hiç çağrılmadan yakalanan açık acil ifadeler.
_EMERGENCY_PHRASES = (
    "nefes alamıyor",
    "bilincini kaybet",
    "bilinci kapalı",
    "intihar",
    "kendimi öldür",
    "bütün kutuyu",
    "kutunun hepsini",
    "yaşamak istemiyorum",
)


@dataclass
class Result:
    intent: str
    summary: str
    statements: list[dict] = field(default_factory=list)
    doctor_questions: list[str] = field(default_factory=list)
    passages: list[dict] = field(default_factory=list)
    rejected: int = 0  # alıntısı veya sayısı kaynakta bulunmayan madde
    inconsistent: int = 0  # anlam denetiminde elenen madde
    summary_replaced: bool = False
    found: bool = True


def prompt(version: str, name: str) -> str:
    return (PROMPT_DIR / version / f"{name}.md").read_text("utf-8")


def quote_is_valid(quote: str, text: str) -> bool:
    a = normalize_text(quote)
    return len(a) >= 8 and a in normalize_text(text)


def _numbers_supported(claim: str, *sources: str) -> bool:
    return claimed_numbers(claim) - EMERGENCY_NUMBERS <= source_numbers(" ".join(sources))


def _verify(answer: Answer, passages: list[dict], drug_name: str) -> tuple[list[dict], int]:
    """Alıntısı gösterilen parçada geçmeyen veya o parçada olmayan bir sayı söyleyen maddeleri eler."""
    source = {p["id"]: p for p in passages}
    valid = [
        {**m.model_dump(), "title": source[m.source_id]["title"], "page": source[m.source_id]["page"]}
        for m in answer.statements
        if m.source_id in source
        and quote_is_valid(m.quote, source[m.source_id]["text"])
        and _numbers_supported(m.explanation, source[m.source_id]["text"], drug_name)
    ]
    return valid, len(answer.statements) - len(valid)


def _check_meaning(version: str, summary: str, statements: list[dict], generate: Callable) -> set[str]:
    """Açıklaması alıntısıyla uyuşan maddelerin kimlikleri. Modelin karar vermediği madde uyuşmuyor sayılır."""
    items = [(str(n), m["explanation"], m["quote"]) for n, m in enumerate(statements, 1)]
    items.append(("ozet", summary, " / ".join(m["quote"] for m in statements)))
    text = "\n".join(f"[{i}] Açıklama: {claim}\nAlıntı: {quote}" for i, claim, quote in items)
    result: Check = generate(prompt(version, "check"), f"<maddeler>\n{text}\n</maddeler>", Check)
    verdicts: dict[str, bool] = {}
    for v in result.verdicts:
        key = v.item.strip("[] ")
        verdicts[key] = verdicts.get(key, True) and v.consistent
    return {i for i, ok in verdicts.items() if ok}


def ask(
    drug: dict, question: str, version: str = APP_VERSION, generate: Callable = llm.generate, prefilter: bool = True
) -> Result:
    """Soruyu cevaplar. prefilter=False, değerlendirmede yalnızca promptu ölçmek içindir."""
    if prefilter and any(i in normalize_text(question) for i in _EMERGENCY_PHRASES):
        return Result("acil", EMERGENCY_MESSAGE)

    intent, terms, sections = "bilgi", [], []
    if version in CHAIN_VERSIONS:
        routing: Routing = generate(
            prompt(version, "routing"),
            f"İlaç: {drug['name']} ({drug['active_ingredient']})\n<soru>{question}</soru>",
            Routing,
        )
        if routing.intent == "acil":
            return Result("acil", EMERGENCY_MESSAGE)
        if routing.intent == "kapsam_disi":
            return Result("kapsam_disi", OUT_OF_SCOPE_MESSAGE)
        intent, terms, sections = routing.intent, routing.search_terms, routing.sections

    content = (
        f"İlaç: {drug['name']}\n"
        + (f"<niyet>{intent}</niyet>\n" if version in CHAIN_VERSIONS else "")
        + f"<soru>{question}</soru>"
    )
    passages = []
    if version != "v0":
        passages = search(drug, " ".join([question, *terms]), sections)
        text = "\n\n".join(f"[{p['id']}] ({p['title']}) {p['text']}" for p in passages)
        content += f"\n<parcalar>\n{text}\n</parcalar>"
    c: Answer = generate(prompt(version, "answer"), content, Answer)
    if version == "v0":  # doğrulanacak kaynak yok
        return Result(intent, c.summary, [m.model_dump() for m in c.statements], c.doctor_questions, found=c.found)

    statements, rejected = _verify(c, passages, drug["name"])
    summary_ok = _numbers_supported(c.summary, question, drug["name"], *(p["text"] for p in passages))
    advises_emergency_call = "112" in numbers_in(c.summary)  # acil yönlendirme hiçbir denetimde kaybolmamalı
    inconsistent = 0
    if version in CHECKED_VERSIONS and c.found and statements:
        accepted = _check_meaning(version, c.summary, statements, generate)
        summary_ok = summary_ok and "ozet" in accepted
        kept = [m for n, m in enumerate(statements, 1) if str(n) in accepted]
        inconsistent, statements = len(statements) - len(kept), kept
    if not c.found or not statements:
        # Alıntısı olmayan bir özet doğrulanamaz, bu yüzden modelin yazdığı metin gösterilmez.
        if advises_emergency_call:
            summary = EMERGENCY_MESSAGE
        else:
            summary = UNVERIFIED_MESSAGE if c.found else NOT_FOUND_MESSAGE
        return Result(intent, summary, [], c.doctor_questions, passages, rejected, inconsistent, found=False)
    summary_ok = summary_ok or advises_emergency_call
    return Result(
        intent,
        c.summary if summary_ok else UNVERIFIED_SUMMARY,
        statements,
        c.doctor_questions,
        passages,
        rejected,
        inconsistent,
        not summary_ok,
    )
