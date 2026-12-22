"""Anlatıcı seslendirmesi (ElevenLabs).

Anahtar GitHub Secret olarak ELEVENLABS_API_KEY adıyla gelir; dosyaya, nota ya da loga asla yazılmaz.
Anahtar yoksa, aylık sınır dolduysa, hesapta ayrılan krediden az kaldıysa ya da ElevenLabs hata verirse
video yine çıkar: anlatım yalnız altyazı olarak kalır, akış durmaz.

Kredi kuralı: her bölümde yalnız kısa anlatım (yaklaşık 200-300 harf). Aynı metin ikinci kez kredi harcamaz
(cikti/ses_onbellek). Harcanan harf sayısı durum.json > ses_kullanim alanında ay ay tutulur.
"""
import hashlib
import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import requests

KOK = Path(__file__).resolve().parent.parent
API = "https://api.elevenlabs.io"
SR = 44100
ONBELLEK = KOK / "cikti" / "ses_onbellek"


def anlatici():
    return json.loads((KOK / "veri" / "karakterler.json").read_text(encoding="utf-8"))["anlatici"]["ses"]


def _anahtar():
    return os.environ.get("ELEVENLABS_API_KEY", "").strip()


def _basliklar():
    return {"xi-api-key": _anahtar(), "Content-Type": "application/json"}


def kalan_kredi():
    """(paket, kalan kredi) ya da (None, None)."""
    if not _anahtar():
        return None, None
    try:
        r = requests.get(API + "/v1/user/subscription", headers=_basliklar(), timeout=30)
        if r.status_code != 200:
            return None, None
        j = r.json()
        return j.get("tier"), int(j.get("character_limit", 0)) - int(j.get("character_count", 0))
    except requests.RequestException:
        return None, None


def _etiketsiz(metin):
    return re.sub(r"\[[^\]]*\]\s*", "", metin).strip()


def _tts(metin, ses, model):
    govde = {"text": metin if model in ("eleven_v4", "eleven_v3") else _etiketsiz(metin),
             "model_id": model, "voice_settings": ses.get("ayar", {})}
    r = requests.post(f"{API}/v1/text-to-speech/{ses['voice_id']}?output_format=mp3_44100_128",
                      headers=dict(_basliklar(), Accept="audio/mpeg"), json=govde, timeout=120)
    if r.status_code == 200:
        return r.content
    raise RuntimeError(f"ElevenLabs {r.status_code}: {r.text[:160]}")


def _coz(mp3):
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "pipe:0", "-f", "f32le", "-ac", "1", "-ar", str(SR), "pipe:1"],
                       input=mp3, capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).copy()


def harf_sayisi(parcalar):
    return sum(len(m) for _, m in parcalar)


