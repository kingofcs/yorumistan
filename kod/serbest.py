"""Serbest istek: hazır seçeneklerde olmayan izleyici fikirlerinden en iyisi "sürpriz olay" olarak bölüme girer.

Akış (her adım başarısız olursa bir sonrakine geçilir, bölüm asla gecikmez):
  1. Adaylar: oy sayılmayan ama fikir taşıyan yorumlar (selam, övgü, soru gibi sohbetler hariç).
  2. Kural süzgeci: küfür, reklam, yasak isimler (siyaset, ünlü, marka) elenir.
  3. Hakem (Gemini, ücretsiz katman): dünyanın durumu + veri/dunya_kurallari.json ile en iyi uygun fikri seçer,
     uymayanı en yakın dönem karşılığına çevirir. Etkiler kodda sınırlanır.
  4. Görsel: kütüphane (gorseller/nesne-*.png, veri/serbest/*.jpg) -> Nano Banana -> görsel kontrolü
     -> görselsiz kart. Bütün resimleri Nano Banana çizer.
  5. Kalıcılık: kurulan yapı ya da gelen hayvan durum.json > binalar listesine girer ve sonraki bölümlerde de
     sahnede durur (gorseller/nesne-<anahtar>.png, yoksa veri/serbest/nesne-<anahtar>.png çizilir).
     Zaten var olan bir şey ikinci kez seçilemez; bunu kod denetler.
Anahtar: GEMINI_API_KEY (GitHub Secrets). Yoksa sistem sessizce kapalı kalır.
"""
import base64
import io
import json
import os
import re
from datetime import datetime
from pathlib import Path

import requests

import oylar as oy

KOK = Path(__file__).resolve().parent.parent
GORSEL = KOK / "gorseller"
SERBEST_KLASOR = KOK / "veri" / "serbest"
KUTUPHANE = SERBEST_KLASOR / "kutuphane.json"
KURALLAR = KOK / "veri" / "dunya_kurallari.json"
API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
VERTEX_API = "https://aiplatform.googleapis.com/v1/publishers/google/models/{model}:generateContent"

SOHBET_NIYETLERI = {"selam", "gulme", "ovgu", "yz", "zaman", "nasil", "elestiri", "arkadas", "oy_bahsi"}
METIN_MODELLERI = ["gemini-flash-latest", "gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"]
GORSEL_MODELLERI = ["gemini-3.1-flash-image", "gemini-nano-banana-2.1", "gemini-2.5-flash-image"]
# Aynı şeyin başka adları -> hazır görselin adı (gorseller/nesne-<ad>.png)
ES_ANLAM = {"agil": "ahir", "keci-agili": "ahir", "koyun-agili": "ahir", "hayvan-barinagi": "ahir",
            "siginak": "barinak", "kopru": "kopru-ahsap", "ahsap-kopru": "kopru-ahsap", "tahta-kopru": "kopru-ahsap",
            "tas-kopru": "kopru-tas", "su-kuyusu": "kuyu", "bahce": "tarla", "bostan": "tarla", "demirhane": "demirci",
            "carsi": "pazar", "pazar-yeri": "pazar", "iskele": "liman", "kamp-atesi": "ates", "su-degirmeni": "degirmen",
            "surlar": "sur", "yagmur-suyu-kabi": "yagmur-kabi"}
HAZIR_YAPILAR = {"ates", "barinak", "cadir", "kurutma", "yagmur-kabi", "kuyu", "kulube", "tarla", "ahir", "degirmen",
                 "kopru-ahsap", "ev", "pazar", "demirci", "kopru-tas", "sur", "liman", "bayrak"}
ETKI_ALANLARI = {"yiyecek": 5, "su": 5, "odun": 5, "tas": 5, "saglik": 10, "mutluluk": 8}


def ayar(cfg):
    return cfg.get("serbest_istek") or {}


def acik_mi(cfg):
    var = os.environ.get("GEMINI_API_KEY") or (os.environ.get("CLOUDFLARE_API_TOKEN") and os.environ.get("CLOUDFLARE_ACCOUNT_ID"))
    return bool(ayar(cfg).get("acik")) and bool(var)


