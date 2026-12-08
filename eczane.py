"""Eczane Pusulan Ne Kadar Güçlü? (Tally formu yX67a0) için canlı sonuç ekranı.

Arayüzün tamamı app.py'den gelir; bu dosya yalnızca formu, başlıkları ve
segment adlarını belirler. Takım listesi formdan canlı okunur.
"""
import json
import os
from pathlib import Path

os.environ["TALLY_FORM_ID"] = "yX67a0"
os.environ["TALLY_PAGE_TITLE"] = "Eczane Gücümüz 💪"
os.environ["TALLY_FORM_LABEL"] = "Eczane Pusulan Ne Kadar Güçlü?"
# Puan kuralı formla aynı: 100 -> A, 80 -> B, 40-60 -> C, 0-20 -> D
os.environ["TALLY_SEGMENT_LABELS"] = json.dumps({
    "A": "🏆 Saha Ustası",
    "B": "🎯 Saha Uzmanı",
    "C": "🧭 Saha Öncüsü",
    "D": "🌱 Yeni Yetenek",
}, ensure_ascii=False)

_src = Path(__file__).with_name("app.py")
exec(compile(_src.read_text(encoding="utf-8"), str(_src), "exec"))
