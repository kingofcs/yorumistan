"""Yorumistan saatlik çalıştırıcı. GitHub Actions her saat bunu çalıştırır.

  python kod/calistir.py             -> deneme: hiçbir şey paylaşmaz, ne yapacağını yazar
  CANLI=1 python kod/calistir.py     -> gerçek çalışma (GitHub Actions bunu kullanır)
  python kod/calistir.py --kontrol   -> anahtarları ve hesapları sadece okuyarak sınar
  python kod/calistir.py --ornek     -> Bölüm 1'i sadece bilgisayarda üretir (ornek/ klasörüne)
"""
import os
import re
import sys
import traceback
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fikirler  # noqa: E402
import kalite  # noqa: E402
import motor  # noqa: E402
import oylar as oy  # noqa: E402
import sehir  # noqa: E402
import seslendirme  # noqa: E402

KOK = motor.KOK
CIKTI = KOK / "cikti"
CANLI = os.environ.get("CANLI") == "1"

CEVAPLAR_FIKIR = [
    "\"{fikir}\" dedin, not ettim. Şu an en çok söylenen: {lider}.",
    "Fikrin sayıldı: {fikir}. Bakalım Yorumistan ne diyecek.",
    "Not edildi! \"{fikir}\" diyenler şu an {sira}. sırada.",
    "Yorumistan seni duydu: {fikir}.",
    "{fikir}, güzel fikir. Sayıldı!",
]
CEVAPLAR_ISIM = [
    "{isim} önerin sayıldı!",
    "{isim} not edildi. Şu an en çok söylenen isim: {lider}.",
    "Güzel isim: {isim}. Bakalım kaç kişi aynı şeyi diyecek.",
]
# İsim önerisi sayılamadığında (ünlü, siyasi, lakap ya da kullanıcı adı): reddetmeden, şakayla oyuna davet
CEVAPLAR_ISIM_RED = [
    "Bu isim kurucumuza biraz fazla iddialı geldi 😄 Daha sade bir isim yazar mısın? Mesela Kerem, Arda ya da Tolga.",
    "Haha, bu ismi ancak bir kral taşır 😄 Kurucumuz boş bir vadide uyanan sıradan biri; ona hangi sade isim yakışır?",
    "Güzel deneme 😄 Kurucumuz için gerçek, sade bir isim arıyoruz. Senin favorin hangisi?",
    "Kurucumuz bu isimle biraz utanabilir 😄 Sade bir isim yazarsan hemen oylamaya sayalım.",
]
CEVAPLAR_ISIM_RED_GENEL = [   # vadi, ülke gibi isimlerde
    "Güzel deneme 😄 Aklına gelen başka bir isim yazarsan hemen oylamaya sayalım.",
    "Bunu biraz değiştirelim mi? 😄 Başka bir isim yaz, en çok yazılan isim olacak.",
]
CEVAPLAR_ISIM_DISI = [
    "Teşekkürler! Peki sence adı ne olsun? Önerdiğin ismi yazarsan hemen sayalım.",
    "Kararı sen ver: adı ne olsun? Bir isim yaz, oyuna sayalım.",
    "Hâlâ isimsiz! Aklına gelen ilk ismi yaz, belki seninki kazanır.",
]
CEVAPLAR_DISI = [
    "Teşekkürler! Sence {kurucu} şimdi ne yapmalı? Fikrini yaz, sayalım.",
    "Kararı sen ver: {kurucu} ne yapsın, yorumuna yaz.",
]
CEVAPLAR_IMKANSIZ = [
    "Yorumistan'da henüz böyle bir şey yok. {kurucu} elindekilerle ne yapabilir sence?",
    "Keşke! Ama vadide bu yok. Başka ne yapabilir sence?",
]
CTA_YOL = "Fikrini yorumlara yaz. En çok söylenen fikir olur."
CTA_ISIM = "Önerdiğin ismi yorumlara yaz. En çok söylenen isim olur."
PLATFORMLAR = ("youtube", "tiktok", "instagram")


def log(*a):
    print(datetime.now().strftime("%H:%M"), *a, flush=True)


def simdi():
    return datetime.now(ZoneInfo("Europe/Istanbul"))


def zaman(s):
    return datetime.fromisoformat(s)


# ------------------------------------------------------------------ yayın

def cta(soru):
    return CTA_ISIM if soru.get("tur") == "isim" else CTA_YOL


def site_satiri(cfg, tam_adres=False):
    """Açıklamalara tarih sayfası hatırlatması. Shorts ve Reels'te bağlantıya tıklanamadığı için
    "profildeki bağlantı" denir; uzun YouTube videosunda (derleme) adresin kendisi yazılır."""
    t = cfg.get("tarih_sayfasi", {})
    if not t.get("adres") or not t.get("aciklamada_goster", True):
        return []
    if tam_adres:
        return [f"Canlı oylar ve dünyanın tarihi: {t['adres']}"]
    return ["Canlı oylar ve dünyanın tarihi: profildeki bağlantıda."]


def aciklama(d, bolum, soru):
    cfg = motor.ayarlar()
    satirlar = [f"Yorumistan · Bölüm {bolum}: {soru['baslik']}", "", soru["soru"], "", cta(soru),
                "Bölüm 1'den başlamak için profile bak.", *site_satiri(cfg), "", " ".join(cfg["hashtagler"])]
    return "\n".join(satirlar)