# ---------------------------------------------------------------- 1-2. adaylar ve kural süzgeci
def adaylari_topla(yorumlar, siniflar, niyet_bul, hesap_adlari=()):
    """Oy sayılmayan fikir yorumları; kişi başı son yorum. -> [{id, platform, yazar, metin, begeni}]"""
    kendi = {h.lower() for h in hesap_adlari}
    kisi = {}
    for y in sorted(yorumlar, key=lambda y: y.get("zaman") or ""):
        yazar = (y.get("yazar") or "").lower()
        metin = (y.get("metin") or "").strip()
        if not yazar or yazar in kendi or y.get("sahip"):
            continue
        s = siniflar.get(y.get("id")) or {}
        tur = s.get("tur")
        kelime = len(metin.split())
        # oy sayılan kısa yorumlar zaten seçeneğe girdi; uzun olanlarda ek fikir olabilir ("barınak ve bir ahır yapsın")
        if tur in ("fikir", "isim") and kelime < 5:
            continue
        if tur == "kufur" or kelime < 2 or len(metin) > 300:
            continue
        if niyet_bul(metin) in SOHBET_NIYETLERI:
            continue
        if not temiz_mi(metin):
            continue
        kisi[f"{y.get('platform')}:{yazar}"] = {"id": y.get("id"), "platform": y.get("platform"), "yazar": y.get("yazar"),
                                               "metin": metin, "begeni": y.get("begeni", 0)}
    return sorted(kisi.values(), key=lambda x: -(x.get("begeni") or 0))[:20]


def temiz_mi(metin):
    """Kural süzgeci: küfür, link/reklam, yasak listedeki kelimeler (siyaset, ünlü, marka)."""
    if oy.kufurlu(metin) or re.search(r"https?://|www\.|\.com\b|@\w+\.\w+", metin, re.I):
        return False
    try:
        yasak = {oy.sade(w) for w in json.load(open(KOK / "veri" / "isimler.json", encoding="utf-8")).get("yasak", [])}
    except (OSError, ValueError):
        yasak = set()
    sozler = set(oy.sade(metin).split())
    return not (sozler & yasak)


# ---------------------------------------------------------------- Cloudflare Workers AI (ücretsiz kota)
CF_METIN_MODELLERI = ["@cf/meta/llama-3.3-70b-instruct-fp8-fast", "@cf/meta/llama-3.1-70b-instruct", "@cf/meta/llama-3.1-8b-instruct"]


_CF_HESAP = None


