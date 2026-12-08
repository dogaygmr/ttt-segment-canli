"""Segmentasyon Yetkinlik Testi - canlı sunum ekranı.

Tally API'den seçili zaman aralığındaki (varsayılan: son 20 dk) tamamlanmış
gönderimleri çeker ve TTT_Segmenti dağılımını çizer. İzleyenin hiçbir hesaba
giriş yapması gerekmez; API anahtarı yalnızca sunucuda durur.
"""
from __future__ import annotations

import html
import os
from collections import Counter
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests
import streamlit as st

# --------------------------------------------------------------------------- ayarlar
FORM_ID = os.getenv("TALLY_FORM_ID", "RW5z24")
API_BASE = os.getenv("TALLY_API_BASE", "https://api.tally.so")
API_URL = API_BASE + "/forms/{form_id}/submissions"
TZ = ZoneInfo("Europe/Istanbul")
SEG_FIELD = "TTT_Segmenti"
SCORE_FIELD = "Toplam_Puan"
SEGMENTS = [  # sabit sıra (A en yüksek), kullanıcı paleti
    ("A", "#0F5C6E"),
    ("B", "#14A89A"),
    ("C", "#F08A24"),
    ("D", "#7B4FD0"),
]


def segment_from_score(score) -> str:
    """Segment formdaki puan kuralıyla belirlenir: 100 -> A, 80 -> B, 40-60 -> C, 40 altı -> D.
    Kayıttaki segment adına bakılmaz; böylece formdaki ad değişiklikleri eski/yeni yanıtları karıştırmaz."""
    if score is None:
        return ""
    if score >= 100:
        return "A"
    if score == 80:
        return "B"
    if score >= 40:
        return "C"
    return "D"
# Ekranda gösterilecek isimler: Tally'de saklanan değer -> görünen ad (giriş dosyası değiştirebilir)
DEFAULT_SEG_LABELS = {  # ekranda görünen adlar
    "A": "🏆 Segmentasyon Ustası",
    "B": "🎯 Segmentasyon Uzmanı",
    "C": "🧭 Segmentasyon Öncüsü",
    "D": "🌱 Yeni Yetenek",
}
DEFAULT_TEAMS = ["ABDIMED", "ACHILLES", "ALBATROS", "ARES", "ASTERIA", "CUROSURF", "DIYABET", "DRAGON", "EAGLE", "ENDOKRIN", "EROS", "FENIKS", "HELIOS", "HEMATOLOJI 1", "HEMATOLOJI 2", "HEMATOLOJI 3", "HEPATOLOJI", "HERAKLES", "HERCULES", "IMMUNOLOJI", "KRIOS", "LEON", "MARS", "MS", "NADIR", "NMS", "OFTALMOLOJI", "OFTALMOLOJI II", "OFTALMOLOJI III", "OFTALMOLOJI RETINA", "ONKOLOJI", "PAH", "PARKINSON", "PEGASUS", "PERSEUS", "POSEIDON", "RHODOS", "THOR", "TIGER", "UROLOJI"]  # yedek liste; asıl liste formdan canlı okunur
try:
    import json as _json
    SEG_LABELS = {**DEFAULT_SEG_LABELS, **(_json.loads(os.getenv("TALLY_SEGMENT_LABELS") or "null") or {})}
    TEAM_LIST = _json.loads(os.getenv("TALLY_TEAMS") or "null") or DEFAULT_TEAMS
except ValueError:
    SEG_LABELS, TEAM_LIST = DEFAULT_SEG_LABELS, DEFAULT_TEAMS
TEAM_TITLES = {"takim", "takım", "team"}
ALL_TEAMS = "Tüm takımlar"
PAGE_TITLE = os.getenv("TALLY_PAGE_TITLE", "Segmentasyon Gücümüz 💪")
FORM_LABEL = os.getenv("TALLY_FORM_LABEL", "Segmentasyon Yetkinlik Testi")
WINDOWS = {"Son 20 dk": 20, "Son 1 saat": 60, "Bugün": "day", "Tümü": None}
AUTO_REFRESH_SEC = 30


