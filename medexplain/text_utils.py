"""Türkçe metin yardımcıları."""

import re
import unicodedata


def turkish_lower(s: str) -> str:
    """Türkçe kurallarla küçük harfe çevirir (İ->i, I->ı)."""
    return unicodedata.normalize("NFC", s).replace("İ", "i").replace("I", "ı").lower()


def normalize_text(s: str) -> str:
    """Karşılaştırma için: küçük harf, noktalama yok, tek boşluk."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w%]+", " ", turkish_lower(s))).strip()


def appears_in(value: str, text: str) -> bool:
    """Değer metinde tam sözcük olarak geçiyor mu? "5 mg" için "25 mg" kabul edilmez."""
    v = normalize_text(value)
    return bool(v) and re.search(rf"(?<!\w){re.escape(v)}(?!\w)", normalize_text(text)) is not None


_ONES = {w: n for n, w in enumerate("bir iki üç dört beş altı yedi sekiz dokuz".split(), 1)}
_TENS = {w: 10 * n for n, w in enumerate("on yirmi otuz kırk elli altmış yetmiş seksen doksan".split(), 1)}
_NUMBER_WORDS = {**_ONES, **_TENS, "yüz": 100, "bin": 1000}
# "altı", "yedi", "yüz" gibi sözcükler sayı olmayabilir; açıklamada yalnızca bir ölçüden önce sayı sayılır.
_UNIT = re.compile(
    r"(saat|gün|hafta|yıl|yaş|kez|kere|defa|doz|tablet|kapsül|gram|miligram|mikrogram|bardak|öğün)\w*|ay(da|dan|lık)?|mg|ml|g"
)


def _parse_number_words(words: list[str]) -> int:
    total = current = 0
    for w in words:
        if w == "bin":
            total, current = total + max(current, 1) * 1000, 0
        elif w == "yüz":
            current = max(current, 1) * 100
        else:
            current += _NUMBER_WORDS[w]
    return total + current


def _written_numbers(text: str, only_measures: bool) -> set[str]:
    words = re.findall(r"\w+|[^\w\s]", turkish_lower(text))  # noktalama sayı gruplarını ayırır
    found, start = set(), 0
    while start < len(words):
        end = start
        while end < len(words) and words[end] in _NUMBER_WORDS:
            end += 1
        if end == start:
            start += 1
            continue
        group, after = words[start:end], words[end : end + 2]
        measured = bool(after) and _UNIT.fullmatch(after[0]) is not None
        # "bir doz unutursanız" ve "iki doz arasında" miktar bildirmez
        idiom = group == ["bir"] or (group == ["iki"] and len(after) == 2 and after[1].startswith("ara"))
        if not only_measures or (measured and not idiom):
            found.add(str(_parse_number_words(group)))
        start = end
    return found


def numbers_in(text: str) -> set[str]:
    """Rakamla yazılmış sayılar. "4.000" ile "4000" ve "2,5" ile "2.5" aynı sayılır."""
    text = re.sub(r"(?<=\d)\.(?=\d{3}(?!\d))", "", text)
    return {n.replace(",", ".") for n in re.findall(r"\d+(?:[.,]\d+)?", text)}


def claimed_numbers(text: str) -> set[str]:
    """Bir açıklamanın öne sürdüğü sayılar: rakamlar ve "sekiz tablet" gibi yazıyla verilen ölçüler."""
    return numbers_in(text) | _written_numbers(text, only_measures=True)


def source_numbers(text: str) -> set[str]:
    """Kaynağın desteklediği sayılar. "Çift doz" ifadesi iki dozu da destekler."""
    found = numbers_in(text) | _written_numbers(text, only_measures=False)
    return found | {"2"} if "çift" in turkish_lower(text) else found
