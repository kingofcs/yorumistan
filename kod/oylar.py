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
    kural="kurucu": tek kelime; yasak olmayan her isim olur (izinli liste öncelikli tanınır, sıradan sözler isim sayılmaz).
    Her durumda 'yasak' listesindeki kelimeler (siyasetçi, ünlü, marka, parti) reddedilir."""
    bicim = isim_bicimi(aday, tek_kelime=(kural == "kurucu"))
    if not bicim:
        return None
    izinli, yasak = _isim_listesi()
    kelimeler = [sade(k) for k in bicim.split()]
    if any(k in yasak for k in kelimeler) or sade("".join(bicim.split())) in yasak:
        return None
    if kural == "kurucu" and kelimeler[0] not in izinli and (kelimeler[0] in ISIM_DEGIL or len(kelimeler[0]) < 3):
        return None      # listede olmayan isim de olur; ama "süper", "tamam" gibi sıradan sözler isim değildir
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


# İsim yorumlarında ismin etrafındaki sözler: "bence adı Kerem Bey olsun 😍" -> Kerem
ISIM_DOLGU = DOLGU | {"bence", "adi", "adini", "ismi", "ismini", "isim", "isimi", "olsun", "olmali", "olmasi", "olur",
                      "koyalim", "koyun", "koy", "koyardim", "onun", "bunun", "kurucunun", "kurucu", "kurucuya",
                      "karakterin", "adamin", "bey", "beyi", "aga", "efendi", "usta", "baba", "dede", "amca", "reis",
                      "kardes", "ya", "da", "de", "ve", "veya", "cok", "en", "bu", "bir", "kesin", "kesinlikle",
                      "lutfen", "bizim", "benim", "mi", "mu", "diyorum", "derim", "oy", "oyum", "verelim", "vadinin",
                      "vadiye", "ulkenin", "ulkeye", "ulke", "adiyla", "ismiyle", "olarak", "cunku", "yakisir",
                      "ulkesi", "vadisi", "vadi", "kralligi", "krallik", "diyari", "sehri",
                      # sohbet ve övgü sözleri isim sanılmasın
                      "video", "videosu", "olmus", "olmuş", "iyi", "muhtesem", "sahane", "tebrikler", "basarilar",
                      "helal", "takip", "takipteyim", "abone", "oldum", "kanal", "bolum", "fragman", "begendim",
                      "tesekkurler", "selamlar", "devami", "geldim", "ben", "sen", "ne", "nasil", "neden", "zaman",
                      "ne", "zaman", "sabirsizlikla", "merak", "ediyorum", "bekliyoruz", "basliyor", "yarin",
                      "fikir", "guzelmis", "harikasin", "yapmissin", "emek", "emegine", "saglik", "ellerine"}


# Tek başına yazılınca isim sanılabilecek sıradan sözler
ISIM_DEGIL = {"super", "harika", "mukemmel", "efsane", "guzel", "tesekkur", "tesekkurler", "sagol", "sagolun",
              "ilk", "evet", "hayir", "olur", "tamam", "bravo", "vay", "lol", "haha", "hahaha", "merhaba", "selam",
              "naber", "devam", "like", "nice", "good", "wow", "cool", "ok", "okey", "yes", "no", "bence", "kral",
              "krall", "abi", "kanka", "hocam", "bilmem", "bilmiyorum", "hic", "yok", "var", "bu", "su", "o", "isim",
              "kurucu", "adam", "kisi", "insan", "kopek", "yolcu", "ates", "kuyu", "test", "deneme", "sen", "ben",
              "biz", "siz", "onlar", "neden", "nasil", "nerede", "ne", "kim", "hangisi", "baba", "anne", "dede",
              "keske", "aynen", "kesinlikle", "harikasin", "muthis", "inanilmaz", "sahane", "takip", "takipte", "dimi", "degil", "mi", "mu", "aynen", "olmaz", "olabilir", "tabi", "tabii", "yani"}


def isim_cikar(metin, kural=None):
    """Yorumdan isim önerisini bulur. -> (isim | None, tür): tür "isim", "uygunsuz", "kufur" ya da "konu_disi".
    kural="kurucu": yorumdaki ilk izinli erkek ismi alınır ("Kerem Bey olsun", "bence kerem çok yakışır").
    Diğer isimlerde (vadi, ülke) dolgu sözler atılınca kalan bir-iki kelime isim sayılır."""
    if elenir_mi(metin):
        return None, "kufur"
    temiz = re.sub(r"['’][A-Za-zÇĞİÖŞÜçğıöşü]*", " ", metin or "")       # Kerem'in -> Kerem
    sozler = re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşüÂÎÛâîû]+", temiz)
    izinli, yasak = _isim_listesi()
    # Yasaklı söz kısa yorumda (1-2 kelime) doğrudan reddedilir. Uzun cümlede sadece aday isim yasaklıysa
    # reddedilir; "bence de Ayhan iyi" cümlesindeki "iyi" gibi sıradan sözler yüzünden oy kaybolmasın.
    if len(sozler) <= 2 and any(sade(w) in yasak for w in sozler):
        return None, "uygunsuz"
    kalan = [w for w in sozler if sade(w) not in ISIM_DOLGU]
    if kural == "kurucu":
        for w in sozler:
            if sade(w) in izinli:
                return isim_temizle(re.sub(r"(.)\1{2,}", r"\1", w), "kurucu"), "isim"
        # cümle içindeki isim: "adı Tony olsun", "bence Şehmuz", "Tony koyalım", "ismi Ayhan"
        H = "A-Za-zÇĞİÖŞÜçğıöşüÂÎÛâîû"
        kaliplar = [rf"\b(?:ad[ıi]|ism[ıi]|isim|bence|benim[ck]i|oyum)\s+([{H}]+)",
                    rf"([{H}]+)\s+(?:olsun|olmal[ıi]|koyal[ıi]m|koyun|diyorum|derim|dedim|yazd[ıi]m|olur)\b"]
        def fiil_gibi(w, tek=False):
            """Listede olmayan "sayılmadı", "yazdım", "geliyor" gibi fiiller isim sanılmasın. "-di/-du" ile biten
            sözler (verdi, Ferdi) yalnızca küçük harfle yazıldıysa fiil sayılır; "Ferdi", "Hamdi" isimdir."""
            if sade(w) in izinli or (tek and w[:1].isupper()):
                return False      # büyük harfle tek başına yazılan söz isimdir ("Halim", "Selim")
            if re.search(r"(d[iu]m|t[iu]m|d[iu]k|t[iu]k|m[iu]s|yor|yorum|acak|ecek|mal[i]|mad[iu]|med[iu]|s[iu]n|"
                         r"yal[i]m|yel[i]m|koyal[i]m|diyel[i]m|verel[i]m)$",
                         sade(w)):
                return True
            return not tek and w[:1].islower() and re.search(r"(d[iu]|t[iu])$", sade(w)) is not None

        for kalip in kaliplar:
            for aday in re.findall(kalip, temiz, flags=re.IGNORECASE):
                if sade(aday) in ISIM_DOLGU or sade(aday) in ISIM_DEGIL or fiil_gibi(aday):
                    continue
                isim = isim_temizle(re.sub(r"(.)\1{2,}", r"\1", aday), "kurucu")
                if isim:
                    return isim, "isim"
        # cümlenin ortasında büyük harfle yazılmış tek bir isim ("Bence en güzeli Tony, çok havalı")
        buyukler = [w for i, w in enumerate(sozler) if i > 0 and w[0].isupper() and not w.isupper()
                    and sade(w) not in ISIM_DOLGU and sade(w) not in ISIM_DEGIL and not fiil_gibi(w)]
        if len(buyukler) == 1:
            isim = isim_temizle(buyukler[0], "kurucu")
            if isim:
                return isim, "isim"
        # listede olmayan tek kelimelik isim de sayılır ("Tony"); yasak, küfür ve sıradan söz değilse
        if len(kalan) == 1 and not fiil_gibi(kalan[0], tek=len(sozler) == 1):
            isim = isim_temizle(re.sub(r"(.)\1{2,}", r"\1", kalan[0]), "kurucu")
            if isim:
                return isim, "isim"
        # iki kelimenin ikisi de büyük harfle ve yasaklı ("Mustafa Kemal") ya da tek kelime ama olmuyor
        if (len(kalan) == 1 or (len(kalan) == 2 and all(w[0].isupper() for w in kalan))) \
                and isim_bicimi(" ".join(kalan)) and not any(fiil_gibi(w) or sade(w) in ISIM_DEGIL for w in kalan):
            return None, "uygunsuz"
        return None, "konu_disi"
    tekil = list(dict.fromkeys(kalan))                                       # "Yeşil yeşil" -> "Yeşil"
    if 1 <= len(tekil) <= 2:
        isim = isim_temizle(" ".join(tekil), kural)
        if isim:
            return isim, "isim"
        if isim_bicimi(" ".join(tekil)):
            return None, "uygunsuz"
    return None, "konu_disi"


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


def platform_dokumu(yorumlar, siniflar, hesap_adlari=(), isim=False, n=0):
    """Her platformun oyları ayrı ayrı: {"youtube": [...]/{isim: kişi}, "instagram": ...}. Video sonunda döküm için."""
    sonuc = {}
    for p in sorted({y.get("platform") for y in yorumlar if y.get("platform")}):
        alt = [y for y in yorumlar if y.get("platform") == p]
        sonuc[p] = say_isim(alt, siniflar, hesap_adlari)[0] if isim else say(alt, siniflar, n, hesap_adlari)[0]
    return sonuc


def gorunen_ad(yazar):
    """Videoda yazılacak kullanıcı adı: @ ve boşluk atılır, en çok 22 harf; küfürlü ya da linkli ad gösterilmez."""
    ad = re.sub(r"\s+", "", (yazar or "").lstrip("@"))[:22]
    if not ad or elenir_mi(ad) or kufurlu(re.sub(r"[._\d]+", " ", ad)):
        return None
    return ad


def fikir_sahipleri(yorumlar, siniflar, hesap_adlari=(), isim=False):
    """-> (ilk yazanlar, katılanlar). ilk yazanlar: {yol numarası ya da sade isim: görünen ad}, her fikri ilk yazan.
    katılanlar: {platform:yazar: görünen ad}, bu bölümde geçerli fikir ya da isim yazan herkes."""
    kendi = {h.lower() for h in hesap_adlari}
    ilk, katilan = {}, {}
    for y in sorted(yorumlar, key=lambda y: y.get("zaman") or ""):
        yazar = (y.get("yazar") or "").lower()
        if not yazar or yazar in kendi:
            continue
        sn = siniflar.get(y.get("id")) or {}
        anahtar = sade(sn["isim"]) if isim and sn.get("isim") else (str(sn["yol"]) if not isim and sn.get("yol") is not None else None)
        if anahtar is None:
            continue
        ad = gorunen_ad(y.get("yazar"))
        if ad:
            ilk.setdefault(anahtar, ad)
            katilan[f"{y['platform']}:{yazar}"] = ad
    return ilk, katilan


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
