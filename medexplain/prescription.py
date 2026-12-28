"""Kurgusal reçeteden bilgi çıkarma: model aktarır, Python denetler, kullanıcı onaylar."""

import re
from dataclasses import dataclass, field
from datetime import time
from typing import Callable

from . import llm
from .chain import prompt
from .schemas import PrescribedDrug, Prescription
from .text_utils import appears_in, normalize_text, turkish_lower

FIELD_LABELS = {
    "strength": "ilaç gücü",
    "amount": "bir seferde alınacak miktar",
    "times_per_day": "günlük sıklık",
    "times": "saatler",
    "duration_days": "süre",
}


@dataclass
class ExtractedDrug:
    drug: PrescribedDrug
    missing: list[str]
    warnings: list[str] = field(default_factory=list)
    drug_id: str | None = None


def parse_times(text: str) -> tuple[time, ...]:
    """ "9:00, 21.00" -> saatler. Geçersiz saat ValueError verir."""
    passages = [p for p in re.split(r"[,;\s]+", text.strip()) if p]
    return tuple(
        sorted(
            {
                time(*map(int, re.fullmatch(r"(\d{1,2})[:.](\d{2})", p).groups()))
                if re.fullmatch(r"\d{1,2}[:.]\d{2}", p)
                else _invalid_time(p)
                for p in passages
            }
        )
    )


def _invalid_time(p: str):
    raise ValueError(f"Geçersiz saat: {p}")


def match_drug(name: str, drugs: dict[str, dict]) -> str | None:
    """Adı bilgi bankasındaki tek bir ürünle eşleştirir; benzer ama farklı adı kabul etmez."""
    words = set(normalize_text(name).split())
    matches = [i for i, k in drugs.items() if words and normalize_text(k["name"]).split()[0] in words]
    return matches[0] if len(matches) == 1 else None


def split_by_drug(names: list[str], text: str) -> list[str]:
    """Her ilaca reçetenin yalnızca kendi kısmını verir; bir ilacın değeri ötekine bağlanamaz.

    Kısım, ilacın adının geçtiği satırın başından sonraki ilaca kadardır. Aynı satırda önce başka bir ilaç
    varsa ilacın adından başlar. Adı bulunamayan ilaç boş metin alır, böylece hiçbir değeri doğrulanmaz.
    """
    lowered = turkish_lower(text)
    positions: list[int | None] = []
    for name in names:
        pattern = r"\W+".join(map(re.escape, normalize_text(name).split()))
        found = [m.start() for m in re.finditer(rf"(?<!\w){pattern}(?!\w)", lowered)] if pattern else []
        positions.append(next((p for p in found if p not in positions), None))
    known = sorted(p for p in positions if p is not None)
    starts = {}
    for n, p in enumerate(known):
        line_start = lowered.rfind("\n", 0, p) + 1
        starts[p] = p if n and known[n - 1] >= line_start else line_start
    parts = []
    for p in positions:
        if p is None:
            parts.append("")
            continue
        following = next((starts[k] for k in known if k > p), len(text))
        parts.append(re.sub(r"^\s*\d+\s*[.)]\s", "", text[starts[p] : following]))  # "2) " sıra numarasıdır
    return parts


def validate(r: Prescription, text: str, drugs: dict[str, dict]) -> list[ExtractedDrug]:
    """Modelin yazdığı her değerin reçete metninde gerçekten geçtiğini kontrol eder."""
    outcome = []
    for i, part in zip(r.drugs, split_by_drug([d.name for d in r.drugs], text)):
        i = i.model_copy()
        warnings = []
        if not appears_in(i.name, text):
            warnings.append(f"“{i.name}” adı reçete metninde birebir geçmiyor.")
        if i.strength and not appears_in(i.strength, part):
            warnings.append(f"“{i.strength}” reçetede bu ilaç için geçmediği için silindi.")
            i.strength = None
        if i.amount and not appears_in(i.amount, re.sub(r"(?<=\d)\s*[xX]\s*(?=\d)", " ", part)):
            warnings.append(f"“{i.amount}” miktarı reçetede bu ilaç için geçmediği için silindi.")
            i.amount = None
        valid = [s for s in i.times if re.fullmatch(r"\d{1,2}[:.]\d{2}", s) and appears_in(s, part)]
        if len(valid) < len(i.times):
            warnings.append("Reçetede bu ilaç için yazmayan saatler silindi.")
        i.times = valid
        for field_name in ("times_per_day", "duration_days"):
            d = getattr(i, field_name)
            if d is not None and not re.search(rf"(?<!\d){d}(?!\d)", part.replace("x", " ").replace("X", " ")):
                warnings.append(f"{FIELD_LABELS[field_name].capitalize()} reçetede yazmadığı için silindi.")
                setattr(i, field_name, None)
        if i.times_per_day and i.times and i.times_per_day != len(i.times):
            warnings.append(f"Günde {i.times_per_day} kez yazıyor ama {len(i.times)} saat var. Eczacınıza sorun.")
        missing = [name for field_name, name in FIELD_LABELS.items() if not getattr(i, field_name)]
        matched_id = match_drug(i.name, drugs)
        if matched_id and i.strength and normalize_text(i.strength) not in normalize_text(drugs[matched_id]["name"]):
            warnings.append(f"Bilgi bankasındaki ürün farklı güçte: {drugs[matched_id]['name']}.")
            matched_id = None
        outcome.append(ExtractedDrug(i, missing, warnings, matched_id))
    return outcome


def extract(
    text: str, drugs: dict[str, dict], version: str = "v3", generate: Callable = llm.generate
) -> tuple[list[ExtractedDrug], list[str], Prescription]:
    r: Prescription = generate(prompt(version, "prescription"), f"<recete>\n{text}\n</recete>", Prescription)
    return validate(r, text, drugs), r.uncertainties, r
