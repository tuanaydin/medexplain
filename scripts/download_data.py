"""Kullanma talimatlarını indirir. Kullanım: python scripts/download_data.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from medexplain.data_source import prepare  # noqa: E402

for stream in (sys.stdout, sys.stderr):  # Windows konsolunda Türkçe karakterler için
    stream.reconfigure(encoding="utf-8")

errors_found = 0
for source, error in prepare():
    print("HATA " if error else "tamam", source["name"], error or "")
    errors_found += bool(error)
sys.exit(1 if errors_found else 0)