def api_key() -> str | None:
    try:
        key = st.secrets.get("TALLY_API_KEY")
    except Exception:
        key = None
    return key or os.getenv("TALLY_API_KEY")


# --------------------------------------------------------------------------- veri
def iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_submissions(key: str, start: datetime | None, end: datetime) -> tuple[list[dict], list[dict]]:
    out: list[dict] = []
    questions: list[dict] = []
    params = {"filter": "completed", "limit": 500, "endDate": iso_utc(end)}
    if start is not None:
        params["startDate"] = iso_utc(start)
    for page in range(1, 51):
        params["page"] = page
        r = requests.get(
            API_URL.format(form_id=FORM_ID),
            params=params,
            headers={"Authorization": f"Bearer {key}"},
            timeout=20,
        )
        if r.status_code == 401:
            raise RuntimeError("Tally API anahtarı geçersiz veya yetkisiz (401).")
        if r.status_code == 404:
            raise RuntimeError(f"Form bulunamadı: {FORM_ID} (404).")
        if r.status_code == 429:
            raise RuntimeError("Tally istek sınırına takıldı (429). Biraz sonra yenileyin.")
        r.raise_for_status()
        data = r.json()
        if isinstance(data, dict) and isinstance(data.get("data"), dict):
            data = data["data"]
        out.extend(data.get("submissions") or [])
        if not questions:
            questions = data.get("questions") or []
        if not data.get("hasMore"):
            break
    return out, questions


@st.cache_data(ttl=300, show_spinner=False)
def fetch_team_options(key: str, form_id: str) -> list[str]:
    """Formdaki "Takım" açılır listesinin güncel seçenekleri (5 dk önbellek)."""
    try:
        r = requests.get(f"{API_BASE}/forms/{form_id}",
                         headers={"Authorization": f"Bearer {key}"}, timeout=15)
        r.raise_for_status()
        blocks = r.json().get("blocks") or []
    except Exception:
        return []
    opts = []
    for b in blocks:
        if b.get("type") == "DROPDOWN_OPTION":
            text = str((b.get("payload") or {}).get("text") or "").strip()
            if text and text not in opts:
                opts.append(text)
    return opts


def _find(obj, name: str, depth: int = 0):
    """Hesaplanan alan değerini birkaç olası biçimde arar:
    {"TTT_Segmenti": "..."}  |  [{"name": "TTT_Segmenti", "value": "..."}]  |  iç içe yapılar."""
    if depth > 5 or obj is None:
        return None
    if isinstance(obj, dict):
        if name in obj and not isinstance(obj[name], (dict, list)):
            return obj[name]
        label = obj.get("name") or obj.get("title") or obj.get("label")
        if label == name:
            for k in ("value", "answer", "formattedAnswer"):
                if obj.get(k) not in (None, ""):
                    v = obj[k]
                    return v[0] if isinstance(v, list) and v else v
        for v in obj.values():
            hit = _find(v, name, depth + 1)
            if hit is not None:
                return hit
    elif isinstance(obj, list):
        for v in obj:
            hit = _find(v, name, depth + 1)
            if hit is not None:
                return hit
    return None


def team_question_ids(questions: list[dict]) -> set[str]:
    ids = set()
    for q in questions:
        title = str(q.get("title") or q.get("label") or "").strip().casefold()
        if title in TEAM_TITLES or any(t in title for t in TEAM_TITLES):
            ids.add(q.get("id"))
    return ids


def to_records(subs: list[dict], questions: list[dict]) -> list[dict]:
    """Her gönderimi {seg, score, team} kaydına indirger."""
    tq = team_question_ids(questions)
    recs = []
    for s in subs:
        resp = s.get("responses") or []
        seg = _find(resp, SEG_FIELD)
        score = _find(resp, SCORE_FIELD)
        team = None
        for r in resp:
            if r.get("questionId") in tq:
                a = r.get("answer")
                team = (a[0] if isinstance(a, list) and a else a) or None
        try:
            score = float(score) if score is not None else None
        except (TypeError, ValueError):
            score = None
        recs.append({"seg": segment_from_score(score),
                     "score": score, "team": str(team).strip() if team else None})
    return recs


