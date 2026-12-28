"""Kullanma talimatlarını TİTCK'den indirir ve bölümlere ayırır.

Belgelerin yeniden dağıtım izni belirtilmediği için metinler repoda tutulmaz; ilk açılışta indirilir.
"""

import hashlib
import json
import time
from datetime import date
from pathlib import Path
from typing import Iterator

import httpx
from pypdf import PdfReader

from .sectioning import split_sections

ROOT = Path(__file__).resolve().parent.parent
SOURCES_FILE = ROOT / "data/sources.json"
PDF_DIR, LEAFLET_DIR = ROOT / "data/pdf", ROOT / "data/leaflets"


def sources() -> list[dict]:
    return json.loads(SOURCES_FILE.read_text("utf-8"))


def _download(url: str) -> bytes:
    for n in range(4):
        try:
            r = httpx.get(url, timeout=60, follow_redirects=True)
            r.raise_for_status()
            if not r.content.startswith(b"%PDF"):
                raise ValueError("gelen dosya PDF değil")
            return r.content
        except httpx.HTTPError:
            if n == 3:
                raise
            time.sleep(2 * (n + 1))
    raise AssertionError


def prepare() -> Iterator[tuple[dict, str | None]]:
    """Her kaynak için (kaynak, hata) döndürür; hata yoksa None."""
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    LEAFLET_DIR.mkdir(parents=True, exist_ok=True)
    for k in sources():
        try:
            pdf = PDF_DIR / f"{k['id']}.pdf"
            if not pdf.exists():
                pdf.write_bytes(_download(k["url"]))
            if k.get("sha256") and hashlib.sha256(pdf.read_bytes()).hexdigest() != k["sha256"]:
                pdf.unlink()
                raise ValueError("belge, projede sınanan sürümden farklı")
            passages = split_sections([s.extract_text() or "" for s in PdfReader(pdf).pages], k["id"])
            (LEAFLET_DIR / f"{k['id']}.json").write_text(
                json.dumps(
                    {**k, "downloaded_on": date.today().isoformat(), "passages": passages}, ensure_ascii=False, indent=1
                ),
                "utf-8",
            )
            yield k, None
        except Exception as e:
            yield k, str(e)
