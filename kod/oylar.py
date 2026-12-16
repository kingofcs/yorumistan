"""Yorumdan fikir çıkarma ve sayım.

Videoda numaralı seçenek yok: izleyici fikrini kendi cümlesiyle yazar. Her soru kartında gizli
'yollar' vardır; fikirler.py her yorumu en yakın yola koyar (ya da dışarıda bırakır). Bu dosya
yorumları süzer, kişi başı tek fikir sayar ve kazananı seçer. Anahtar yoksa ya da yapay zekâ
çalışmazsa buradaki kelime eşleştirmesi yedek olarak devreye girer.
"""
import re
import random

TR = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosuCGIOSUaiu")
YASAK = {"amk", "aq", "orospu", "pic", "sik", "yarrak", "got", "siktir", "ananı", "anani", "oc", "amina",
         "amcik", "gavat", "pezevenk", "kahpe", "salak", "gerizekali", "aptal", "sikerim", "sikim"}
LINK = re.compile(r"https?://|www\.|\.com\b|\.net\b|t\.me/", re.I)
DOLGU = {"ilk", "harika", "guzel", "devam", "super", "efsane", "mukemmel", "evet", "hayir", "tamam", "merhaba",
         "selam", "bravo", "vay", "wow", "ok", "okey", "ikinci", "sonunda", "hadi", "bekliyorum", "kral", "abi"}
HARF = re.compile(r"^[A-Za-zÇĞİÖŞÜçğıöşüÂÎÛâîû]+$")


def sade(metin):
    m = (metin or "").translate(TR).lower()
    m = re.sub(r"(.)\1{2,}", r"\1", m)  # "atesss" -> "ates"
    return m


def kucuk(metin):
    """Türkçe küçük harf: 'İşaret ateşi' -> 'işaret ateşi'."""
    return (metin or "").replace("I", "ı").replace("İ", "i").lower()


def kelimeler_of(metin):
    return re.findall(r"[a-z]+", sade(metin))


def kufurlu(metin):
    return bool(set(kelimeler_of(metin)) & YASAK)


def elenir_mi(metin):
    """Boş, linkli, reklamlı ya da küfürlü yorum sayılmaz ve cevaplanmaz."""
    return not (metin or "").strip() or bool(LINK.search(metin)) or kufurlu(metin)


def kelime_yolu(metin, kelimeler):
    """Yedek eşleştirme: en çok kelimesi geçen yol. Hiç yoksa ya da berabereyse None.
    3+ harfli kelimeler kök gibi aranır ("ates" -> "atesi"), daha kısalar tam kelime olmalı."""
    if elenir_mi(metin):
        return None
    sozler = kelimeler_of(metin)
    puan = []
    for liste in kelimeler:
        p = 0
        for k in liste:
            k = sade(k)
            p += sum(1 for s in sozler if (s == k if len(k) <= 2 else s.startswith(k)))
        puan.append(p)
    en = max(puan) if puan else 0
    if en == 0 or puan.count(en) > 1:
        return None
    return puan.index(en)


_LISTE = None


def _isim_listesi():
    """veri/isimler.json: kurucu için izinli isimler ve hiçbir isimde kabul edilmeyen kelimeler."""
    global _LISTE
    if _LISTE is None:
        import json
        from pathlib import Path
        p = Path(__file__).resolve().parent.parent / "veri" / "isimler.json"
        try:
            v = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            v = {}
        _LISTE = ({sade(i) for i in v.get("kurucu_izinli", [])}, {sade(y) for y in v.get("yasak", [])})
    return _LISTE


def isim_bicimi(aday, tek_kelime=False):
    """Sadece biçim: 'kerem' -> 'Kerem'. 2-14 harf, en çok iki kelime (tek_kelime ise bir), küfürsüz."""
    if not aday:
        return None
    parca = [p for p in re.split(r"\s+", aday.strip().strip(".!?,'\"")) if p]
    if not 1 <= len(parca) <= (1 if tek_kelime else 2) or not all(HARF.match(p) for p in parca):
        return None
    tam = "".join(parca)
    if not 2 <= len(tam) <= 14 or kufurlu(" ".join(parca)) or sade(tam) in YASAK:
        return None
    return " ".join(_buyuk_harfle(p) for p in parca)


