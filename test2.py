"""Segmentasyon Yetkinlik Testi -2 (Tally formu db66yd) için canlı sonuç ekranı.

Arayüzün tamamı app.py'den gelir; bu dosya yalnızca form kimliğini, ekranda
gösterilecek segment adlarını ve takım listesini belirler.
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

# Formdaki "Takım" açılır listesinin seçenekleri
os.environ["TALLY_TEAMS"] = json.dumps(["ABDIMED-PST", "ACHILLES", "AIO KARDIYORENAL", "AIO NOROPSIKIYATRI", "AIO OZEL MUAYENEHANE", "ALBATROS", "ARES", "ASTERIA", "BRX", "CUROSURF", "DIYABET", "DRAGON", "EAGLE", "ENDOKRIN", "EROS", "FENIKS", "HELIOS", "HELIOS 2", "HEMATOLOJI 1", "HEMATOLOJI 2", "HEMATOLOJI 3", "HEPATOLOJI", "HERAKLES", "HERCULES", "IMMUNOLOJI", "IMPACT", "KRIOS", "LEON", "MARS", "MS", "NADIR HASTALIKLAR", "NMS", "OFTALMOLOJI", "OFTALMOLOJI II", "OFTALMOLOJI III", "OFTALMOLOJI RETINA", "ONKOLOJI", "OTC-BTM", "PAH", "PARKINSON", "PEGASUS", "PERSEUS", "POSEIDON", "RHODOS", "THOR", "THOR 2", "TIGER", "TUKETICI SAGLIGI", "UROLOJI"], ensure_ascii=False)

_src = Path(__file__).with_name("app.py")
exec(compile(_src.read_text(encoding="utf-8"), str(_src), "exec"))