def yayinla(d, cfg, video, kapak, story, bolum, soru, tur="bolum"):
    """Videoyu bir sonraki yayın saatine açık platformlara (Zernio üzerinden) planlar. Deneme modunda sadece yazar."""
    dolu = [d["aktif"]["yayin"]] if d.get("aktif") else []
    an = motor.sonraki_yayin(cfg, simdi(), dolu)
    metin = aciklama(d, bolum, soru) if tur == "bolum" else (
        f"Yorumistan · Bölüm {bolum} kararı hâlâ sende!\n\n{soru['soru']}\n\n{cta(soru)}\n"
        + "".join(x + "\n" for x in site_satiri(cfg)) + " ".join(cfg["hashtagler"]))
    kayit = {"yayin": an.isoformat(), "zernio": None, "video_url": None}
    if not CANLI:
        log(f"[deneme] {tur} {bolum} -> {an:%d.%m %H:%M} planlanırdı. Video: {video}")
        return kayit
    from zernio import Zernio
    z = Zernio()
    hesaplar = acik_hesaplar(cfg)
    p = cfg["platformlar"]
    video_url = z.yukle(video)
    story_url = None
    if story and hesaplar.get("instagram") and p["instagram"].get("story"):
        story_url = z.yukle(story, "image/jpeg")
    yt = None
    if hesaplar.get("youtube"):
        etiket = f"Bölüm {bolum}" + (" (hatırlatma)" if tur == "hatirlatma" else "")
        yt = {"baslik": f"Yorumistan {etiket}: {soru['soru']} #shorts",
              "kategori": p["youtube"].get("kategori", "20"),
              "etiketler": ["yorumistan", "oyun", "şehir kurma", "sen karar ver"]}
    kapak_url = z.yukle(kapak, "image/jpeg") if kapak else None
    ilk_yorum = f"{soru['soru']} {cta(soru)}"
    zaman_utc = an.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    g = z.planla(metin, video_url, zaman_utc, hesaplar, anahtar=f"yorumistan-v2-{tur}-{bolum}-{zaman_utc[:16]}", youtube=yt,
                 ilk_yorum=ilk_yorum, kapak_url=kapak_url)
    kayit["ilk_yorum"] = True
    if story_url:
        try:
            h = z.hikaye(story_url, zaman_utc, hesaplar["instagram"], anahtar=f"yorumistan-v2-story-{bolum}-{zaman_utc[:16]}")
            # bölüm geri alınırsa story de silinebilsin diye numarası saklanır
            kayit["story_zernio"] = ((h or {}).get("post") or h or {}).get("id") or (h or {}).get("_id")
        except RuntimeError as e:
            log("Instagram story planlanamadı (bölüm yine yayında):", e)
    kayit["zernio"] = (g.get("post") or g).get("id") or g.get("_id")
    kayit["video_url"] = video_url
    log(f"{tur} {bolum} planlandı: {an:%d.%m %H:%M}", kayit)
    return kayit


def acik_hesaplar(cfg):
    """Açık platformların Zernio hesap kimlikleri. Doldurulmamış kimlik varsa durur."""
    p = cfg["platformlar"]
    hesaplar = {k: p[k]["zernio_hesap_id"] for k in PLATFORMLAR if p.get(k, {}).get("acik")}
    if not hesaplar:
        raise RuntimeError("ayarlar.json içinde açık platform yok.")
    eksik = [k for k, h in hesaplar.items() if not h or h.startswith("BURAYA")]
    if eksik:
        raise RuntimeError(f"ayarlar.json içindeki Zernio hesap kimlikleri doldurulmamış: {', '.join(eksik)}")
    return hesaplar


def uret_ve_planla(d, cfg, bolum, onceki, soru, esik):
    sehir.araclari_hazirla()
    CIKTI.mkdir(exist_ok=True)
    video = CIKTI / f"bolum-{bolum:03d}.mp4"
    kapak = CIKTI / f"bolum-{bolum:03d}-kapak.jpg"
    story = CIKTI / f"bolum-{bolum:03d}-story.jpg"
    if bolum == 1:
        ses = seslendirme.anlatim(seslendirme.bolum1_metni(soru), 36.0, d, cfg, log)
        sehir.bolum1_videosu(d, soru, esik, video, kapak=kapak, anlatim=ses)
    else:
        ses = seslendirme.anlatim(seslendirme.bolum_metni(bolum, onceki, soru), sehir.BOLUM_SURE, d, cfg, log)
        sehir.bolum_videosu(d, bolum, onceki, soru, esik, video, kapak=kapak, anlatim=ses)
    sehir.story_gorseli(kapak, bolum, story)
    sorunlar = kalite.kontrol(video)
    if sorunlar:
        raise RuntimeError(f"Bölüm {bolum} kalite kontrolünden geçmedi: {sorunlar}")
    kayit = yayinla(d, cfg, video, kapak, story, bolum, soru)
    kayit.update({"bolum": bolum, "soru": soru, "esik": esik, "oylar": [0] * len(soru["secenekler"]),
                  "isimler": {}, "siniflar": {}, "oy_veren": 0, "islenen": [], "sabit_yorum": bool(kayit.get("ilk_yorum")),
                  "hatirlatma": None})
    d.setdefault("arsiv", []).append({"bolum": bolum, "baslik": soru["baslik"], "yayin": kayit["yayin"],
                                      "video_url": kayit.get("video_url"), "dosya": str(video.relative_to(KOK))})
    return kayit


# ------------------------------------------------------------------ yorumlar

def yorumlari_topla(a, cfg):
    if not CANLI:
        return []
    from zernio import Zernio, yorum_ve_cevaplari
    z, hepsi = Zernio(), []
    hesaplar = acik_hesaplar(cfg)
    denenen, hatalar = 0, []
    for kayit in [a] + ([a["hatirlatma"]] if a.get("hatirlatma") else []):
        if kayit.get("zernio"):
            for plat, hid in hesaplar.items():
                denenen += 1
                try:
                    hamlar = z.yorumlar(kayit["zernio"], hid)
                except RuntimeError as e:
                    # Tek bir platformun hatası (ör. YouTube 403) bütün oyunu durdurmasın:
                    # o platform bu saat atlanır, diğerlerinin oyları sayılmaya devam eder.
                    log(f"UYARI: {plat} yorumları okunamadı, bu saat atlandı: {str(e)[:200]}")
                    hatalar.append(e)
                    continue
                for ham in hamlar:
                    for y in yorum_ve_cevaplari(ham, plat):   # yorumun altındaki cevaplar da oy sayılır
                        if not y["sahip"]:  # kanalın kendi yazdığı soru ve cevaplar sayılmaz
                            hepsi.append(y)
    if denenen and len(hatalar) == denenen:
        raise hatalar[0]  # hiçbir platform okunamadıysa eskisi gibi hata ver
    return hepsi


def lider(a):
    if a["soru"].get("tur") == "isim":
        return max(a["isimler"].items(), key=lambda x: x[1])[0] if a.get("isimler") else "henüz yok"
    if not any(a["oylar"]):
        return "henüz yok"
    return oy.kucuk(a["soru"]["secenekler"][max(range(len(a["oylar"])), key=lambda i: a["oylar"][i])])


