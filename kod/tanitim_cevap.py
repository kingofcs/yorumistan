"""Tanıtım videosunun yorumlarına kısa cevap yazar (YouTube ve Instagram).

Oylamaya hiçbir şey saymaz; izleyiciyi Bölüm 1'e yönlendirir. Oyun duraklıyken de çalışır
(saatlik iş akışının bir adımı; elle: .github/workflows/tanitim.yml). ayarlar.json > tanitim > bitis tarihinden sonra kendiliğinden durur.
"""
import json
import os
import sys
import traceback
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "kod"))
import oylar as oy  # noqa: E402

CANLI = os.environ.get("CANLI") == "1"
DURUM = KOK / "veri" / "tanitim.json"

ONCE = [  # Bölüm 1 henüz yayında değilken
    "Teşekkürler! İlk soru Bölüm 1'de geliyor, kaçırmamak için takip et 🌳",
    "Çok yakında! Kurucunun adını Bölüm 1'in altına yazınca oylamaya sayılıyor.",
    "Hoş geldin! Bölüm 1'de ilk kararı sen vereceksin, takipte kal.",
]
ISIM_ONCE = [
    "{isim} güzel isim! Bölüm 1 çıkınca oraya yazarsan oylamaya sayılır.",
    "{isim} not aldık! Asıl oylama Bölüm 1'de, ismini orada da yaz.",
]
SONRA = [  # Bölüm 1 yayına girdikten sonra
    "Bölüm 1 yayında! Kurucunun adını oranın yorumlarına yaz, oylar orada sayılıyor 🌳",
    "Oylama başladı! Bölüm 1'e git, fikrini orada yaz.",
]


def log(*a):
    print(datetime.now().strftime("%H:%M"), *a, flush=True)


# Kısa övgü ve selamlar isim sanılmasın
ISIM_DEGIL = {"harika", "güzel", "guzel", "süper", "super", "mükemmel", "efsane", "bravo", "teşekkürler", "tesekkurler",
              "merhaba", "selam", "selamlar", "devam", "devamı", "wow", "vay", "beğendim", "tebrikler", "muhteşem",
              "şahane", "iyi", "evet", "hayır", "ilk", "takip", "takipteyim", "abone", "olmuş", "çok", "cok", "kral",
              "helal", "başarılar", "basarilar", "ne", "nasıl", "neden", "bekliyorum", "geldim", "ben", "sen"}


def isim_gibi(metin):
    """Kısa yorumda izinli bir erkek ismi geçiyorsa isim önerisi sayılır ("Kerem Bey olsun", "bence Arda")."""
    if len((metin or "").split()) > 8:   # uzun yorumlar isim önerisi değil, sohbet
        return None
    return oy.isim_cikar(metin, "kurucu")[0]


def bolum1_yayinda():
    try:
        d = json.loads((KOK / "veri" / "durum.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    simdi = datetime.now(ZoneInfo("Europe/Istanbul"))
    for a in d.get("arsiv", []):
        try:
            if a.get("bolum", 0) >= 1 and datetime.fromisoformat(a["yayin"]) <= simdi:
                return True
        except (KeyError, ValueError, TypeError):
            continue
    return False


def cevap(metin, sira, yayinda):
    if yayinda:
        return SONRA[sira % len(SONRA)]
    isim = isim_gibi(metin)
    if isim:
        return ISIM_ONCE[sira % len(ISIM_ONCE)].format(isim=isim)
    return ONCE[sira % len(ONCE)]


def calistir():
    import calistir as _c
    from datetime import datetime as _dt
    from zoneinfo import ZoneInfo as _Z
    if not _c.cevap_saati_mi(json.loads((KOK / "ayarlar.json").read_text(encoding="utf-8")),
                             _dt.now(_Z("Europe/Istanbul"))):
        print("Tanıtım: bu saatte cevap yazılmıyor (ayarlar > cevap_saatleri).")
        return
    cfg = json.loads((KOK / "ayarlar.json").read_text(encoding="utf-8"))
    t = cfg.get("tanitim") or {}
    if not t.get("acik"):
        log("Tanıtım cevapları kapalı.")
        return
    if t.get("bitis") and date.today().isoformat() > t["bitis"]:
        log("Tanıtım cevap süresi bitti, bir şey yapılmadı.")
        return
    durum = json.loads(DURUM.read_text(encoding="utf-8")) if DURUM.exists() else {"islenen": []}
    islenen = set(durum.get("islenen", []))
    butce = int(t.get("saatlik_en_fazla_cevap", 25))
    yayinda = bolum1_yayinda()
    from zernio import Zernio, yorum_sadele
    z = Zernio() if CANLI else None
    for plat, g in (t.get("gonderiler") or {}).items():
        hesap = cfg["platformlar"].get(plat, {})
        if not (hesap.get("acik") and g.get("gonderi_id") and g.get("hesap_id")):
            continue
        hamlar = z.yorumlar(g["gonderi_id"], g["hesap_id"]) if CANLI else []
        yorumlar = sorted((yorum_sadele(h, plat) for h in hamlar), key=lambda y: y.get("zaman") or "")
        log(f"{plat}: {len(yorumlar)} yorum")
        for y in yorumlar:
            if butce <= 0:
                break
            if not y.get("id") or y["sahip"] or y["cevaplandi"] or y["id"] in islenen:
                continue
            islenen.add(y["id"])
            if oy.elenir_mi(y["metin"]):  # küfür, link, reklam, boş: cevap yok
                continue
            metin = cevap(y["metin"], len(islenen), yayinda)
            try:
                if hesap.get("begeni") and not y.get("begenildi"):
                    try:
                        z.begen(y["id"])
                    except RuntimeError as e:
                        log("beğeni olmadı:", e)
                z.cevapla(y["id"], metin)
                butce -= 1
                log(f"{plat} @{y['yazar']}: '{y['metin'][:40]}' -> '{metin}'")
            except Exception as e:  # noqa: BLE001
                log("cevap olmadı:", e)
    durum["islenen"] = sorted(islenen)[-5000:]
    DURUM.write_text(json.dumps(durum, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    try:
        calistir()
    except Exception:
        hata = traceback.format_exc()
        with open(KOK / "veri" / "hatalar.log", "a", encoding="utf-8") as f:
            f.write(f"--- tanitim {datetime.now().isoformat()}\n{hata}\n")
        print(hata)
        sys.exit(1)
