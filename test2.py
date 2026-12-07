"""Segmentasyon Yetkinlik Testi -2 (Tally formu db66yd) için canlı sonuç ekranı.

Arayüzün tamamı app.py'den gelir; bu dosya yalnızca form kimliğini, ekranda
gösterilecek segment adlarını belirler. Takım listesi formdan canlı okunur.
"""
import json
import os
from pathlib import Path

os.environ["TALLY_FORM_ID"] = "db66yd"

# Tally'de saklanan değer -> katılımcının sonuç sayfasında gördüğü ad
os.environ["TALLY_SEGMENT_LABELS"] = json.dumps({
    "Segmentasyon Uzmanı": "🏆 Segmentasyon Uzmanı",
    "Fırsat Stratejisti": "🎯 Segmentasyon Öncüsü",
    "Segmentasyon Kaşifi": "🧭 Segmentasyon Yükselen Yıldızı",
    "Geleceğin Uzmanı": "🌱 Yeni Yetenek"
}, ensure_ascii=False)


_src = Path(__file__).with_name("app.py")
exec(compile(_src.read_text(encoding="utf-8"), str(_src), "exec"))