def oylama_acik_mi(a, cfg, an):
    """Eşik dolunca karar hemen verilmez: bölüm zaten bir sonraki yayın saatinde çıkacağı için oylama,
    o saatten 'oylama_kapanis_dakika' öncesine kadar açık kalır (ayarlar: 60 dk; 20:00 için 19:00).
    Böylece eşikten sonra gelen oylar da sayılır ve eşitlikler azalır."""
    dakika = int(cfg.get("oylama_kapanis_dakika", 90))
    if dakika <= 0:
        return False
    yayin = motor.sonraki_yayin(cfg, an)
    kapanis = yayin - timedelta(minutes=dakika)
    a["oylama_kapanis"] = kapanis.isoformat()
    if an < kapanis:
        if not a.get("esik_doldu"):
            a["esik_doldu"] = an.isoformat()
        log(f"Eşik doldu; oylama {kapanis:%d.%m} {kapanis:%H:%M} kapanıyor, bölüm {yayin:%d.%m} {saat_ekli(f'{yayin:%H:%M}')} çıkacak.")
        return True
    return False


# Oyunu zaten kullanmış birinin sohbet yorumuna (ör. "benle beraber 3 kişi aynı ismi verdi")
CEVAPLAR_OY_VAR = [
    "Teşekkürler! Oyun {oy} olarak sayılı 👍 {durum}",
    "Oyunu aldık: {oy} ✅ {durum} Arkadaşlarını da çağır, sonucu siz belirleyin!",
    "Not ettik, oyun {oy} olarak duruyor 👍 {durum}",
]


def oy_durumu(a, secim):
    """Kişinin oy verdiği seçeneğin yeri: 'Adnan şu an 3 oyla önde!' / '... 2 oyla, öndeki Ayhan 3 oyda.'"""
    if a["soru"].get("tur") == "isim":
        sayilar = dict(a.get("isimler") or {})
    else:
        sayilar = {oy.kucuk(e): n for e, n in zip(a["soru"].get("secenekler", []), a.get("oylar") or [])}
    n = sayilar.get(secim, 0)
    if not sayilar or not n:
        return f"Şu an önde: {lider_sayili(a)}."
    en_cok = max(sayilar.values())
    onde = [k for k, v in sayilar.items() if v == en_cok]
    if n == en_cok and len(onde) == 1:
        return f"{secim} şu an {n} oyla önde!"
    if n == en_cok:
        digerleri = ", ".join(k for k in onde if k != secim)
        return f"{secim} şu an {n} oyla {digerleri} ile berabere önde; tek bir oy sonucu değiştirir!"
    return f"{secim} şu an {n} oyda, öndeki {onde[0]} {en_cok} oyda. Arkadaşlarını çağır, fark kapanabilir!"


def lider_sayili(a):
    """Önde olan seçenek ve oy sayısı: 'Adnan (3 oy)'."""
    if a["soru"].get("tur") == "isim":
        sayilar = a.get("isimler") or {}
        if not sayilar:
            return "henüz kimse"
        ad, n = max(sayilar.items(), key=lambda x: x[1])
        return f"{ad} ({n} oy)"
    oylar = a.get("oylar") or []
    if not oylar or not max(oylar):
        return "henüz kimse"
    i = max(range(len(oylar)), key=lambda k: oylar[k])
    return f"{oy.kucuk(a['soru']['secenekler'][i])} ({oylar[i]} oy)"


# ---- oy olmayan yorumlarda niyet: övgü, soru, zaman, gülme, eleştiri, selam, arkadaş etiketi
NIYET_SOZLERI = {
    "arkadas": [],   # sadece @etiket
    "oy_bahsi": ["oy verdim", "oy verdik", "oyumu", "oyum", "ismi verdi", "ismi verdik", "ayni ismi", "ayni isim",
                 "yazdim", "yazdik", "sayilmadi", "saymadi", "neden sayil", "ben de dedim", "bende dedim"],
    "yz": ["yapay zeka", "yapay zekayla", "ai ile", "ai mi", "yapay mi", "bot mu", "botmu", "otomatik mi"],
    "zaman": ["ne zaman", "sonraki bolum", "yeni bolum", "devami", "devam ne zaman", "kacta", "saat kac", "bekliyoruz",
              "bekliyorum", "sabirsiz", "gelsin artik", "hani"],
    "nasil": ["nasil", "anlamadim", "ne yapiyoruz", "ne yapcaz", "ne yapacagiz", "kurallar", "nasil oynan",
              "nasil oy", "ne demek", "olay ne", "mantik"],
    "elestiri": ["sacma", "kotu", "bos", "sikici", "berbat", "anlamsiz", "begenmedim"],
    "selam": ["selam", "merhaba", "slm", "mrb", "sa ", "selamun", "hey"],
    "gulme": ["haha", "hehe", "jsjs", "sjsj", "ksks", "lol", "xd", "😂", "🤣", "😅", "😆"],
    "ovgu": ["harika", "super", "guzel", "efsane", "muthis", "bayildim", "tebrik", "basarili", "emegine",
             "eline saglik", "cok iyi", "iyi fikir", "helal", "bravo", "takipte", "takip ettim", "begendim",
             "❤", "😍", "👏", "🔥", "🙌", "💯", "👍"],
}

NIYET_CEVAPLARI = {
    "oy_bahsi": ["Bu yorumunda bir {oneri} bulamadık 🙏 Hangi {oneri}i önerdiğini yazarsan hemen sayalım. Şu an önde: {lider}.",
                 "Senin oyunu henüz göremedik 🙏 Önerini yazman yeterli, mesela “bence {ornek}” 🙂 Şu an önde: {lider}."],
    "yz": ["Çizimler ve seslendirme yapay zekâyla hazırlanıyor; hikâyeyi ise tamamen sizin yorumlarınız yazıyor 🙂 Senin {onerin} ne?",
           "Evet, görseller ve ses yapay zekâdan; ama her kararı yorumlar veriyor. Şimdiki soru: {soru}"],
    "arkadas": ["Arkadaşını çağırman harika 🙌 Birlikte bir {oneri} yazın, en çok yazılan kazanır!",
                "Ne kadar çok kişi, o kadar heyecan 😄 Siz de bir {oneri} yazın, oylamaya sayalım!"],
    "zaman": ["Oylama {kapanis} kapanıyor, sonuç yeni bölümde {yayin}! Sen de bir {oneri} yazarsan sayılır.",
              "Yeni bölüm {yayin} geliyor. Ondan önce bir {oneri} yazarsan sonucu sen de belirlersin!"],
    "nasil": ["Çok basit: her bölüm bir soruyla biter, yorumlarda en çok yazılan cevap bir sonraki bölümde gerçek olur. "
              "Şimdiki soru: {soru}",
              "Bu dünyayı yorumlar kuruyor: en çok yazılan {oneri} kazanıyor ve yeni bölümde ne olduğunu görüyoruz. "
              "Şimdiki soru: {soru}"],
    "elestiri": ["Fikrin için teşekkürler, her yorumu okuyup geliştiriyoruz. Sence ne olsa daha iyi olurdu?",
                 "Eleştirin önemli, not aldık. Hikâyeyi sen değiştirmek istersen bir {oneri} yaz, sayalım."],
    "selam": ["Merhaba, hoş geldin! 👋 Şimdiki soru: {soru} Bir {oneri} yazarsan oylamaya sayalım.",
              "Selam! 👋 Yorumistan'a hoş geldin. Senin {onerin} ne olurdu?"],
    "gulme": ["😄 Peki senin {onerin} ne olurdu? Yaz, oylamaya sayalım!",
              "Haha 😄 Hadi bir {oneri} yaz, belki seninki kazanır!"],
    "ovgu": ["Çok teşekkürler! 🙏 Sen de bir {oneri} yazarsan oylamaya sayalım.",
             "Sağ ol! 🙌 Bu dünyayı birlikte kuruyoruz; senin {onerin} ne?",
             "Teşekkürler 🙏 Şimdiki soru: {soru} Senin cevabın ne?"],
}


