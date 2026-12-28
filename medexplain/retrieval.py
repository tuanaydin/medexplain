"""RAG'in arama adımı: seçilen ilacın talimatında karakter n-gram TF-IDF araması.

Karakter n-gramları Türkçe eklere dayanıklıdır (hamile / hamilelikte / hamileyim).
Anlamca yakın ama yazımı farklı sözcükleri (gebe -> hamilelik) 1. adımdaki model,
arama terimi olarak ekler.
"""

import json
from functools import lru_cache
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer

from .text_utils import turkish_lower

LEAFLET_DIR = Path(__file__).resolve().parent.parent / "data/leaflets"


@lru_cache
def drugs(directory: Path = LEAFLET_DIR) -> dict[str, dict]:
    records = (json.loads(p.read_text("utf-8")) for p in sorted(directory.glob("*.json")))
    return {k["id"]: k for k in records if "passages" in k}


def search(drug: dict, query: str, sections: list[str] = (), limit: int = 5) -> list[dict]:
    """En ilgili parçaları döndürür; modelin seçtiği bölümler öne alınır."""
    passages = drug["passages"]
    if not passages:
        return []
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, preprocessor=turkish_lower)
    m = vectorizer.fit_transform([f"{p['title']} {p['title']} {p['text']}" for p in passages])
    scores = (m @ vectorizer.transform([query]).T).toarray().ravel()
    ranked = sorted(
        ({**p, "score": float(s) + (0.5 if p["section"] in sections else 0.0)} for p, s in zip(passages, scores)),
        key=lambda p: -p["score"],
    )
    return [p for p in ranked if p["score"] > 0.02][:limit]