def cf_kimlik():
    """Cloudflare hesap kimliği 32 haneli olmalı; secret'ta yanlış bir değer varsa anahtarla hesap listesinden bulunur."""
    global _CF_HESAP
    anahtar = (os.environ.get("CLOUDFLARE_API_TOKEN") or "").strip()
    hesap = (os.environ.get("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    if _CF_HESAP:
        return _CF_HESAP, anahtar
    if not re.fullmatch(r"[0-9a-f]{32}", hesap) and anahtar:
        try:
            r = requests.get("https://api.cloudflare.com/client/v4/accounts", headers={"Authorization": f"Bearer {anahtar}"},
                             timeout=30)
            liste = r.json().get("result") or []
            if liste:
                hesap = liste[0]["id"]
        except Exception:  # noqa: BLE001
            pass
    _CF_HESAP = hesap
    return hesap, anahtar


def cloudflare(model, govde, zaman_asimi=120):
    hesap, anahtar = cf_kimlik()
    if not hesap or not anahtar:
        raise RuntimeError("Cloudflare anahtarı yok")
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{hesap}/ai/run/{model}",
                      headers={"Authorization": f"Bearer {anahtar}"}, json=govde, timeout=zaman_asimi)
    if r.status_code >= 400:
        raise RuntimeError(f"Cloudflare {model} {r.status_code}: {r.text[:300]}")
    return r.json()["result"]


def json_ayikla(metin):
    if isinstance(metin, dict):
        return metin
    m = re.search(r"\{.*\}", metin or "", re.S)
    if not m:
        raise ValueError(f"JSON yok: {str(metin)[:200]}")
    return json.loads(m.group(0))


def cf_metin(cfg, istem):
    hata = None
    for model in ayar(cfg).get("cf_metin_modeli", CF_METIN_MODELLERI):
        try:
            sonuc = cloudflare(model, {"messages": [
                {"role": "system", "content": "Sadece geçerli JSON döndür. Açıklama yazma."},
                {"role": "user", "content": istem}], "max_tokens": 900, "temperature": 0.4})
            return json_ayikla(sonuc.get("response"))
        except Exception as e:  # noqa: BLE001
            hata = e
    raise RuntimeError(f"Cloudflare hakemi çalışmadı: {hata}")


def hakem_sor(cfg, istem):
    """Hakem sağlayıcısı: ayarlar > serbest_istek > hakem ('cloudflare' ya da 'gemini'); olmazsa öbürü."""
    sira = ["cloudflare", "gemini"] if ayar(cfg).get("hakem", "cloudflare") == "cloudflare" else ["gemini", "cloudflare"]
    hatalar = []
    for saglayici in sira:
        try:
            if saglayici == "cloudflare":
                return cf_metin(cfg, istem)
            if not os.environ.get("GEMINI_API_KEY"):
                continue
            govde = {"contents": [{"parts": [{"text": istem}]}],
                     "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4}}
            return json.loads(metin_cevabi(gemini(govde, ayar(cfg).get("metin_modeli", METIN_MODELLERI))))
        except Exception as e:  # noqa: BLE001
            hatalar.append(f"{saglayici}: {str(e)[:250]}")
    raise RuntimeError(" | ".join(hatalar) or "hakem yok")


# ---------------------------------------------------------------- 3. hakem
def gemini(govde, model, zaman_asimi=60):
    """model: tek ad ya da sırayla denenecek adlar listesi (model adı eskiyip kalkarsa bir sonrakine geçilir)."""
    hata = None
    anahtar = os.environ["GEMINI_API_KEY"].strip()
    for m in ([model] if isinstance(model, str) else model):
        # AI Studio (AIza...) ve Vertex express (AQ.) anahtarları farklı adreslerde çalışır; 401 ve 403'te öbürü denenir
        yollar = [(VERTEX_API, {"params": {"key": anahtar}}), (API, {"headers": {"x-goog-api-key": anahtar}}),
                  (API, {"headers": {"Authorization": f"Bearer {anahtar}"}})]
        if not anahtar.startswith("AQ."):
            yollar = yollar[1:2] + yollar[:1]
        for adres, ek in yollar:
            r = requests.post(adres.format(model=m), json=govde, timeout=zaman_asimi, **ek)
            if r.status_code not in (401, 403):
                break
            hata = f"Gemini {m} {r.status_code} ({adres.split('/')[2]} {list(ek.get('headers', ek.get('params', {})))[0]}): {r.text[:400]}"
            print("  deneme:", m, adres.split('/')[2], list(ek.get('headers', ek.get('params', {})))[0], r.status_code,
                  (r.json().get("error", {}).get("details") or [{}])[0].get("reason") if r.headers.get("content-type", "").startswith("application/json") else "")
        if r.status_code == 404 or (r.status_code == 400 and "model" in r.text.lower() and "not" in r.text.lower()):
            hata = f"Gemini {m} yok ({r.status_code})"
            continue
        if r.status_code in (401, 403):
            raise RuntimeError(hata)
        if r.status_code >= 400:
            raise RuntimeError(f"Gemini {m} {r.status_code}: {r.text[:300]}")
        return r.json()
    raise RuntimeError(hata or "Gemini modeli bulunamadı")


def metin_cevabi(cevap):
    parca = cevap["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parca)


def dunya_ozeti(d, secenekler):
    import motor
    tk = motor.takvim(d)
    return {
        "asama": d.get("asama"), "kurucu": d.get("kurucu"), "vadi": d.get("vadi"), "nufus": d.get("nufus"),
        "yil": tk.get("yil"), "mevsim": tk.get("mevsim"),
        "kaynaklar": {k: d.get(k) for k in ("yiyecek", "su", "odun", "tas", "saglik", "mutluluk")},
        "binalar": d.get("binalar", []), "dostlar": d.get("dostlar", []),
        "bu_bolumun_secenekleri": secenekler,
    }


HAKEM_ISTEMI = """Sen "Yorumistan" adlı yorumla oynanan hikâye oyununun hakemisin. Türkçe düşün, Türkçe yaz.
Dünyanın kuralları:
{kurallar}

Dünyanın şu anki durumu:
{durum}

İzleyicilerin hazır seçeneklerde olmayan fikirleri (numaralı, beğeni sayısıyla):
{adaylar}

Görev: Bu fikirlerden bölüme "sürpriz olay" olarak girebilecek EN İYİ tek fikri seç.
- "binalar" ya da "dostlar" listesinde zaten olan bir şeyi yeniden kurdurma.
- Hazır seçeneklerin aynısı olan fikirleri seçme (onlar zaten oylandı).
- Fikir dünyanın kurallarına ve aşamasına uymalı. Uymuyorsa ama yakın bir dönem karşılığı varsa ona çevir
  (ör. kamp aşamasında "araba" -> "kızak"); karşılık yoksa seçme.
- Kimse ölmez, kanlı şiddet, siyaset, din tartışması, gerçek kişi ve marka yok.
- Beğenisi çok olanı tercih et ama uygunluk önce gelir. Hiçbiri uymuyorsa secilen = null.

Sadece şu JSON'u döndür:
{{"secilen": <numara ya da null>,
  "baslik": "<2-3 kelime, ör. 'Küçük ahır'>",
  "sonuc": "<videoda okunacak tek cümle, en çok 90 harf, {kurucu} adıyla, ör. 'Hamza barınağın yanına küçük bir ahır kurdu.'>",
  "etki": {{"yiyecek": 0, "su": 0, "odun": 0, "tas": 0, "saglik": 0, "mutluluk": 0}},
  "etiketler": ["<görsel aramak için 1-3 Türkçe tek kelime, ör. 'ahir'>"],
  "sahne_tarifi": "<görsel çizmek için İngilizce kısa tarif, karakter ve nesne, ör. 'a small wooden barn with two goats next to a branch shelter'>",
  "kalici": "<'yapi' kurulup yerinde kalan bir şeyse, 'hayvan' vadide kalan bir hayvansa, 'yok' gelip geçen bir olay ya da elde taşınan eşyaysa>",
  "anahtar": "<kalan şeyin kısa adı, küçük harf, Türkçe karaktersiz, kelimeler tire ile, ör. 'ahir', 'gozcu-kulesi'; kalıcı değilse boş>",
  "nesne_tarifi": "<kalan şeyin tek başına İngilizce kısa tarifi, insan ve manzara olmadan, ör. 'a small wooden goat barn'; kalıcı değilse boş>",
  "cevrildi": "<fikir değiştirildiyse kısa açıklama, yoksa boş>",
  "neden": "<kısa gerekçe>"}}"""


def hakem(d, cfg, adaylar, secenekler):
    try:
        kurallar = KURALLAR.read_text(encoding="utf-8")
    except OSError:
        kurallar = "{}"
    liste = "\n".join(f"{i + 1}. ({a.get('begeni') or 0} beğeni) {a['metin']}" for i, a in enumerate(adaylar))
    istem = HAKEM_ISTEMI.format(kurallar=kurallar, durum=json.dumps(dunya_ozeti(d, secenekler), ensure_ascii=False),
                                adaylar=liste, kurucu=d.get("kurucu") or "kurucu")
    cevap = hakem_sor(cfg, istem)
    no = cevap.get("secilen")
    if isinstance(no, str) and no.strip().isdigit():
        no = int(no)
    if not isinstance(no, int) or not 1 <= no <= len(adaylar):
        return None
    sonuc = (cevap.get("sonuc") or "").strip()
    baslik = (cevap.get("baslik") or "").strip()[:30]
    if not sonuc or not baslik or not temiz_mi(sonuc + " " + baslik):
        return None
    etki = {}
    for k, sinir in ETKI_ALANLARI.items():           # yapay zekâ ne derse desin oyun dengesi bozulmaz
        try:
            v = int(round(float((cevap.get("etki") or {}).get(k, 0))))
        except (TypeError, ValueError):
            v = 0
        if v:
            etki[k] = max(-sinir, min(sinir, v))
    etiketler = [oy.sade(str(e)).replace(" ", "-") for e in (cevap.get("etiketler") or []) if e][:3]
    kalici = oy.sade(str(cevap.get("kalici") or "yok")).strip()
    anahtar = anahtar_yap(cevap.get("anahtar") or (etiketler[0] if etiketler else baslik))
    if anahtar in HAZIR_YAPILAR:                     # hakem "yok" dese de bilinen bir yapı kalıcıdır
        kalici = "yapi"
    if kalici not in ("yapi", "hayvan") or not anahtar:
        kalici, anahtar = "yok", ""
    return {"aday": adaylar[no - 1], "baslik": baslik, "sonuc": sonuc[:110], "etki": etki,
            "etiketler": etiketler, "kalici": kalici, "anahtar": anahtar,
            "nesne_tarifi": str(cevap.get("nesne_tarifi") or cevap.get("sahne_tarifi") or baslik)[:200],
            "sahne_tarifi": (cevap.get("sahne_tarifi") or baslik)[:300],
            "cevrildi": (cevap.get("cevrildi") or "")[:120], "neden": (cevap.get("neden") or "")[:200]}


def anahtar_yap(ad):
    """'Küçük Ağıl' -> 'ahir', 'Gözcü kulesi' -> 'gozcu-kulesi' (dosya adı olarak güvenli)."""
    a = "-".join(re.findall(r"[a-z0-9]+", oy.sade(str(ad or ""))))
    a = re.sub(r"^((kucuk|buyuk|basit|yeni|ufak|bir)-)+", "", a)[:32].strip("-")
    return ES_ANLAM.get(a, a)


def zaten_var(d, olay):
    """Kalıcı bir şey daha önce kurulduysa ya da geldiyse True. Son söz hakemde değil, kodda."""
    if olay["kalici"] == "yok":
        return False
    return olay["anahtar"] in {anahtar_yap(x) for x in d.get("binalar", []) + d.get("dostlar", [])}


def sec(d, cfg, adaylar, secenekler, log):
    """Hakemin seçtiği fikir vadide zaten varsa o yorumu çıkarıp yeniden sorar (en çok 3 kez)."""
    kalan = list(adaylar)
    for _ in range(3):
        if not kalan:
            return None
        olay = hakem(d, cfg, kalan, secenekler)
        if not olay or not zaten_var(d, olay):
            return olay
        log(f"Serbest istek: {olay['anahtar']} zaten var, sıradaki fikre bakılıyor.")
        kalan = [a for a in kalan if a is not olay["aday"]]
    return None


# ---------------------------------------------------------------- 4. görsel
def kutuphane():
    try:
        return json.loads(KUTUPHANE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def kutuphanede_ara(etiketler):
    """Önce daha önce çizilenler (veri/serbest), sonra hazır nesne görselleri (gorseller/nesne-<etiket>.png)."""
    kut = kutuphane()
    for e in etiketler:
        if e in kut and (SERBEST_KLASOR / kut[e]).exists():
            return {"yol": str(SERBEST_KLASOR / kut[e]), "tur": "sahne", "kaynak": "kutuphane"}
    for e in etiketler:
        for aday in (GORSEL / f"nesne-{e}.png", GORSEL / f"sahne-{e}.jpg"):
            if aday.exists():
                return {"yol": str(aday), "tur": "nesne" if aday.suffix == ".png" else "sahne", "kaynak": "hazir"}
    return None


STIL = ("Hand-drawn storybook illustration, ink outlines with soft watercolor, warm natural light, "
        "vertical 9:16 composition, no text, no letters, no watermark, no logos.")


def _resim_parcasi(yol, en=768):
    from PIL import Image
    g = Image.open(yol).convert("RGBA")
    zemin = Image.new("RGBA", g.size, "white")      # şeffaf zemin siyaha dönmesin
    g = Image.alpha_composite(zemin, g).convert("RGB")
    g.thumbnail((en, en))
    b = io.BytesIO()
    g.save(b, "JPEG", quality=85)
    return {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}}


def nano_banana(cfg, tarif, d):
    """Referans olarak karakter portresi ve o anki arka plan verilir: karakter ve çizim stili değişmesin."""
    parcalar = [{"text": f"{tarif}. {STIL} Keep the same art style as the reference images. "
                         f"If a man appears, he must look exactly like the man in the first reference image."}]
    for yol in (GORSEL / "kurucu-portre.png", GORSEL / f"arka-{min(6, max(1, d.get('asama', 1)))}-gun.jpg"):
        if yol.exists():
            parcalar.append(_resim_parcasi(yol))
    return nano_iste(cfg, parcalar, "9:16")


def nano_iste(cfg, parcalar, oran):
    govde = {"contents": [{"parts": parcalar}],
             "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": oran}}}
    cevap = gemini(govde, ayar(cfg).get("gorsel_modeli", GORSEL_MODELLERI), zaman_asimi=120)
    for p in cevap["candidates"][0]["content"]["parts"]:
        veri = p.get("inline_data") or p.get("inlineData")
        if veri:
            return base64.b64decode(veri["data"])
    raise RuntimeError("Nano Banana görsel döndürmedi")


def nano_nesne(cfg, tarif):
    """Sahnede duracak tek nesne: hazır yapı görselleri stil referansı olarak verilir, zemin beyaz istenir."""
    parcalar = [{"text": f"Draw only this object: {tarif}. {NESNE_STIL}. Use exactly the same drawing style, line and "
                         f"colors as the reference images, but do not copy the objects in them."}]
    for ad in ("ev", "ahir"):
        yol = GORSEL / f"nesne-{ad}.png"
        if yol.exists():
            parcalar.append(_resim_parcasi(yol))
    return nano_iste(cfg, parcalar, "1:1")


def gorsel_uygun_mu(cfg, veri):
    """İkinci göz: yazı, uygunsuz içerik ya da bozuk çizim varsa reddet. Kontrol yapılamazsa görsel kabul edilir."""
    for kontrol in (_gemini_kontrol, _cf_kontrol):
        try:
            return kontrol(cfg, veri)
        except Exception:  # noqa: BLE001
            continue
    return True


SORU_KONTROL = ("Bu görsel çocuklar da izleyen bir hikâye videosunda kullanılacak. Görselde okunabilir yazı/harf, "
                "kan, çıplaklık, logo ya da bozuk insan uzuvları var mı? Sadece JSON döndür: {\"uygun\": true/false}")


def _cf_kontrol(cfg, veri):
    from PIL import Image
    g = Image.open(io.BytesIO(veri)).convert("RGB")
    g.thumbnail((512, 512))
    b = io.BytesIO()
    g.save(b, "JPEG", quality=80)
    model = "@cf/meta/llama-3.2-11b-vision-instruct"
    try:
        cloudflare(model, {"prompt": "agree"})          # model lisansı bir kez onaylanır
    except Exception:  # noqa: BLE001
        pass
    sonuc = cloudflare(model, {"messages": [{"role": "user", "content": SORU_KONTROL}], "image": list(b.getvalue()),
                               "max_tokens": 60})
    return bool(json_ayikla(sonuc.get("response")).get("uygun"))


def _gemini_kontrol(cfg, veri):
    if not os.environ.get("GEMINI_API_KEY"):
        raise RuntimeError("Gemini yok")
    govde = {"contents": [{"parts": [
        {"text": "Bu görsel çocuklar da izleyen bir hikâye videosunda kullanılacak. Görselde okunabilir yazı/harf, "
                 "kan, çıplaklık, logo ya da bozuk insan uzuvları var mı? Sadece JSON döndür: {\"uygun\": true/false, \"neden\": \"...\"}"},
        {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(veri).decode()}}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0}}
    return bool(json.loads(metin_cevabi(gemini(govde, ayar(cfg).get("metin_modeli", METIN_MODELLERI)))).get("uygun"))


def jpg_yap(veri):
    from PIL import Image
    g = Image.open(io.BytesIO(veri)).convert("RGB")
    o = 1920 / g.height
    g = g.resize((int(g.width * o), 1920), Image.LANCZOS)
    b = io.BytesIO()
    g.save(b, "JPEG", quality=86)
    return b.getvalue()


def gorsel_bul(d, cfg, olay, log):
    var = kutuphanede_ara(olay["etiketler"])
    if var:
        log(f"Serbest istek görseli kütüphanede: {Path(var['yol']).name}")
        return var
    sayac = d.setdefault("serbest", {}).setdefault("cizim", {})
    bugun = datetime.now().strftime("%Y-%m-%d")
    for gun in [g for g in sayac if g != bugun]:
        sayac.pop(gun)
    if sayac.get(bugun, 0) >= ayar(cfg).get("gunluk_cizim", 5):
        log("Serbest istek: günlük çizim tavanı doldu, görselsiz kart.")
        return None
    # bütün resimleri Nano Banana çizer; olmazsa kart görselsiz çıkar
    denemeler = [("nano_banana", lambda: nano_banana(cfg, olay["sahne_tarifi"], d))] * 2 if os.environ.get("GEMINI_API_KEY") else []
    for ad, ciz in denemeler:
        try:
            sayac[bugun] = sayac.get(bugun, 0) + 1
            veri = jpg_yap(ciz())
            if not gorsel_uygun_mu(cfg, veri):
                log(f"Serbest istek: {ad} görseli kontrolden geçmedi.")
                continue
            SERBEST_KLASOR.mkdir(parents=True, exist_ok=True)
            ad_dosya = f"{olay['etiketler'][0] if olay['etiketler'] else 'olay'}-{datetime.now():%Y%m%d%H%M}.jpg"
            (SERBEST_KLASOR / ad_dosya).write_bytes(veri)
            kut = kutuphane()
            for e in olay["etiketler"]:
                kut.setdefault(e, ad_dosya)
            KUTUPHANE.write_text(json.dumps(kut, ensure_ascii=False, indent=1), encoding="utf-8")
            log(f"Serbest istek görseli çizildi ({ad}): {ad_dosya}")
            return {"yol": str(SERBEST_KLASOR / ad_dosya), "tur": "sahne", "kaynak": ad}
        except Exception as e:  # noqa: BLE001
            log(f"Serbest istek görseli ({ad}) olmadı: {e}")
    return None


# ---------------------------------------------------------------- 5. kalıcılık
NESNE_STIL = ("Hand-drawn storybook illustration, brown ink outlines with warm watercolor, three-quarter view from "
              "slightly above, one single isolated object centered on a plain pure white background, whole object "
              "visible with white margin, no scenery, no people, no text, no frame")
NESNE_GUNLUK = 4                 # günde en çok kaç nesne çizimi denenir (Nano Banana)


def nesne_yolu(anahtar):
    for yol in (GORSEL / f"nesne-{anahtar}.png", SERBEST_KLASOR / f"nesne-{anahtar}.png"):
        if yol.exists():
            return yol
    return None


def nesne_sorunu(img):
    """Kesilen nesne sahneye konabilir mi? Sorun varsa nedeni, yoksa None."""
    import numpy as np
    if min(img.size) < 200:
        return "nesne çok küçük"
    if not 0.25 < img.width / img.height < 4:
        return "en boy oranı uygun değil"
    a = np.asarray(img)
    dolu = a[..., 3] > 128
    if not 0.2 < dolu.mean() < 0.97:              # 0.97 üstü: zemin kesilememiş, dikdörtgen kalmış
        return "zemin temizlenemedi"
    if a[..., :3][dolu].std() < 12:
        return "resim boş görünüyor"
    return None


def nesne_ciz(d, cfg, anahtar, tarif, log):
    """Yapının sahnede duracak, zemini şeffaf görselini hazırlar. -> dosya yolu ya da None (sonra yeniden denenir)."""
    var = nesne_yolu(anahtar)
    if var:
        return var
    from PIL import Image
    import kesici
    bugun = datetime.now().strftime("%Y-%m-%d")
    sayac = d.setdefault("serbest", {}).get("nesne_cizim") or {}
    sayac = {bugun: sayac.get(bugun, 0)}
    d["serbest"]["nesne_cizim"] = sayac
    for _ in range(2):
        if sayac[bugun] >= NESNE_GUNLUK:
            log("Serbest istek: günlük nesne çizimi doldu, sonraki bölümde yeniden denenecek.")
            return None
        sayac[bugun] += 1
        try:
            ham = nano_nesne(cfg, tarif)
            img = kesici.kes(Image.open(io.BytesIO(ham)))
            sorun = nesne_sorunu(img) or (None if gorsel_uygun_mu(cfg, ham) else "görsel kontrolünden geçmedi")
            if sorun:
                log(f"Serbest istek: {anahtar} nesnesi elendi: {sorun}")
                continue
            img.thumbnail((900, 900))
            SERBEST_KLASOR.mkdir(parents=True, exist_ok=True)
            yol = SERBEST_KLASOR / f"nesne-{anahtar}.png"
            img.save(yol, optimize=True)
            log(f"Serbest istek: sahne nesnesi çizildi: {yol.name}")
            return yol
        except Exception as e:  # noqa: BLE001
            log(f"Serbest istek: {anahtar} nesnesi çizilemedi: {e}")
    return None


def kalici_yap(d, cfg, olay, log):
    """Kurulan yapıyı ya da gelen hayvanı dünyaya ekler: sonraki bölümlerde de sahnede kalır."""
    if olay["kalici"] == "yok":
        return
    if olay["anahtar"] == "kopek":                # oyunun kendi köpeği var
        d.setdefault("dostlar", []).append("Köpek")
        return
    d.setdefault("binalar", []).append(olay["anahtar"])
    d.setdefault("serbest", {}).setdefault("yapilar", {})[olay["anahtar"]] = {
        "baslik": olay["baslik"], "tarif": olay["nesne_tarifi"], "tur": olay["kalici"]}
    nesne_ciz(d, cfg, olay["anahtar"], olay["nesne_tarifi"], log)


def eksik_nesneleri_ciz(d, cfg, log):
    """Daha önce çizilemeyen bir yapının görselini yeniden dener (bölüm başına en çok bir yapı)."""
    for anahtar, y in ((d.get("serbest") or {}).get("yapilar") or {}).items():
        if anahtar in d.get("binalar", []) and not nesne_yolu(anahtar):
            nesne_ciz(d, cfg, anahtar, y["tarif"], log)
            return


# ---------------------------------------------------------------- hepsi bir arada
def isle(d, cfg, a, log):
    """Bölüm kararından sonra çağrılır. -> olay sözlüğü ya da None. Hata olursa None (bölüm yine çıkar)."""
    if not acik_mi(cfg):
        return None
    try:
        eksik_nesneleri_ciz(d, cfg, log)
    except Exception as e:  # noqa: BLE001
        log(f"Serbest istek: eksik nesne çizilemedi: {e}")
    adaylar = a.get("serbest_adaylar") or []
    if not adaylar:
        return None
    secenekler = a["soru"].get("secenekler", []) if a["soru"].get("tur") != "isim" else []
    try:
        olay = sec(d, cfg, adaylar, secenekler, log)
    except Exception as e:  # noqa: BLE001
        log(f"Serbest istek hakemi çalışmadı: {e}")
        return None
    if not olay:
        log("Serbest istek: uygun fikir yok.")
        return None
    olay["gorsel"] = gorsel_bul(d, cfg, olay, log)
    for k, v in olay["etki"].items():
        d[k] = max(0, (d.get(k) or 0) + v)
        if k in ("saglik", "mutluluk"):
            d[k] = min(100, d[k])
    kalici_yap(d, cfg, olay, log)
    ad = oy.gorunen_ad(olay["aday"]["yazar"])
    olay["sahibi"] = ad
    olay["satir"] = "Sürpriz! " + olay["sonuc"]
    d.setdefault("serbest", {}).setdefault("gecmis", []).append(
        {"bolum": a["bolum"], "baslik": olay["baslik"], "sahibi": ad, "metin": olay["aday"]["metin"][:120],
         "gorsel": Path(olay["gorsel"]["yol"]).name if olay.get("gorsel") else None})
    log(f"Serbest istek seçildi: {olay['baslik']} ({olay['aday']['metin'][:60]}) — {olay['neden']}")
    return olay