def summarize(recs: list[dict]) -> dict:
    counts: Counter = Counter()
    missing, scores = 0, []
    known = {s for s, _ in SEGMENTS}
    for r in recs:
        if r["score"] is not None:
            scores.append(r["score"])
        if r["seg"] in known:
            counts[r["seg"]] += 1
        else:
            missing += 1
    n = sum(counts.values())
    return {"counts": counts, "n": n, "missing": missing,
            "avg": (sum(scores) / len(scores)) if scores else None}


@st.cache_data(ttl=10, show_spinner=False)
def load(key: str, window, minute_bucket: str):
    now = datetime.now(TZ)
    if window is None:
        start = None
    elif window == "day":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        start = now - timedelta(minutes=window)
    subs, questions = fetch_submissions(key, start, now)
    return to_records(subs, questions), bool(team_question_ids(questions)), start, now, subs[:1]


# --------------------------------------------------------------------------- görünüm
st.set_page_config(page_title=PAGE_TITLE.replace("💪", "").strip(), page_icon="📊", layout="wide",
                   initial_sidebar_state="collapsed")

st.markdown("""
<link href="https://fonts.googleapis.com/css2?family=Red+Hat+Display:wght@600;800&family=Red+Hat+Text:wght@400;600&display=swap" rel="stylesheet">
<style>
#MainMenu, header[data-testid="stHeader"], footer, [data-testid="stToolbar"] {display:none !important;}
.stApp {background:#EEF1F7; overflow-x:hidden;}
html, body {overflow-x:hidden;}
.block-container {padding-top:0 !important; max-width:1240px;}
html, body, [class*="css"] {font-family:"Red Hat Text", system-ui, -apple-system, "Segoe UI", sans-serif;}
.band {background:#0B1F4B; color:#fff; margin:0 -100vw; padding:36px 100vw 88px;}
.band h1 {font-family:"Red Hat Display",system-ui,-apple-system,"Segoe UI",sans-serif; font-weight:800; font-size:clamp(32px,4.4vw,52px);
          line-height:1.05; margin:0; color:#fff; padding:0;}
.band p {color:#C7D1EE; font-size:18px; margin:10px 0 0;}
.band p b {color:#fff; font-weight:600;}
.card {background:#fff; border-radius:20px; margin-top:-64px; position:relative;
       box-shadow:0 20px 50px -24px rgba(11,31,75,.35); padding:clamp(20px,3vw,40px); color:#0B1F4B;}
.kpis {display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:16px;
       padding-bottom:24px; border-bottom:1px solid #E3E7F0;}
.kpi .l {color:#5B6787; font-size:15px;}
.kpi .v {font-family:"Red Hat Display",system-ui,-apple-system,"Segoe UI",sans-serif; font-weight:800; font-size:clamp(34px,4.6vw,52px); line-height:1.05; white-space:nowrap;}
.kpi .v small {font-size:.45em; color:#5B6787; font-weight:600; margin-left:6px;}
.kpi .v.t {font-size:clamp(22px,2.6vw,32px); white-space:normal;}
.bars {display:grid; gap:20px; padding-top:28px;}
.row {display:grid; grid-template-columns:minmax(0,15em) minmax(0,1fr) 8.5em; gap:18px; align-items:center;}
.nm {font-weight:600; font-size:19px; line-height:1.2;}
.trk {height:clamp(40px,5vw,60px); background:#F1F3F8; border-radius:12px; overflow:hidden;}
.fill {height:100%; border-radius:12px; animation:grow .9s cubic-bezier(.2,.8,.2,1);}
@keyframes grow {from {width:0}}
.pc {text-align:right; white-space:nowrap;}
.pc .v {font-family:"Red Hat Display",system-ui,-apple-system,"Segoe UI",sans-serif; font-weight:800; font-size:clamp(26px,3.2vw,40px); line-height:1;}
.pc small {display:block; color:#5B6787; font-size:14px;}
.empty {text-align:center; padding:40px 12px 8px; color:#5B6787; font-size:18px;}
.empty b {display:block; font-family:"Red Hat Display",system-ui,-apple-system,"Segoe UI",sans-serif; font-size:clamp(28px,4vw,42px); color:#0B1F4B;}
.note {margin-top:22px; padding-top:14px; border-top:1px solid #E3E7F0; color:#5B6787; font-size:14px;
       display:flex; flex-wrap:wrap; gap:6px 24px; justify-content:space-between;}
@media (max-width:700px){.kpis{grid-template-columns:1fr 1fr}
 .row{grid-template-columns:minmax(0,1fr) auto; gap:6px 12px}.row .trk{grid-column:1/-1; grid-row:2}}
@media (prefers-reduced-motion:reduce){.fill{animation:none}}
div[data-testid="stHorizontalBlock"] button {min-height:44px;}
</style>
""", unsafe_allow_html=True)

