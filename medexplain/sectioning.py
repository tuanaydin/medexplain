"""Kullanma talimatı metnini standart başlıklarına göre bölümlere ayırır.

TİTCK kullanma talimatları aynı başlık sırasını izler. Her satırı bu başlıklarla
eşleştiririz. Gövdedeki bazı cümleler de başlığa benzediği için ("... nasıl kullanılır
bölümüne bakınız") adaylar arasından resmî sıraya uyan en uzun diziyi seçeriz.
Başlık satırları metinde kalır; yanlış eşleşme olsa bile hiçbir cümle kaybolmaz.
"""

import re

from .text_utils import normalize_text

SECTIONS = {
    "nedir": "Nedir ve ne için kullanılır",
    "kullanmayiniz": "Kullanılmaması gereken durumlar",
    "dikkat": "Dikkatli kullanılması gereken durumlar",
    "yiyecek": "Yiyecek ve içecekle kullanım",
    "hamilelik": "Hamilelik",
    "emzirme": "Emzirme",
    "arac": "Araç ve makine kullanımı",
    "yardimci_madde": "Yardımcı maddeler",
    "etkilesim": "Diğer ilaçlarla birlikte kullanım",
    "doz": "Uygun kullanım ve doz",
    "yaslilar_cocuklar": "Değişik yaş grupları",
    "ozel_durum": "Özel kullanım durumları",
    "fazla_doz": "Gerekenden fazla kullanıldığında",
    "unutulan_doz": "Doz unutulduğunda",
    "birakma": "Tedavi sonlandırıldığında",
    "yan_etki": "Olası yan etkiler",
    "saklama": "Saklama koşulları",
}

# (bölüm, sadeleştirilmiş satırda aranacak desen), resmî talimat sırasıyla.
_HEADING_PATTERNS = [
    ("nedir", r"^1 .*nedir ve ne için"),
    ("dikkat", r"^2 .*(kullanmadan|kullanılmadan) önce"),
    ("kullanmayiniz", r"aşağıdaki durumlarda kullanmayınız"),
    ("dikkat", r"aşağıdaki durumlarda dikkatli kullanınız"),
    ("yiyecek", r"yiyecek ve içecek ile (birlikte )?kullanılması"),
    ("hamilelik", r"^hamilelik$"),
    ("emzirme", r"^emzirme$"),
    ("arac", r"^araç ve makin[ea] kullanımı"),
    ("yardimci_madde", r"(içeriğinde|içinde|bileşiminde) bulunan .*yardımcı maddeler"),
    ("etkilesim", r"^diğer ilaçlar ?(ile|la) birlikte kullanım"),
    ("doz", r"^3 .*nasıl kullanılır"),
    ("doz", r"^uygun kullanım ve doz"),
    ("yaslilar_cocuklar", r"^değişik yaş grupları"),
    ("ozel_durum", r"^özel kullanım durumları"),
    ("fazla_doz", r"kullanmanız gerekenden (daha )?fazla.*(kullandıysanız|kullanmışsanız)"),
    ("unutulan_doz", r"^(?!unutulan).{0,60}(kullanmayı|almayı) unutursanız"),
    ("birakma", r"tedavi(si|nin)? sonlandırıldığında"),
    ("yan_etki", r"^4 .*yan etkiler"),
    ("saklama", r"^5 .*saklanması"),
]
_SIGNATURE_FOOTER = re.compile(
    r"5070 sayılı|turkiye\.gov\.tr|elektronik olarak imzalan|belge do[gğ]rulama|belge takip|güvenli elektronik", re.I
)
_MAX_HEADING_LENGTH = 130


def _heading_index(line: str) -> int | None:
    """Satır bir başlığa benziyorsa başlığın resmî sıradaki yerini döndürür."""
    s = normalize_text(line)
    if not s or len(s) > _MAX_HEADING_LENGTH:
        return None
    return next((n for n, (_, pattern) in enumerate(_HEADING_PATTERNS) if re.search(pattern, s)), None)


def _select_headings(lines: list[str]) -> dict[int, str]:
    """Aday başlıklardan sıraya uyan en uzun artan diziyi seçer: {satır no: bölüm}."""
    candidates = [(i, n) for i, s in enumerate(lines) if (n := _heading_index(s)) is not None]
    best: list[list[tuple[int, int]]] = []
    for i, n in candidates:
        previous = max((d for d in best if d[-1][1] < n), key=len, default=[])
        best.append([*previous, (i, n)])
    return {i: _HEADING_PATTERNS[n][0] for i, n in max(best, key=len, default=[])}


def _clean_lines(raw: str) -> list[str]:
    lines = []
    for line in raw.splitlines():
        line = re.sub(r"\s+", " ", line.replace("\uf0b7", "•")).strip()
        if not line or re.fullmatch(r"(sayfa )?\d+\s*([/(]?\s*\d+\)?)?", line, re.I):
            continue  # sayfa numarası
        if _SIGNATURE_FOOTER.search(line):
            continue  # e-imza altbilgisi
        lines.append(line)
    return lines


def _split_passages(text: str, max_length: int = 900) -> list[str]:
    sentences = re.split(r"(?<=[.!?:])\s+(?=[A-ZÇĞİÖŞÜ•\-–])|\s+(?=[•])", text)
    passages, current = [], ""
    for c in sentences:
        if current and len(current) + len(c) > max_length:
            passages.append(current.strip())
            current = ""
        current += " " + c
    if current.strip():
        passages.append(current.strip())
    return passages


def split_sections(pages: list[str], drug_id: str) -> list[dict]:
    lines, page_numbers = [], []
    for no, page in enumerate(pages, 1):
        clean = _clean_lines(page)
        lines += clean
        page_numbers += [no] * len(clean)
    # Baştaki içindekiler listesini atla: "1. ... nedir" başlığının son geçtiği yer gövdedir.
    starts = [i for i, s in enumerate(lines) if _heading_index(s) == 0]
    if not starts:
        raise ValueError(f"{drug_id}: '1. ... nedir ve ne için kullanılır' başlığı bulunamadı")
    lines, page_numbers = lines[starts[-1] :], page_numbers[starts[-1] :]
    headings = _select_headings(lines)
    section_lines: dict[str, list[tuple[str, int]]] = {}
    current = "nedir"
    for i, line in enumerate(lines):
        current = headings.get(i, current)
        section_lines.setdefault(current, []).append((line, page_numbers[i]))
    passages = []
    for section in SECTIONS:
        section_rows = section_lines.get(section, [])
        text, positions = "", []  # konumlar: her satırın metindeki başlangıcı ve sayfası
        for line, page in section_rows:
            positions.append((len(text), page))
            text += line + " "
        cursor = 0
        for n, p in enumerate(_split_passages(text), 1):
            cursor = text.index(p, cursor)
            page = max((k for k in positions if k[0] <= cursor), key=lambda k: k[0])[1]
            passages.append(
                {
                    "id": f"{drug_id}/{section}/{n}",
                    "section": section,
                    "title": SECTIONS[section],
                    "page": page,
                    "text": p,
                }
            )
            cursor += len(p)
    return passages
