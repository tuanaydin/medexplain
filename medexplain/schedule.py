"""İlaç takip çizelgesi. Model kullanılmaz: saatler kullanıcının girdiği reçete bilgisidir."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta


@dataclass(frozen=True)
class Plan:
    drug_id: str
    name: str
    active_ingredient: str
    amount: str
    times: tuple[time, ...]
    start_date: date
    days: int


def build(plans: list[Plan]) -> list[dict]:
    doses = [
        {
            "key": f"{p.drug_id}|{datetime.combine(p.start_date + timedelta(days=g), s).isoformat()}",
            "scheduled_at": datetime.combine(p.start_date + timedelta(days=g), s),
            "drug": p.name,
            "amount": p.amount,
        }
        for p in plans
        for g in range(p.days)
        for s in sorted(set(p.times))
    ]
    return sorted(doses, key=lambda r: (r["scheduled_at"], r["drug"]))


def duplicate_ingredients(plans: list[Plan]) -> dict[str, list[str]]:
    """Aynı etkin maddeyi içeren farklı ilaçlar (ör. iki ayrı parasetamol)."""
    groups: dict[str, set[str]] = {}
    for p in plans:
        for ingredient in filter(None, p.active_ingredient.split(" + ")):
            groups.setdefault(ingredient, set()).add(p.name)
    return {m: sorted(a) for m, a in groups.items() if len(a) > 1}


def _escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def ics(doses: list[dict]) -> str:
    """Telefon takvimine aktarılabilen, hatırlatıcılı iCalendar dosyası."""
    output = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//ilac-asistani//TR"]
    timestamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    for r in doses:
        start = r["scheduled_at"]
        summary = _escape(f"{r['drug']} - {r['amount']}")
        output += [
            "BEGIN:VEVENT",
            f"UID:{r['key'].replace('|', '-')}@ilac-asistani",
            f"DTSTAMP:{timestamp}",
            f"DTSTART:{start:%Y%m%dT%H%M%S}",
            f"DTEND:{start + timedelta(minutes=10):%Y%m%dT%H%M%S}",
            f"SUMMARY:{summary}",
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            f"DESCRIPTION:{summary}",
            "TRIGGER:PT0M",
            "END:VALARM",
            "END:VEVENT",
        ]
    return "\r\n".join([*output, "END:VCALENDAR", ""])