def isim_temizle(aday, kural=None):
    """Biçime uyan ve izin verilen isim, yoksa None.
    kural="kurucu": tek kelime ve veri/isimler.json'daki izinli listede olmalı (trol, ünlü, siyasi isim olmaz).
    Her durumda 'yasak' listesindeki kelimeler (siyasetçi, ünlü, marka, parti) reddedilir."""
    bicim = isim_bicimi(aday, tek_kelime=(kural == "kurucu"))
    if not bicim:
        return None
    izinli, yasak = _isim_listesi()
    kelimeler = [sade(k) for k in bicim.split()]
    if any(k in yasak for k in kelimeler) or sade("".join(bicim.split())) in yasak:
        return None
    if kural == "kurucu" and izinli and kelimeler[0] not in izinli:
        return None
    return bicim


def _buyuk_harfle(p):
    """Türkçe baş harf: 'ilknur' -> 'İlknur', 'IŞIK' -> 'Işık'."""
    kucuk = p.replace("I", "ı").replace("İ", "i").lower()
    bas = "İ" if kucuk[0] == "i" else kucuk[0].upper()
    return bas + kucuk[1:]


def kelime_adayi(metin):
    """Dolgu sözler ("bence", "olsun") atılınca tek kelime kalırsa onu döndürür (izin kontrolü yok)."""
    if elenir_mi(metin):
        return None
    m = re.sub(r"(?i)(?<!\w)(bence|adı|adi|olsun|olmalı|olmali|isim|ismi|onun|bunun|koyalım|koyalim|koy)(?!\w)", " ", metin)
    m = re.sub(r"[^\w\s]", " ", m).split()
    if len(m) != 1 or sade(m[0]) in DOLGU:
        return None
    return m[0]


def kelime_ismi(metin, kural=None):
    """Yedek isim çıkarma: tek kelime kalırsa ve izinliyse isim sayar."""
    aday = kelime_adayi(metin)
    return isim_temizle(aday, kural) if aday else None


def say(yorumlar, siniflar, n, hesap_adlari=()):
    """yorumlar: [{id, platform, yazar, metin, zaman}], siniflar: {yorum_id: {"yol": int|None, ...}}.
    Kişi başı tek fikir, son yazdığı geçerli, kendi hesaplar ve aynı metni 3'ten fazla yazanlar sayılmaz.
    -> (yol başına kişi sayısı, fikir veren kişi sayısı, kişi->yol)"""
    kendi = {h.lower() for h in hesap_adlari}
    kisi, tekrar = {}, {}
    for y in sorted(yorumlar, key=lambda y: y.get("zaman") or ""):
        yazar = (y.get("yazar") or "").lower()
        if not yazar or yazar in kendi:
            continue
        anahtar = f"{y['platform']}:{yazar}"
        metin = (y.get("metin") or "").strip()
        tekrar[(anahtar, metin)] = tekrar.get((anahtar, metin), 0) + 1
        if tekrar[(anahtar, metin)] > 3:
            continue
        s = siniflar.get(y.get("id")) or {}
        if s.get("yol") is not None and 0 <= s["yol"] < n:
            kisi[anahtar] = s["yol"]
    sayi = [0] * n
    for yol in kisi.values():
        sayi[yol] += 1
    return sayi, len(kisi), kisi


def say_isim(yorumlar, siniflar, hesap_adlari=()):
    """İsim sorularında: kişi başı son önerilen isim. -> ({isim: kişi sayısı}, öneren kişi sayısı)"""
    kendi = {h.lower() for h in hesap_adlari}
    kisi, yazim = {}, {}
    for y in sorted(yorumlar, key=lambda y: y.get("zaman") or ""):
        yazar = (y.get("yazar") or "").lower()
        if not yazar or yazar in kendi:
            continue
        isim = (siniflar.get(y.get("id")) or {}).get("isim")
        if isim:
            k = sade(isim)
            kisi[f"{y['platform']}:{yazar}"] = k
            yazim.setdefault(k, {}).setdefault(isim, 0)
            yazim[k][isim] += 1
    sayi = {}
    for k in kisi.values():
        en_cok = max(yazim[k].items(), key=lambda x: x[1])[0]
        sayi[en_cok] = sayi.get(en_cok, 0) + 1
    return sayi, len(kisi)


def kazanan(oylar, tohum):
    """En çok kişinin söylediği yol; beraberlikte kayıtlı tohumla zar."""
    en = max(oylar)
    adaylar = [i for i, o in enumerate(oylar) if o == en]
    if len(adaylar) == 1:
        return adaylar[0], False
    return random.Random(tohum).choice(adaylar), True


def kazanan_isim(sayi, tohum):
    """En çok önerilen isim; beraberlikte zar. Kimse yazmadıysa None."""
    if not sayi:
        return None, False
    en = max(sayi.values())
    adaylar = sorted(i for i, s in sayi.items() if s == en)
    if len(adaylar) == 1:
        return adaylar[0], False
    return random.Random(tohum).choice(adaylar), True
