"""Segmentasyon Yetkinlik Testi -2 (Tally formu db66yd) için canlı sonuç ekranı.

Arayüzün tamamı app.py'den gelir; bu dosya yalnızca form kimliğini değiştirir.
Böylece iki uygulama her zaman birebir aynı görünür.
"""
import os
from pathlib import Path

os.environ["TALLY_FORM_ID"] = "db66yd"
_src = Path(__file__).with_name("app.py")
exec(compile(_src.read_text(encoding="utf-8"), str(_src), "exec"))