def yorum_niyeti(metin):
    """Oy sayılmayan bir yorumun ne demek istediği (kelime kurallarıyla)."""
    ham = (metin or "").strip()
    sade_metin = " " + oy.sade(ham) + " "
    if re.fullmatch(r"(@[\w.]+\s*)+", ham):
        return "arkadas"
    for niyet in ("oy_bahsi", "yz", "zaman", "nasil", "elestiri", "selam", "gulme", "ovgu"):
        for soz in NIYET_SOZLERI[niyet]:
            if (soz in ham) if not soz.isascii() else (f" {soz}" in sade_metin):
                return niyet
    if "?" in ham:
        return "nasil"
    if "@" in ham:
        return "arkadas"
    return None


def saat_ekli(hhmm):
    """'20:00' -> "20:00'de", '20:30' -> "20:30'da" (söylenen son sayıya göre bulunma eki)."""
    sa, dk = map(int, hhmm.split(":"))
    n = dk or sa
    birler = {0: "da", 1: "de", 2: "de", 3: "te", 4: "te", 5: "te", 6: "da", 7: "de", 8: "de", 9: "da"}
    onlar = {1: "da", 2: "de", 3: "da", 4: "ta", 5: "de"}
    ek = birler[n % 10] if n % 10 or n == 0 else onlar[n // 10]
    return f"{hhmm}'{ek}"


def yayin_saati_metni(a):
    try:
        import motor as _m
        return saat_ekli(_m.sonraki_yayin(_m.ayarlar()).strftime("%H:%M"))
    except Exception:  # noqa: BLE001
        return "akşam"


def kapanis_metni(a):
    try:
        z = datetime.fromisoformat(a["oylama_kapanis"]).astimezone(ZoneInfo("Europe/Istanbul"))
    except (KeyError, TypeError, ValueError):
        return "bu akşam 19:00'da"
    gun = "bugün" if z.date() == datetime.now(ZoneInfo("Europe/Istanbul")).date() else "yarın"
    return f"{gun} {saat_ekli(f'{z:%H:%M}')}"


def niyet_cevabi(a, niyet, sira_no):
    isim_mi = a["soru"].get("tur") == "isim"
    secenekler = NIYET_CEVAPLARI[niyet]
    if isim_mi:
        ornek = (max((a.get("isimler") or {"Kerem": 0}).items(), key=lambda x: x[1])[0])
    else:
        ornek = oy.kucuk((a["soru"].get("secenekler") or ["ateş yak"])[0])
    return secenekler[sira_no % len(secenekler)].format(
        oneri="isim" if isim_mi else "fikir", oneri_buyuk="İsmi" if isim_mi else "Fikrini",
        onerin="isim önerin" if isim_mi else "fikrin", soru=a["soru"].get("soru", ""),
        kapanis=kapanis_metni(a), lider=lider_sayili(a), ornek=ornek, yayin=yayin_saati_metni(a))


# ---- cevaba kısa, hikâyeden bir söz: seçilen fikrin sahnesine göre (sonucu ele vermeden)
SAHNE_TADI = {
    "barinak": ["Sağlam bir çatı, uzun bir gecenin en iyi dostudur 🏕️", "Rüzgâr nereden eserse essin, {kurucu} sıcacık uyusun 🛖"],
    "cadir": ["Sağlam bir çatı, uzun bir gecenin en iyi dostudur 🏕️"],
    "ates": ["Ateş hem ısıtır hem karanlığı uzak tutar 🔥", "Bu gece vadide bir ışık yanacak gibi 🔥"],
    "av": ["Karın tokken her şey daha kolay 🍖", "Cesur bir seçim, orman sessiz değil 🏹"],
    "nehir": ["Su hayattır 💧", "Nehrin sesi bile insana iyi gelir 💧"],
    "kuyu": ["Kendi suyunu çıkaran köy, kimseye muhtaç olmaz 💧"],
    "yagmur": ["Gökten gelen her damla değerli 🌧️"],
    "orman": ["Orman çok şey saklar, bakalım ne çıkacak 🌲"],
    "tepe": ["Yukarıdan bakınca her şey başka görünür ⛰️"],
    "kiyi": ["Kıyıda neler olduğunu ben de merak ediyorum 🌊"],
    "firtina": ["Fırtınaya hazır olmak lazım ⛈️"],
    "saklan": ["Bazen en akıllıca hamle beklemektir 🤫"],
    "kopek": ["Sadık dost her şeyi değiştirir 🐕"],
    "yolcu": ["Yeni yüzler yeni hikâyeler getirir 🧳"],
    "dinlen": ["Yorgun beden karar veremez, dinlenmek de iştir 😴"],
    "tabela": ["Bu karar tarihe yazılacak gibi 📜"],
    "alet": ["İyi bir alet işin yarısıdır 🔨"],
    "calis": ["Emek olmadan köy kurulmaz 💪"],
    "sevincli": ["Bunu duyan herkes sevinecek 🎉"],
    "el-sallar": ["Dostluk her zaman kazandırır 🤝"],
    "yuruyor": ["Yol uzun ama adım adım 🚶"],
}
GENEL_TAT = ["Güzel düşünmüşsün 👌", "Bakalım diğerleri ne diyecek 👀", "Bu fikir öne çıkabilir 💡"]
ISIM_TADI = ["{isim} kulağa çok yakışıyor 👌", "{isim}, güçlü bir isim 💪", "{isim} diye seslenmek güzel olurdu 🙂"]


def fikir_tadi(a, yol, kurucu, sira_no):
    try:
        import motor as _m
        sahne = _m.sorular()[a["soru"]["id"]]["secenekler"][yol].get("sahne", "")
    except (KeyError, IndexError):
        sahne = ""
    liste = SAHNE_TADI.get(sahne) or GENEL_TAT
    return liste[sira_no % len(liste)].format(kurucu=kurucu)


def yorum_kat(temel, metin, tat, sira_no):
    """Cevabın sonuna yorumun tonuna karşılık ('Allah kerim' -> İnşallah 🙏) ya da hikâyeden kısa bir söz ekler."""
    ham = metin or ""
    sade_metin = " " + oy.sade(ham) + " "
    if any(k in sade_metin for k in (" allah ", " insallah ", " allah kerim", " nasip ", " rabbim ", " maşallah ", " masallah ")):
        karsilik = "İnşallah 🙏"
    elif any(k in ham for k in ("😂", "🤣", "😅", "😆")) or any(k in sade_metin for k in (" haha", " hehe", " sjsj", " lol ")):
        karsilik = "😄"
    elif any(k in ham for k in ("❤", "😍", "🥰", "💕")):
        karsilik = "❤️"
    else:
        karsilik = ""
    temel = temel[:1].upper() + temel[1:] if temel and temel[0] != '"' else temel
    return " ".join(x for x in (temel, tat, karsilik) if x)


def cevap_metni(a, sinif, sira_no, kurucu, metin=""):
    """Yorumun sınıfına göre kısa cevap. Küfür, reklam ve şaka yorumlarına cevap yok (None)."""
    tur = sinif.get("tur")
    if tur == "fikir" and sinif.get("yol") is not None:
        sira = sorted(range(len(a["oylar"])), key=lambda i: -a["oylar"][i]).index(sinif["yol"]) + 1
        fikir = oy.kucuk((sinif.get("fikir") or a["soru"]["secenekler"][sinif["yol"]]).strip().strip('"'))
        temel = CEVAPLAR_FIKIR[sira_no % len(CEVAPLAR_FIKIR)].format(fikir=fikir, lider=lider(a), sira=sira)
        return yorum_kat(temel, metin, fikir_tadi(a, sinif["yol"], kurucu, sira_no), sira_no)
    if tur == "isim" and sinif.get("isim"):
        temel = CEVAPLAR_ISIM[sira_no % len(CEVAPLAR_ISIM)].format(isim=sinif["isim"], lider=lider(a))
        tat = ISIM_TADI[sira_no % len(ISIM_TADI)].format(isim=sinif["isim"])
        return yorum_kat(temel, metin, tat, sira_no)
    isim_sorusu = a["soru"].get("tur") == "isim"
    if tur == "uygunsuz" and isim_sorusu:
        liste = CEVAPLAR_ISIM_RED if a["soru"].get("isim_kurali") == "kurucu" else CEVAPLAR_ISIM_RED_GENEL
        return liste[sira_no % len(liste)]
    if tur == "konu_disi":
        niyet = yorum_niyeti(metin)
        if niyet:
            return niyet_cevabi(a, niyet, sira_no)
    if tur == "konu_disi" and isim_sorusu:
        return CEVAPLAR_ISIM_DISI[sira_no % len(CEVAPLAR_ISIM_DISI)]
    if tur == "konu_disi":
        return CEVAPLAR_DISI[sira_no % len(CEVAPLAR_DISI)].format(kurucu=kurucu)
    if tur == "imkansiz":
        return CEVAPLAR_IMKANSIZ[sira_no % len(CEVAPLAR_IMKANSIZ)].format(kurucu=kurucu)
    return None


def cevap_saati_mi(cfg, an):
    """Yorumlara sadece belirli saatlerde cevap verilir (ör. 12 ve 18). Oylar yine her saat sayılır.
    Elle çalıştırmada (CEVAP_ZORLA=1) her zaman cevap verilir."""
    saatler = cfg.get("cevap_saatleri")
    if not saatler or os.environ.get("CEVAP_ZORLA") == "1":
        return True
    return an.hour in [int(x) for x in saatler]


def etkilesim(a, yorumlar, cfg, kurucu, yz_bekle=False):
    """Yeni yorumları beğenir ve kısa bir cevap yazar (saatlik sınırla).
    yz_bekle: yapay zekâ açıkken, henüz yapay zekânın okumadığı yorumlara cevap sonraki saate kalır."""
    islenen = set(a["islenen"])
    butce = cfg["saatlik_en_fazla_cevap"]
    z = None
    if CANLI:
        from zernio import Zernio
        z = Zernio()
    # Kim neye oy vermiş: oyunu zaten kullanmış birinin sohbet yorumuna "sadece isim yaz" denmesin
    oyu = {}
    for y in sorted(yorumlar, key=lambda y: y.get("zaman") or ""):
        sn = a["siniflar"].get(y.get("id")) or {}
        etiket = sn.get("isim") if sn.get("tur") == "isim" else (
            oy.kucuk(a["soru"]["secenekler"][sn["yol"]]) if sn.get("tur") == "fikir" and sn.get("yol") is not None else None)
        if etiket:
            oyu[(y["platform"], (y.get("yazar") or "").lower())] = etiket
    for y in sorted(yorumlar, key=lambda y: y.get("zaman") or ""):
        if not y.get("id") or y["id"] in islenen or y.get("cevaplandi"):
            continue
        if butce <= 0:
            break
        sinif = a["siniflar"].get(y["id"]) or {}
        if yz_bekle and sinif.get("kaynak") == "kelime":
            continue
        verdigi = oyu.get((y["platform"], (y.get("yazar") or "").lower()))
        if sinif.get("tur") == "konu_disi" and verdigi:
            metin = CEVAPLAR_OY_VAR[len(islenen) % len(CEVAPLAR_OY_VAR)].format(oy=verdigi, durum=oy_durumu(a, verdigi))
        else:
            metin = cevap_metni(a, sinif, len(islenen), kurucu, y.get("metin", ""))
        islenen.add(y["id"])
        if metin is None:
            continue
        begen = True   # cevap verilen her yorum beğenilir (küfür, reklam ve şaka zaten buraya gelmez)
        try:
            if CANLI:
                if begen and cfg["platformlar"].get(y["platform"], {}).get("begeni") and not y.get("begenildi"):
                    try:
                        z.begen(y["id"])
                    except RuntimeError as e:
                        log("beğeni olmadı:", e)
                z.cevapla(y["id"], metin)
            else:
                log(f"[deneme] {y['platform']} @{y['yazar']}: '{y['metin'][:40]}' -> '{metin}'")
            butce -= 1
        except Exception as e:  # noqa: BLE001
            log("cevap olmadı:", e)
    a["islenen"] = sorted(islenen)[-3000:]


def sabit_yorum(a, cfg):
    """Yayına girdikten sonra soruyu yorum olarak yazar ve sabitlemeyi dener."""
    if a.get("sabit_yorum") or simdi() < zaman(a["yayin"]) + timedelta(minutes=10):
        return
    metin = f"{a['soru']['soru']} {cta(a['soru'])}"
    if CANLI:
        from zernio import Zernio
        p = cfg["platformlar"]
        if a.get("zernio"):
            for plat, hid in acik_hesaplar(cfg).items():
                if p[plat].get("sabit_yorum"):
                    try:
                        Zernio().yorum_yaz(a["zernio"], hid, metin, sabitle=True)
                    except RuntimeError as e:
                        log(f"{plat} sabit yorum olmadı:", e)
    else:
        log("[deneme] sabit yorum:", metin)
    a["sabit_yorum"] = True


# ------------------------------------------------------------------ akış

def ilk_uc(a):
    """Videonun "Siz bunları dediniz" kartı için en çok söylenen 3 fikir: [(etiket, kişi)]."""
    if a["soru"].get("tur") == "isim":
        liste = sorted(a.get("isimler", {}).items(), key=lambda x: (-x[1], x[0]))
    else:
        liste = sorted(zip(a["soru"]["secenekler"], a["oylar"]), key=lambda x: -x[1])
    return [(e, n) for e, n in liste if n > 0][:3]


PLATFORM_ADI = {"youtube": "YouTube", "instagram": "Instagram", "tiktok": "TikTok"}


def platform_satirlari(a, cfg):
    """Videodaki döküm: ["YouTube: ateş yak 3 · barınak 1", "Instagram: barınak 5"].
    En az iki platform açıkken ve en az bir oy varken gösterilir; oy gelmeyen platform 'oy yok' yazar."""
    acik = [p for p, v in cfg.get("platformlar", {}).items() if v.get("acik")]
    dokum = a.get("dokum") or {}
    if len(acik) < 2 or not a.get("oy_veren"):
        return []
    isim_mi = a["soru"].get("tur") == "isim"
    satirlar = []
    for p in acik:
        say = dokum.get(p)
        if isim_mi:
            liste = sorted((say or {}).items(), key=lambda x: (-x[1], x[0]))
        else:
            liste = sorted(zip(a["soru"]["secenekler"], say or []), key=lambda x: -x[1])
            liste = [(oy.kucuk(e), k) for e, k in liste]
        liste = [(e, k) for e, k in liste if k > 0][:2]
        govde = " · ".join(f"{e} {k}" for e, k in liste) if liste else "oy yok"
        satirlar.append(f"{PLATFORM_ADI.get(p, p.title())}: {govde}")
    return satirlar


def hatirlatma_suresi_doldu(a, cfg, an):
    """Hatırlatma videosu yayınlandıysa izleyiciye en az 'hatirlatma_sonrasi_saat' (24) süre tanınır; sonra karar."""
    h = a.get("hatirlatma")
    if not h:
        return True
    return an >= zaman(h["yayin"]) + timedelta(hours=cfg.get("hatirlatma_sonrasi_saat", 24))


def sonraki_bolum(d, cfg, a, kader=False):
    onceki_soru = a["soru"]
    tohum = f"{d['zar_tohumu']}:{a['bolum']}:kazanan"
    isim = None
    if onceki_soru.get("tur") == "isim":
        isim, beraberlik = oy.kazanan_isim(a.get("isimler", {}), tohum)
        kazanan = 0
        if isim is None:  # kimse isim yazmadı: yedek isimlerden zar
            kazanan, beraberlik = oy.kazanan([0] * len(onceki_soru["secenekler"]), tohum)
    else:
        kazanan, beraberlik = oy.kazanan(a["oylar"], tohum)
    # Süre dolunca karar verilse de az sayıda net oy varsa "zar atıldı" denmez: zar sadece hiç oy yoksa ya da beraberlikte
    zar = kader and (a.get("oy_veren", 0) == 0 or beraberlik)
    ilk = ilk_uc(a)
    d["bolum"] = a["bolum"]
    sonuc = motor.kazanani_uygula(d, onceki_soru["id"], kazanan, dict(ilk), isim=isim)
    # Kazanan fikri ilk yazan kişi videoda anılır (kader/zar bölümünde değil)
    fikir_sahibi = None
    if not zar and cfg.get("fikir_sahibi", {}).get("acik", True):
        anahtar = oy.sade(isim) if isim else str(kazanan)
        fikir_sahibi = (a.get("ilk_yazan") or {}).get(anahtar)
    # Sadık yorumcular, yeni kurulan yapıların ustası olur
    motor.yorumcu_say(d, a.get("katilanlar") or {})
    ekler = list(d.pop("ek_olaylar", []) or [])
    bina = motor.sorular()[onceki_soru["id"]]["secenekler"][kazanan if isim is None else 0].get("bina")
    if bina and cfg.get("koylu_adlari", {}).get("acik", True):
        u = motor.koylu_unvani(d, bina, cfg.get("koylu_adlari", {}).get("en_az_bolum", 2))
        if u:
            ekler.append(u)
    # Arada bir yorumdan bağımsız sürpriz
    srp = motor.surpriz(d, cfg)
    if srp:
        ekler.insert(0, srp["metin"])
    # Topluluğun destek gücü yeni bir eşiği geçtiyse vadiye yardım gelir
    try:
        import destek
        ekler = destek.odul_ver(d) + ekler
    except Exception:  # noqa: BLE001  ödül olmazsa bölüm yine çıksın
        log("destek ödülü verilemedi:\n" + traceback.format_exc())
    srb = None
    try:
        import serbest
        srb = serbest.isle(d, cfg, a, log)
    except Exception:  # noqa: BLE001  serbest istek olmazsa bölüm yine çıksın
        log("serbest istek işlenemedi:\n" + traceback.format_exc())
    d["esik_gecmisi"].append(a["oy_veren"])
    d["esik"] = motor.yeni_esik(d, cfg, kader=kader)
    bolum = a["bolum"] + 1
    d["bolum"] = bolum
    soru = motor.soru_hazirla(d)
    kazanan_etiket = sonuc["etiket"]
    kanca = f"En çok \"{oy.kucuk(kazanan_etiket) if not isim else kazanan_etiket}\" dediniz. Peki ne oldu?"
    if zar:
        kanca = "Yeterince fikir gelmedi. Kaderi zar belirledi."
    if d.get("gecmis"):           # tarih sayfası için: sorunun metni, fikri ilk yazan ve o bölümün olayları
        d["gecmis"][-1].update(soru_metni=onceki_soru.get("soru"), fikir_sahibi=fikir_sahibi, ek=ekler[:2],
                               toplam=a["oy_veren"], yil=motor.takvim(d)["yil"])
    onceki = {"kanca": kanca, "fikirler": ilk, "toplam": a["oy_veren"], "kazanan_etiket": kazanan_etiket,
              "beraberlik": beraberlik or (zar and a["oy_veren"] == 0),
              "sonuc": sonuc["sonuc"], "ozet": " ".join(ekler[:2]) or motor.ozet_satiri(d), "ek": ekler[:2],
              "kader": zar, "fikir_sahibi": fikir_sahibi,
              "sahne": sonuc.get("sahne"), "olay": sonuc.get("olay") or (srp or {}).get("olay"), "harita": sonuc.get("harita"),
              "soru_id": onceki_soru["id"], "dokum": platform_satirlari(a, cfg),
              "serbest": ({"satir": srb["satir"], "baslik": srb["baslik"], "sahibi": srb.get("sahibi"),
                           "gorsel": (srb.get("gorsel") or {}).get("yol"), "gorsel_tur": (srb.get("gorsel") or {}).get("tur")}
                          if srb else None)}
    log(f"Bölüm {a['bolum']} kararı: {kazanan_etiket} ({ilk}) -> Bölüm {bolum} üretiliyor")
    d["bekleyen"] = uret_ve_planla(d, cfg, bolum, onceki, soru, d["esik"])


def hatirlatma(d, cfg, a):
    sehir.araclari_hazirla()
    CIKTI.mkdir(exist_ok=True)
    video = CIKTI / f"hatirlatma-{a['bolum']:03d}.mp4"
    ses = seslendirme.anlatim(seslendirme.hatirlatma_metni(d), 12.0, d, cfg, log)
    sehir.hatirlatma_videosu(d, a["bolum"], a["soru"], ilk_uc(a), a["oy_veren"], a["esik"], video, anlatim=ses)
    sorunlar = kalite.kontrol(video, en_az_sn=8)
    if sorunlar:
        raise RuntimeError(f"Hatırlatma kalite kontrolünden geçmedi: {sorunlar}")
    a["hatirlatma"] = yayinla(d, cfg, video, None, None, a["bolum"], a["soru"], tur="hatirlatma")


def calistir():
    d, cfg = motor.durum_oku(), motor.ayarlar()
    an = simdi()
    if d["bekleyen"] and an >= zaman(d["bekleyen"]["yayin"]):
        d["aktif"], d["bekleyen"] = d["bekleyen"], None
        log(f"Bölüm {d['aktif']['bolum']} yayında, oylar sayılıyor.")
    a = d["aktif"]
    if a is None:
        if d["bolum"] == 0 and not d["bekleyen"]:
            d["bolum"] = 1
            soru = motor.soru_hazirla(d)
            d["bekleyen"] = uret_ve_planla(d, cfg, 1, None, soru, d["esik"])
        motor.durum_yaz(d)
        return
    if "yollar" not in a["soru"]:  # eski sürümden kalan kayıt
        a["soru"] = motor.soru_hazirla(d, a["soru"]["id"])
    a.setdefault("siniflar", {})
    a.setdefault("isimler", {})
    sabit_yorum(a, cfg)
    yorumlar = yorumlari_topla(a, cfg)
    hesap_adlari = [cfg["oyun_adi"].lower(), "yorumistan", "yorumistantr"]
    sy = fikirler.Siniflayici(cfg, d, log)

    def sinifla_ve_say(zorla=False):
        sy.siniflandir(a["soru"], yorumlar, a["siniflar"], kayit=a, zorla=zorla, simdi=an)
        a["ilk_yazan"], a["katilanlar"] = oy.fikir_sahipleri(yorumlar, a["siniflar"], hesap_adlari,
                                                             isim=a["soru"].get("tur") == "isim")
        if a["soru"].get("tur") == "isim":
            a["isimler"], a["oy_veren"] = oy.say_isim(yorumlar, a["siniflar"], hesap_adlari)
            a["dokum"] = oy.platform_dokumu(yorumlar, a["siniflar"], hesap_adlari, isim=True)
            log(f"Bölüm {a['bolum']}: {a['oy_veren']}/{a['esik']} kişi isim önerdi {a['isimler']}")
        else:
            a["oylar"], a["oy_veren"], _ = oy.say(yorumlar, a["siniflar"], len(a["soru"]["yollar"]), hesap_adlari)
            a["dokum"] = oy.platform_dokumu(yorumlar, a["siniflar"], hesap_adlari, n=len(a["soru"]["yollar"]))
            log(f"Bölüm {a['bolum']}: {a['oy_veren']}/{a['esik']} kişi fikir yazdı {a['oylar']}")

    sinifla_ve_say()
    try:
        import serbest
        if serbest.acik_mi(cfg):
            a["serbest_adaylar"] = serbest.adaylari_topla(yorumlar, a["siniflar"], yorum_niyeti, hesap_adlari)
    except Exception:  # noqa: BLE001  serbest istek oyunu durdurmasın
        log("serbest istek adayları toplanamadı:\n" + traceback.format_exc())
    try:
        import destek
        destek.guncelle(d, cfg, an, log)
    except Exception:  # noqa: BLE001  istatistik okunamazsa oyun etkilenmesin
        log("destek gücü okunamadı:\n" + traceback.format_exc())
    yas = (an - zaman(a["yayin"])).total_seconds() / 3600
    karar_ani = not d["bekleyen"] and (a["oy_veren"] >= a["esik"] or yas >= cfg["kader_saat"])
    if karar_ani and sy.acik and any(s.get("kaynak") == "kelime" for s in a["siniflar"].values()):
        sinifla_ve_say(zorla=True)  # karar vermeden önce bekleyen yorumları da yapay zekâya okut
    if cevap_saati_mi(cfg, an):
        etkilesim(a, yorumlar, cfg, d.get("kurucu") or "Kurucu", yz_bekle=sy.acik)
    else:
        log("Yorum cevapları bu saatte yazılmıyor (ayarlar > cevap_saatleri); oylar sayıldı.")
    if not d["bekleyen"]:
        if a["oy_veren"] >= a["esik"] and oylama_acik_mi(a, cfg, an):
            pass   # eşik doldu ama oylama yayın saatinden biraz öncesine kadar açık: geç gelen oylar da sayılsın
        elif a["oy_veren"] >= a["esik"]:
            sonraki_bolum(d, cfg, a)
        elif yas >= cfg["kader_saat"] and hatirlatma_suresi_doldu(a, cfg, an):
            sonraki_bolum(d, cfg, a, kader=True)
        elif yas >= cfg["hatirlatma_saat"] and not a.get("hatirlatma"):
            hatirlatma(d, cfg, a)
    motor.durum_yaz(d)
    try:
        import derleme
        if derleme.zamani_mi(d, cfg, simdi()):
            derleme.haftalik(d, cfg, simdi(), CANLI, log)
            motor.durum_yaz(d)
    except Exception:  # noqa: BLE001  derleme olmazsa oyun etkilenmesin
        log("haftalık derleme olmadı:\n" + traceback.format_exc())
    try:
        import derleme
        if derleme.ozet_zamani_mi(d, cfg, simdi()):
            derleme.ozet(d, cfg, simdi(), CANLI, log)
            motor.durum_yaz(d)
    except Exception:  # noqa: BLE001  özet olmazsa oyun etkilenmesin
        log("haftalık özet olmadı:\n" + traceback.format_exc())
    kredi_kontrol(d, cfg)
    motor.durum_yaz(d)


def kredi_kontrol(d, cfg):
    """Günde bir kez ElevenLabs kredisine bakar; azaldıysa hatalar.log'a uyarı yazar
    (günlük sağlık kontrolü bunu görüp haber verir). Kredi biterse videolar altyazıyla çıkmaya devam eder."""
    bugun = simdi().strftime("%Y-%m-%d")
    if not CANLI or d.get("kredi_kontrol") == bugun or not cfg.get("seslendirme", {}).get("acik", True):
        return
    d["kredi_kontrol"] = bugun
    paket, kalan = seslendirme.kalan_kredi()
    if kalan is None:
        return
    d["kredi_kalan"] = kalan
    ayar = cfg.get("seslendirme", {})
    ayrilan = int(ayar.get("en_az_kalan_kredi", 0))      # bunun altına zaten inilmiyor
    if kalan < ayrilan + int(ayar.get("uyari_harf", 3000)):
        bolum = max(0, (kalan - ayrilan) // 400)
        uyari = (f"--- {datetime.now().isoformat()} UYARI (hata değil)\nElevenLabs kredisi azaldı: {kalan} harf kaldı "
                 f"(yaklaşık {bolum} bölüm). Kredi bitince bölümler seslendirmesiz, altyazıyla çıkar. "
                 f"Paketi yükseltmek ya da ayın yenilenmesini beklemek gerekebilir.\n")
        with open(KOK / "veri" / "hatalar.log", "a", encoding="utf-8") as f:
            f.write(uyari)
        log(uyari)


def kontrol():
    from zernio import Zernio
    print("Zernio hesapları (kimliği ayarlar.json'a yazılacak olanı seç):")
    for h in (Zernio().hesaplar().get("data") or []):
        print("  ", h.get("platform"), h.get("username") or h.get("name") or h.get("displayName"), "id:", h.get("id"))
    paket, kalan = seslendirme.kalan_kredi()
    print("ElevenLabs:", f"{paket} paketi, kalan kredi {kalan}" if kalan is not None else "anahtar yok ya da çalışmıyor (videolar altyazıyla çıkar)")
    if os.environ.get("ANTHROPIC_API_KEY"):
        d = motor.durum_oku()
        soru = motor.soru_hazirla(d, "ilk_gece")
        ornek_yorumlar = [{"id": "k1", "metin": "bence hemen ateş yaksın"},
                          {"id": "k2", "metin": "mağara bulsun orda uyusun"},
                          {"id": "k3", "metin": "devamı ne zaman gelecek"}]
        sonuc = fikirler.Siniflayici(motor.ayarlar(), {}, print).siniflandir(soru, ornek_yorumlar, {})
        print("Yapay zekâ:", ", ".join(f"{y['metin']!r} -> {sonuc[y['id']].get('fikir') or sonuc[y['id']]['tur']} "
                                        f"({sonuc[y['id']]['kaynak']})" for y in ornek_yorumlar))
    else:
        print("Yapay zekâ: ANTHROPIC_API_KEY yok, yorumlar kelime eşleştirmesiyle sayılır.")
    print("Tamam: anahtarlar çalışıyor. YouTube hesap kimliğini ayarlar.json'a yaz.")


def ornek():
    d = motor.durum_oku()
    d["bolum"] = 1
    soru = motor.soru_hazirla(d)
    hedef = KOK / "ornek"
    hedef.mkdir(exist_ok=True)
    import karakterler
    karakterler.karakter_karti(hedef / "karakter-karti.png", sehir.font)
    ses = seslendirme.anlatim(seslendirme.bolum1_metni(soru), 36.0, d, motor.ayarlar(), print)
    sehir.bolum1_videosu(d, soru, d["esik"], hedef / "bolum-001.mp4", kapak=hedef / "bolum-001-kapak.jpg", anlatim=ses)
    sehir.story_gorseli(hedef / "bolum-001-kapak.jpg", 1, hedef / "bolum-001-story.jpg")
    print("Sorunlar:", kalite.kontrol(hedef / "bolum-001.mp4") or "yok")


if __name__ == "__main__":
    try:
        if "--kontrol" in sys.argv:
            kontrol()
        elif "--ornek" in sys.argv:
            ornek()
        else:
            if not CANLI:
                log("Deneme modu: hiçbir şey paylaşılmaz. Gerçek çalışma için CANLI=1.")
            calistir()
    except Exception:
        hata = traceback.format_exc()
        (KOK / "veri").mkdir(exist_ok=True)
        with open(KOK / "veri" / "hatalar.log", "a", encoding="utf-8") as f:
            f.write(f"--- {datetime.now().isoformat()}\n{hata}\n")
        print(hata)
        sys.exit(1)  # GitHub Actions başarısız olunca sana e-posta atar