esc = html.escape
key = api_key()

# Zaman aralığı (?dk=20|60|gun|tumu) ve takım (?takim=...) linkten okunur; seçim değişince link güncellenir.
DK_TO_LABEL = {"20": "Son 20 dk", "60": "Son 1 saat", "gun": "Bugün", "tumu": "Tümü"}
LABEL_TO_DK = {v: k for k, v in DK_TO_LABEL.items()}


def sync_from_url(state_key: str, url_value: str) -> None:
    """Link değiştiyse (yeni açılış / farklı link) widget'ı linkteki değere getirir."""
    seen = f"_url_{state_key}"
    if st.session_state.get(seen) != url_value:
        st.session_state[seen] = url_value
        st.session_state[state_key] = url_value


def push_to_url(state_key: str, param: str, to_param, default) -> None:
    val = st.session_state.get(state_key)
    st.session_state[f"_url_{state_key}"] = val
    if val is None or val == default:
        st.query_params.pop(param, None)
    else:
        st.query_params[param] = to_param(val)


default_label = DK_TO_LABEL.get(st.query_params.get("dk", "20"), "Son 20 dk")
sync_from_url("win", default_label)

def label(seg: str) -> str:
    return SEG_LABELS.get(seg, seg)


def bucket_now() -> str:
    return datetime.now(TZ).strftime("%H:%M:%S")[:7]  # ~10 sn'lik kova


has_team_filter = bool(TEAM_LIST)
c1, ct, c2, c3 = st.columns([2.6, 1.6, 1.2, 1])
with c1:
    choice = st.segmented_control(
        "Zaman aralığı", list(WINDOWS), key="win", label_visibility="collapsed",
        on_change=push_to_url, args=("win", "dk", lambda v: LABEL_TO_DK[v], "Son 20 dk"),
    ) or "Son 20 dk"

# Takım seçenekleri: formdaki takım listesi + seçili aralıkta yanıt veren takımlar
seen_teams: list[str] = []
if key:
    try:
        _recs, _has_tq, *_ = load(key, WINDOWS[choice], bucket_now())
        has_team_filter = has_team_filter or _has_tq
        seen_teams = sorted({r["team"] for r in _recs if r["team"]})
    except Exception:
        pass
team = ALL_TEAMS
with ct:
    if has_team_filter:
        live_teams = fetch_team_options(key, FORM_ID) if key else []
        # Yalnızca formdaki güncel seçenekler; formdan çıkarılan takımlar listede görünmez
        # (yanıtları "Tüm takımlar" toplamında sayılmaya devam eder).
        opts = [ALL_TEAMS] + sorted(set(live_teams or TEAM_LIST))
        q_team = st.query_params.get("takim")
        sync_from_url("team", q_team if q_team in opts else ALL_TEAMS)
        if st.session_state.get("team") not in opts:
            st.session_state["team"] = ALL_TEAMS
        team = st.selectbox("Takım", opts, key="team", label_visibility="collapsed",
                            on_change=push_to_url, args=("team", "takim", str, ALL_TEAMS))