def anlatim(parcalar, sure, durum=None, cfg=None, log=print):
    """parcalar: [(saniye, metin), ...]. Dönen: süre boyunca mono ses dizisi ya da None (sessiz anlatım)."""
    ayar = (cfg or {}).get("seslendirme", {})
    if not ayar.get("acik", True):
        return None
    if not _anahtar():
        log("Seslendirme: ELEVENLABS_API_KEY yok, video altyazıyla çıkıyor.")
        return None
    ses = anlatici()
    ONBELLEK.mkdir(parents=True, exist_ok=True)

    def yol(metin, model):
        h = hashlib.sha256(json.dumps([metin, ses["voice_id"], model, ses.get("ayar")], ensure_ascii=False).encode()).hexdigest()[:20]
        return ONBELLEK / f"{h}.mp3"

    yeni = [(z, m) for z, m in parcalar if not yol(m, ses["model"]).exists()]
    gerek = harf_sayisi(yeni)
    if gerek:
        ay = datetime.now(ZoneInfo("Europe/Istanbul")).strftime("%Y-%m")
        kul = (durum if durum is not None else {}).setdefault("ses_kullanim", {"ay": ay, "harf": 0})
        if kul.get("ay") != ay:
            kul.clear()
            kul.update({"ay": ay, "harf": 0})
        sinir = int(ayar.get("aylik_harf_siniri", 15000))
        if kul["harf"] + gerek > sinir:
            log(f"Seslendirme: bu ayın sınırı ({sinir} harf) doldu, video altyazıyla çıkıyor.")
            return None
        _, kalan = kalan_kredi()
        if kalan is None:
            log("Seslendirme: ElevenLabs'e ulaşılamadı ya da anahtar geçersiz, video altyazıyla çıkıyor.")
            return None
        if kalan - gerek < int(ayar.get("en_az_kalan_kredi", 5000)):
            log(f"Seslendirme: hesapta {kalan} kredi kaldı, diğer işlerin payı korunuyor; video altyazıyla çıkıyor.")
            return None
    out = np.zeros(int(sure * SR), np.float32)
    son = 0.0
    modeller = [ses["model"]] + list(ses.get("yedek_modeller", []))
    for zaman, metin in parcalar:
        dosya = yol(metin, ses["model"])
        if not dosya.exists():
            hata = None
            for model in modeller:
                try:
                    veri = _tts(metin, ses, model)
                    dosya.write_bytes(veri)
                    kul["harf"] += len(metin)
                    break
                except (RuntimeError, requests.RequestException) as e:
                    hata = e
            else:
                log(f"Seslendirme hatası ({hata}); video altyazıyla çıkıyor.")
                return None
        s = _coz(dosya.read_bytes())
        bas = max(zaman, son + 0.15)
        i0 = int(bas * SR)
        if i0 >= len(out):
            log(f"Seslendirme: '{metin[:30]}' videoya sığmadı, atlandı.")
            continue
        s = s[: len(out) - i0]
        out[i0:i0 + len(s)] += s
        son = bas + len(s) / SR
        if bas - zaman > 0.6:
            log(f"Seslendirme: '{metin[:30]}' {bas - zaman:.1f} sn kaydı.")
    tepe = float(np.max(np.abs(out))) or 1.0
    return out * (0.85 / tepe)


# ---------------------------------------------------------------- bölüm metinleri (kısa tutulur)

def _cagri(soru):
    if soru.get("tur") == "isim":
        return "[excited] Aklına gelen ismi yorumlara yaz. En çok söylenen isim olur!"
    return "[excited] Fikrini yorumlara yaz. En çok söylenen fikir olur!"


def bolum1_metni(soru):
    return [
        (0.5, "[softly] Burası Yorumistan."),
        (3.9, "Boş bir vadi. Tek bir insan."),
        (7.9, "[whispers] Ve uyanıyor..."),
        (12.4, "Elinde hiçbir şey yok. Ne olacağına sen karar vereceksin."),
        (18.3, f"[curious] {soru['soru']}"),
        (29.2, _cagri(soru)),
    ]


def bolum_metni(bolum, onceki, soru):
    """Zamanlar eski 38 sn akışına göre yazılı; sehir.yeni_zaman ile 27,6 sn videoya taşınır."""
    import sehir
    ilk = onceki.get("fikirler") or []
    oy = f"{onceki.get('toplam', 0)} kişi fikrini yazdı."
    if ilk:
        oy += f" En çok {ilk[0][0]} dendi."
    if onceki.get("beraberlik") and ilk:
        oy += " Beraberlik çıktı, zar attık."
    if onceki.get("kader"):
        oy = "Yeterince fikir gelmedi. Zar atıldı."
    srb = onceki.get("serbest")
    ara = ([(18.5, f"[excited] {srb['satir']}")] if srb else
           [(18.5, " ".join(e for e in onceki["ek"] if "@" not in e))] if any("@" not in e for e in onceki.get("ek") or []) else [])
    parcalar = [
        (0.15, f"[dramatic] {onceki['kanca']}"),
        (3.2, oy),
        (8.2, onceki["sonuc"]),
    ] + ara + [
        (24.2, f"[curious] {soru['soru']}"),
        (33.2, "[excited] Kararı sen ver, fikrini yorumlara yaz!"),
    ]
    return [(sehir.yeni_zaman(z), m) for z, m in parcalar]



def hatirlatma_metni(durum):
    return [(0.4, f"[urgent] {durum.get('kurucu') or 'Kurucu'} hâlâ senin fikrini bekliyor. Yorumlara yaz!")]
