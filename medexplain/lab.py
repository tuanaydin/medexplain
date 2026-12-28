"""Tahlil sonucunu raporun kendi referans aralığıyla karşılaştırır. Model kullanmaz, değer saklamaz."""

import json
import re
from pathlib import Path

LAB_TESTS = Path(__file__).resolve().parent.parent / "data/lab_tests.json"
GUIDE_URL = "https://medlineplus.gov/lab-tests/how-to-understand-your-lab-results/"


def load_tests() -> dict[str, dict]:
    return {t["id"]: t for t in json.loads(LAB_TESTS.read_text("utf-8"))}


def parse_number(text: str) -> float | None:
    """ "13,2" ve "13.2" kabul edilir. "1.250" hem 1,25 hem 1250 olabileceği için reddedilir."""
    text = text.strip()
    if not text:
        return None
    if re.fullmatch(r"[1-9]\d{0,2}\.\d{3}", text):
        raise ValueError(f"“{text}” iki türlü okunabilir. Ondalık için virgül kullanın, binlik ayıracı yazmayın.")
    if not re.fullmatch(r"\d+(?:[.,]\d+)?", text, re.ASCII):
        raise ValueError(f"“{text}” sayı olarak okunamadı. Yalnızca sayı yazın, örneğin 13,2.")
    return float(text.replace(",", "."))


def compare(value: str, low: str, high: str) -> str:
    """Sonucun yerini döndürür: "below", "within" veya "above". Sınır değerler aralığın içindedir."""
    v, lo, hi = map(parse_number, (value, low, high))
    if v is None:
        raise ValueError("Sonucu yazın.")
    if lo is None and hi is None:
        raise ValueError("Raporunuzdaki referans aralığının en az bir sınırını yazın.")
    if lo is not None and hi is not None and lo >= hi:
        raise ValueError("Alt sınır üst sınırdan küçük olmalı.")
    if lo is not None and v < lo:
        return "below"
    return "above" if hi is not None and v > hi else "within"