with c2:
    auto = st.toggle(f"Otomatik yenile ({AUTO_REFRESH_SEC} sn)", value=True)
with c3:
    if st.button("Şimdi yenile", type="primary", use_container_width=True):
        load.clear()
        fetch_team_options.clear()


def fmt_pct(v: float) -> str:
    return f"{v:.1f}".replace(".", ",") + "%"


def window_text(start, now) -> str:
    if choice == "Tümü":
        return f"tüm yanıtlar · {now:%H:%M} itibarıyla"
    if choice == "Bugün":
        return f"bugün 00:00 – {now:%H:%M}"
    return f"{start:%H:%M} – {now:%H:%M} arası ({choice.lower()})"


@st.fragment(run_every=AUTO_REFRESH_SEC if auto else None)
def board():
    if not key:
        st.error("TALLY_API_KEY tanımlı değil. .streamlit/secrets.toml dosyasına ya da ortam değişkenine ekleyin.")
        return
    try:
        recs, _, start, now, sample = load(key, WINDOWS[choice], bucket_now())
        if team != ALL_TEAMS:
            recs = [r for r in recs if r["team"] == team]
        res = summarize(recs)
    except Exception as e:  # ağ / API hataları
        st.markdown(f'<div class="band"><h1>{esc(PAGE_TITLE)}</h1>'
                    f'<p>{esc(FORM_LABEL)}</p></div>', unsafe_allow_html=True)
        st.error(f"Tally'den veri alınamadı: {e}")
        return

    counts, n = res["counts"], res["n"]
    leaders = [s for s, _ in SEGMENTS if n and counts[s] == max(counts.values())]
    top = label(leaders[0]) if len(leaders) == 1 else (f"{len(leaders)} segment eşit" if leaders else "–")
    avg = f'{round(res["avg"])}<small>/ 100</small>' if res["avg"] is not None else "–"

    rows = []
    for name, color in SEGMENTS:
        c = counts.get(name, 0)
        p = c / n * 100 if n else 0
        rows.append(f'<div class="row"><div class="nm">{esc(label(name))}</div>'
                    f'<div class="trk"><div class="fill" style="width:{p:.2f}%;background:{color}"></div></div>'
                    f'<div class="pc"><span class="v">{fmt_pct(p)}</span><small>{c} kişi</small></div></div>')
    empty = ('' if n else '<div class="empty"><b>Henüz yanıt yok</b>Seçili aralıkta tamamlanmış test bulunamadı. '
             'Katılımcılar gönderdikçe ekran kendini günceller.</div>')
    miss = f'{res["missing"]} yanıtta segment bilgisi yok, grafiğe dahil edilmedi' if res["missing"] else ''

    team_html = f' · Takım: <b>{esc(team)}</b>' if team != ALL_TEAMS else ''
    st.markdown(f"""
<div class="band"><h1>{esc(PAGE_TITLE)}</h1>
<p>{esc(FORM_LABEL)} · <b>{esc(window_text(start, now))}</b>{team_html}</p></div>
<div class="card">
  <div class="kpis">
    <div class="kpi"><div class="l">Katılımcı</div><div class="v">{n}</div></div>
    <div class="kpi"><div class="l">Ortalama puan</div><div class="v">{avg}</div></div>
    <div class="kpi"><div class="l">En kalabalık segment</div><div class="v t">{esc(top)}</div></div>
  </div>
  {empty}
  <div class="bars" style="{'opacity:.35' if not n else ''}">{''.join(rows)}</div>
  <div class="note"><span>Son güncelleme {now:%H:%M:%S}</span></div>
</div>""", unsafe_allow_html=True)

    if n == 0 and res["missing"] and st.query_params.get("debug") == "1":
        st.caption("Tanılama: segment okunamadı, ilk gönderimin ham yapısı:")
        st.json(sample)


board()
