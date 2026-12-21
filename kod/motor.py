"""Yorumistan oyun motoru: durum dosyası, soru seçimi, kazananı uygulama, eşik ve yayın saatleri."""
import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

KOK = Path(__file__).resolve().parent.parent
DURUM = KOK / "veri" / "durum.json"
KARTLAR = KOK / "veri" / "kartlar.json"
AYARLAR = KOK / "ayarlar.json"

SINIRLAR = {"saglik": (0, 100), "mutluluk": (0, 100)}
ASAMA_ADI = {1: "Yalnız", 2: "Kamp", 3: "Köy", 4: "Kasaba", 5: "Şehir", 6: "Ülke"}


def oku(yol):
    return json.loads(Path(yol).read_text(encoding="utf-8"))


def yaz(yol, veri):
    Path(yol).write_text(json.dumps(veri, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def durum_oku():
    return oku(DURUM)


def durum_yaz(d):
    yaz(DURUM, d)


def ayarlar():
    return oku(AYARLAR)


def sorular():
    return {s["id"]: s for s in oku(KARTLAR)["sorular"]}


def zar(d, etiket):
    """Kayıtlı tohumla atılan, sonradan kontrol edilebilir zar (0-1)."""
    r = random.Random(f"{d['zar_tohumu']}:{d['bolum']}:{etiket}")
    return r.random()


SESLI = "aeıioöuüAEIOÖUÜİâîû"


def ek(ad, tur):
    """Türkçe ek: ek("Kerem", "de") -> "Kerem'de", ek("Kuzeyyurt", "de") -> "Kuzeyyurt'ta"."""
    if not ad:
        return ad
    son_sesli = next((h for h in reversed(ad.lower()) if h in SESLI.lower()), "e")
    kalin = son_sesli in "aıouâû"
    sert = ad[-1].lower() in "fstkçşhp"
    biter_sesli = ad[-1] in SESLI
    if tur == "de":
        return f"{ad}'{'t' if sert else 'd'}{'a' if kalin else 'e'}"
    if tur == "den":
        return f"{ad}'{'t' if sert else 'd'}{'a' if kalin else 'e'}n"
    if tur == "e":
        return f"{ad}'{'y' if biter_sesli else ''}{'a' if kalin else 'e'}"
    return ad


def metin(sablon, d):
    return (sablon.replace("{kurucu}", d.get("kurucu") or "Kurucu").replace("{vadi}", d.get("vadi") or "vadi")
            .replace("{krallik}", d.get("krallik") or "krallık").replace("{unvan}", d.get("unvan") or "lider")
            .replace("{rakip}", d.get("aktif_rakip") or "komşu krallık")
            .replace("{son_sehir}", (d.get("dunya", {}).get("topraklar") or [{}])[-1].get("sehir", "yeni şehir")))


def soru_hazirla(d, soru_id=None):
    """Bir sonraki soruyu seçer: Aşama 1'de sabit sıra, sonra koşulu tutanlar arasından zarla."""
    havuz = sorular()
    if soru_id is None and d.get("zorunlu_soru") in havuz:
        soru_id = d.pop("zorunlu_soru")
    if soru_id is None:
        kullanilan = set(d["kullanilan_kartlar"])
        havuz_secilir = {k: v for k, v in havuz.items() if not v.get("ozel")}
        sirali = sorted([s for s in havuz_secilir.values() if s.get("asama") == d["asama"] and "sira" in s
                         and s["id"] not in kullanilan and kosul_tutuyor(s, d)], key=lambda s: s["sira"])
        if sirali:
            soru_id = sirali[0]["id"]
        else:
            adaylar = [s for s in havuz_secilir.values() if s.get("asama", 1) <= d["asama"] and s["id"] not in kullanilan
                       and (s.get("asama", 1) == d["asama"]
                            or (s.get("tur") != "isim" and not any(x.get("asama_atla") for x in s["secenekler"])))]
            # Önce bu aşamanın soruları, yoksa önceki aşamalardan kalanlar
            uygun = [s for s in adaylar if s.get("asama", 1) == d["asama"] and kosul_tutuyor(s, d)] \
                or [s for s in adaylar if kosul_tutuyor(s, d)] \
                or [s for s in adaylar if s.get("asama", 1) == d["asama"]] or adaylar
            if not uygun:
                # Güvenlik ağı: havuz bittiyse oyun durmasın, bu aşamanın en eski sorusu yeniden sorulur
                # (aşama atlatan soru varsa o tekrar gelir ki oyun bir aşamada takılı kalmasın)
                eski = [k for k in d["kullanilan_kartlar"] if k in havuz_secilir and havuz[k].get("asama") == d["asama"]
                        and havuz[k].get("tur") != "isim"]
                eski = [k for k in eski if kosul_tutuyor(havuz[k], d)] or eski
                ileri = [k for k in eski if any(x.get("asama_atla") for x in havuz[k]["secenekler"])]
                if d["asama"] < 6 and ileri:
                    eski = ileri
                if not eski:
                    raise RuntimeError("Kart havuzu bitti: veri/kartlar.json'a yeni soru eklenmeli.")
                uygun = [havuz[eski[int(zar(d, "tekrar") * min(len(eski), 5))]]]
            soru_id = sorted(uygun, key=lambda s: s["id"])[int(zar(d, "soru") * len(uygun))]["id"]
    s = havuz[soru_id]
    dunya_hazirla(d)
    if s.get("rakip"):
        d["aktif_rakip"] = rakip_sec(d, s["rakip"], soru_id)
    return {
        "id": s["id"],
        "baslik": s["baslik"],
        "soru": metin(s["soru"], d),
        "tur": s.get("tur", "yol"),
        "isim_kurali": s.get("isim_kurali"),
        "secenekler": [metin(x["etiket"], d) for x in s["secenekler"]],
        "kelimeler": [x.get("kelimeler", []) for x in s["secenekler"]],
        "yollar": [{"etiket": metin(x["etiket"], d), "aciklama": metin(x.get("aciklama", x["etiket"]), d),
                    "kelimeler": x.get("kelimeler", [])} for x in s["secenekler"]],
    }


def kosul_tutuyor(s, d):
    """kosul: {"alan": [alt, ust]}. Özel alan "asama_bolum": bu aşamada geçen bölüm sayısı."""
    if s.get("rakip") and not rakip_sec(d, s["rakip"], s["id"]):
        return False
    for alan, (alt, ust) in s.get("kosul", {}).items():
        if alan == "asama_bolum":
            deger = d.get("bolum", 0) - d.get("asama_basi", 0)
        elif alan == "ordu":
            deger = ordu_gucu(d)
        elif alan == "savas_ara":       # son savaştan bu yana geçen bölüm
            deger = 999 if d.get("savas") is None and "son_savas" not in d else (
                -1 if d.get("savas") else d.get("bolum", 0) - d["son_savas"])
        elif alan.startswith("dost:"):      # dost:Köpek -> o dost varsa 1
            deger = 1 if alan[5:] in (d.get("dostlar") or []) else 0
        elif alan.startswith("iliski:"):
            deger = d.get("dunya", {}).get("krallar", {}).get(alan[7:], {}).get("iliski", 0)
        else:
            deger = d.get(alan, 0)
        if not (alt <= deger <= ust):
            return False
    return True


# ------------------------------------------------------------------ dünya: komşu krallıklar, ordu, savaş

def dunya_hazirla(d):
    """Kasaba aşamasından itibaren komşu krallıkları (veri/krallik.json) durum dosyasına ekler."""
    if d.get("dunya") or d.get("asama", 1) < 4:
        return d.get("dunya")
    yol = KOK / "veri" / "krallik.json"
    if not yol.exists():
        return None
    d["dunya"] = {"krallar": {k["ad"]: {"iliski": k["iliski"], "ordu": k["ordu"], "sehirler": list(k["sehirler"])}
                              for k in oku(yol)["krallar"]},
                  "topraklar": [], "kayiplar": []}
    return d["dunya"]


def ordu_gucu(d):
    """Bizim ordunun gücü: nüfus, surlar, demirci, silahlar ve kararlardan gelen eğitim."""
    b = set(d.get("binalar", []))
    g = min(60, d.get("nufus", 1) * 0.6) + 15 * ("sur" in b) + 10 * ("demirci" in b) \
        + 5 * ("mizrak" in d.get("esyalar", [])) + d.get("ordu_bonus", 0) + 4 * len(d.get("dunya", {}).get("topraklar", []))
    return int(max(1, g))


def rakip_sec(d, kural, kart_id=None):
    """kural: krallık adı, "en_dusman", "en_dost", "rastgele" ya da "savas" (süren savaşın rakibi).
    Seçilen rakip soru hazırlanırken d["aktif_rakip"]e yazılır; sonuç da aynı rakiple işlenir."""
    dunya = d.get("dunya") or dunya_hazirla(d)
    if not dunya:
        return None
    if kural == "savas":
        return (d.get("savas") or {}).get("rakip")
    adaylar = {a: k for a, k in dunya["krallar"].items() if k["sehirler"] or kural != "en_dusman"}
    if kural in dunya["krallar"]:
        return kural
    if not adaylar:
        return None
    if kural == "en_dusman":
        return min(adaylar, key=lambda a: (adaylar[a]["iliski"], a))
    if kural == "en_dost":
        return max(adaylar, key=lambda a: (adaylar[a]["iliski"], a))
    sirali = sorted(adaylar)
    return sirali[int(zar(d, f"rakip:{kart_id}") * len(sirali))]


def savas_orani(d, ihtimal):
    """Savaşı kazanma ihtimali: bizim ordu (+hazırlık) ile rakibin ordusu karşılaştırılır; %20-%85 arası."""
    s = d.get("savas") or {}
    rakip = (d.get("dunya") or {}).get("krallar", {}).get(s.get("rakip") or d.get("aktif_rakip"), {})
    biz = ordu_gucu(d) + s.get("bonus", 0)
    onlar = max(1, rakip.get("ordu", 40))
    return max(0.2, min(0.85, biz / (biz + onlar) + ihtimal.get("ek", 0)))


def ek_uygula(d, x):
    """Seçeneklerin ve zar dallarının dünya ile ilgili ekleri. Dönen: videoda harita gösterilsin mi."""
    dunya = d.get("dunya") or {}
    rakip = d.get("aktif_rakip")
    harita = False
    for ad, deger in (x.get("iliski") or {}).items():
        ad = rakip if ad == "{rakip}" else ad
        k = dunya.get("krallar", {}).get(ad)
        if k:
            k["iliski"] = max(-100, min(100, k["iliski"] + deger))
    if x.get("ordu"):
        d["ordu_bonus"] = d.get("ordu_bonus", 0) + x["ordu"]
    if x.get("savas_baslat") and rakip:
        d["savas"] = {"rakip": rakip, "bonus": 0, "basladi": d.get("bolum", 0)}
        harita = True
    if x.get("savas_bonus") and d.get("savas"):
        d["savas"]["bonus"] += x["savas_bonus"]
    if x.get("fetih"):
        r = (d.get("savas") or {}).get("rakip") or rakip
        k = dunya.get("krallar", {}).get(r)
        if k and k["sehirler"]:
            sehir = k["sehirler"].pop(0)
            dunya["topraklar"].append({"sehir": sehir, "kimden": r, "bolum": d.get("bolum", 0)})
            k["ordu"] = max(10, k["ordu"] - 15)
            k["iliski"] = max(-100, k["iliski"] - 30)
            d["nufus"] = d.get("nufus", 1) + 15
        harita = True
    if x.get("kayip"):
        if dunya.get("topraklar"):
            t = dunya["topraklar"].pop()
            dunya["krallar"].get(t["kimden"], {}).get("sehirler", []).insert(0, t["sehir"])
            dunya.setdefault("kayiplar", []).append(t["sehir"])
        else:
            d["nufus"] = max(1, d.get("nufus", 1) - 5)
        harita = True
    if x.get("yeni_nesil"):           # varis tahta çıkıyor: eski lider tarihe yazılır, yeni lider 20 yaşında
        d.setdefault("eski_kurucular", []).append({"ad": d.get("kurucu"), "yil": takvim(d)["yil"],
                                                    "bolum": d.get("bolum", 0)})
        d["nesil"] = d.get("nesil", 1) + 1
        d["dogum_yili"] = takvim(d)["yil"] - BASLANGIC_YASI
        d.pop("varis_soruldu", None)
    if x.get("savas_bitir"):
        d["savas"] = None
        d["son_savas"] = d.get("bolum", 0)
    if x.get("sonraki"):
        d["zorunlu_soru"] = x["sonraki"]
    return harita


def kazanani_uygula(d, soru_id, kazanan, oy_ozeti, isim=None):
    """Kazanan yolu durum dosyasına işler. Sonuç metnini ve sahne adını döndürür.
    İsim sorularında izleyicinin önerdiği isim 'isim' ile gelir; kimse yazmadıysa kazanan yedek seçenektir."""
    s = sorular()[soru_id]
    sec = s["secenekler"][kazanan if isim is None else 0]
    if isim and s.get("tur") == "isim" and sec.get("yeni_nesil"):
        # aynı isim seçilirse hanedan sırası: Kerem -> Kerem II -> Kerem III
        kok = lambda a: (a or "").split(" ")[0]  # noqa: E731
        ayni = [k["ad"] for k in d.get("eski_kurucular", [])] + [d.get("kurucu")]
        say = sum(1 for a in ayni if kok(a) == isim)
        if say:
            isim = f"{isim} {['', 'II', 'III', 'IV', 'V', 'VI', 'VII'][min(say, 6)]}"
    if isim and s.get("tur") == "isim":
        sec = dict(sec, etiket=isim, ayarla={s["alan"]: isim},
                   sonuc=s.get("isim_sonuc", "Artık adı {isim}.").replace("{isim}", isim))
        kazanan = isim
    etki, sonuc = dict(sec.get("etki", {})), sec.get("sonuc", "")
    zar_sonucu = None
    if "ihtimal" in sec:
        zar_sonucu = zar(d, "sonuc")
        oran = sec["ihtimal"]["oran"]
        if oran == "savas":
            oran = savas_orani(d, sec["ihtimal"])
        dal = sec["ihtimal"]["basari"] if zar_sonucu < oran else sec["ihtimal"]["basarisiz"]
        etki, sonuc = dal.get("etki", {}), dal["sonuc"]
        if dal.get("dost"):
            d["dostlar"].append(dal["dost"])
    else:
        dal = {}
    harita = s["id"].startswith("tanisma")       # harita: tanışmada, savaş başlarken ve toprak el değiştirince
    harita = ek_uygula(d, sec) or harita
    harita = ek_uygula(d, dal) or harita
    for alan, deger in etki.items():
        d[alan] = d.get(alan, 0) + deger
        if alan in SINIRLAR:
            d[alan] = max(SINIRLAR[alan][0], min(SINIRLAR[alan][1], d[alan]))
        elif d[alan] < 0:
            d[alan] = 0
    for alan, deger in sec.get("ayarla", {}).items():
        d[alan] = deger
    if sec.get("bina"):
        d["binalar"].append(sec["bina"])
    if sec.get("esya"):
        d["esyalar"].append(sec["esya"])
    if sec.get("dost"):
        d["dostlar"].append(sec["dost"])
    gun_artisi = sec.get("gun", 1)
    onceki_takvim = takvim(d)
    d["gun"] += gun_artisi
    # Günlük tüketim: yiyecek ve su biter, sağlık düşer. Kurulan yapılar üretir:
    # kuyu/yağmur kabı su, tarla/ahır/değirmen/pazar/liman yiyecek verir (köy büyüdükçe kendi kendine yeter).
    binalar = set(d["binalar"])
    su_uret = bool(binalar & {"kuyu", "yagmur-kabi"}) or d["asama"] >= 3
    yemek_uret = len(binalar & {"tarla", "ahir", "degirmen", "pazar", "liman", "kurutma"})
    kis = takvim(d)["mevsim"] == "Kış" and "kurutma" not in binalar and d["asama"] <= 3
    d["yiyecek"] = max(0, d["yiyecek"] - 1 - kis + min(2, yemek_uret)) if d["gun"] > 2 else d["yiyecek"]
    d["su"] = max(0, d["su"] - (0 if su_uret or (d["asama"] == 2 and d["gun"] % 2) else 1))
    if d["su"] == 0 or (d["yiyecek"] == 0 and d["gun"] > 3):
        d["saglik"] = max(0, d["saglik"] - (10 if d["asama"] == 1 else 6))
        d["mutluluk"] = max(0, d["mutluluk"] - (5 if d["asama"] == 1 else 3))
    elif d["saglik"] < 60:
        d["saglik"] += 3          # yiyecek ve su varsa yavaş yavaş toparlanır
    d["ek_olaylar"] = takvim_olaylari(d, onceki_takvim, s) + durum_sonuclari(d, s)
    if s.get("ozel"):             # kriz ya da sürpriz kartı cevaplandı: kriz kapanır
        d.pop("kriz", None)
    if sec.get("asama_atla") and d["asama"] < 6:
        d["asama"] += 1
        d["asama_basi"] = d["bolum"]
    d["kullanilan_kartlar"].append(soru_id)
    sonuc = metin(sonuc, d)
    d["gecmis"].append({
        "bolum": d["bolum"], "soru": soru_id, "kazanan": kazanan, "etiket": metin(sec["etiket"], d),
        "oylar": oy_ozeti, "zar": zar_sonucu, "sonuc": sonuc,
    })
    return {"sonuc": sonuc, "sahne": dal.get("sahne") or sec.get("sahne", "genel"), "olay": dal.get("olay") or sec.get("olay"),
            "harita": harita, "etiket": metin(sec["etiket"], d),
            "zar": zar_sonucu}


# ------------------------------------------------------------------ takvim ve yaş

YIL_GUN = 28                      # bir Yorumistan yılı 28 gün: her mevsim 7 gün (günde bir bölümle ~3-4 hafta)
MEVSIMLER = ["İlkbahar", "Yaz", "Sonbahar", "Kış"]
BASLANGIC_YASI = 20
VARIS_YASI = 36                   # kurucu bu yaşa gelince varis seçilir (yaklaşık 350. bölüm)


def takvim(d):
    g = max(1, d.get("gun", 1)) - 1
    return {"yil": g // YIL_GUN + 1, "mevsim": MEVSIMLER[(g % YIL_GUN) // (YIL_GUN // 4)]}


def kurucu_yasi(d):
    """Kurucunun yaşı: her Yorumistan yılında bir yaş büyür. Varis gelince yeni liderin yaşı 20'den başlar."""
    return takvim(d)["yil"] - d.get("dogum_yili", 1 - BASLANGIC_YASI)


def takvim_olaylari(d, onceki, kart):
    """Yeni yıl, yeni mevsim ve yaş: videoda söylenecek kısa cümleler; yıldönümü ve varis soruları."""
    simdi, olan = takvim(d), []
    kurucu = d.get("kurucu") or "Kurucu"
    if simdi["yil"] > onceki["yil"]:
        olan.append(f"Yorumistan'ın {simdi['yil']}. yılı başladı! {kurucu} artık {kurucu_yasi(d)} yaşında.")
        if not d.get("zorunlu_soru") and not kart.get("ozel") and d.get("bolum", 0) > 5:
            d["zorunlu_soru"] = "yildonumu"
    elif simdi["mevsim"] != onceki["mevsim"]:
        olan.append({"İlkbahar": "Karlar eridi, ilkbahar geldi.", "Yaz": "Yaz geldi, günler uzadı.",
                     "Sonbahar": "Yapraklar sarardı, sonbahar geldi.",
                     "Kış": "Kış geldi! Yiyecekler daha çabuk tükenecek."}[simdi["mevsim"]])
    if kurucu_yasi(d) >= VARIS_YASI and d.get("asama", 1) >= 3 and not d.get("varis_soruldu") \
            and not d.get("zorunlu_soru") and not kart.get("ozel"):
        d["varis_soruldu"] = True
        d["zorunlu_soru"] = "varis_secimi"
        olan.append(f"{kurucu} yaşlanıyor. Krallığın geleceğini düşünme vakti.")
    return olan


def durum_sonuclari(d, kart):
    """Sağlık ve mutluluk çubukları sonuç doğurur. Dönen: videoda ve anlatımda söylenecek kısa cümleler.
    - Sağlık sıfırlanırsa kurucu yatağa düşer: bir sonraki soru zorunlu olarak 'kriz_hasta' kartıdır.
    - Mutluluk çok düşerse insanlar göç eder; sıfırlanırsa (köy ve sonrası) 'kriz_huzursuz' kartı gelir.
    - Mutluluk çok yüksekse (kamp ve sonrası) haberi duyan yeni insanlar gelir."""
    olan = []
    kurucu = d.get("kurucu") or "Kurucu"
    if kart.get("ozel"):          # kriz kartının kendisi yeni bir kriz açmaz
        return olan
    if d["saglik"] <= 0 and not d.get("kriz") and not d.get("zorunlu_soru"):
        d["kriz"] = "hasta"
        d["zorunlu_soru"] = "kriz_hasta"
        olan.append(f"Ama {kurucu} ağır hastalandı ve yatağa düştü!")
        return olan
    nufus = d.get("nufus", 1)
    if d["mutluluk"] <= 15 and nufus > 3:
        giden = max(1, min(nufus, 200) // 8)
        d["nufus"] = nufus - giden
        olan.append(f"Mutsuz olan {giden} kişi vadiyi terk etti.")
        if d["mutluluk"] <= 0 and d["asama"] >= 3 and not d.get("kriz") and not d.get("zorunlu_soru"):
            d["kriz"] = "huzursuz"
            d["zorunlu_soru"] = "kriz_huzursuz"
            olan.append("Halk meydanda toplanıyor, öfkeliler!")
    elif d["mutluluk"] >= 85 and d["asama"] >= 2 and d.get("bolum", 0) - d.get("son_gelen", -99) >= 5:
        d["son_gelen"] = d.get("bolum", 0)
        gelen = 1 + min(nufus, 200) // 10       # büyüme sınırlı: en çok 21 kişi
        d["nufus"] = nufus + gelen
        olan.append(f"Mutluluğu duyan {gelen} kişi daha vadiye geldi.")
    return olan


BINA_UNVANI = {"cadir": "bekçisi", "kurutma": "aşçısı", "yagmur-kabi": "su bekçisi", "kuyu": "kuyucusu",
               "kulube": "marangozu", "tarla": "çiftçisi", "ahir": "çobanı", "degirmen": "değirmencisi",
               "kopru-ahsap": "köprü ustası", "ev": "ustası", "pazar": "pazar ağası", "demirci": "demircisi",
               "kopru-tas": "taş ustası", "sur": "sur komutanı", "liman": "liman reisi", "bayrak": "sancaktarı"}


def yorumcu_say(d, katilanlar):
    """katilanlar: {anahtar: görünen ad}. En çok bölümde fikir yazanları tutar (köylü adları için)."""
    y = d.setdefault("yorumcular", {})
    for anahtar, ad in katilanlar.items():
        k = y.setdefault(anahtar, {"ad": ad, "bolum": 0})
        k["ad"], k["bolum"] = ad, k["bolum"] + 1
    if len(y) > 400:
        for anahtar, _ in sorted(y.items(), key=lambda x: x[1]["bolum"])[:len(y) - 400]:
            y.pop(anahtar)


def koylu_unvani(d, bina, en_az_bolum=2):
    """Yeni bir yapı kurulunca en sadık yorumculardan biri onun ustası olur. Dönen: kısa cümle ya da None."""
    unvan = BINA_UNVANI.get(bina)
    if not unvan or d.get("asama", 1) < 2:
        return None
    verilen = {k["anahtar"] for k in d.get("koyluler", [])}
    adaylar = [(a, v) for a, v in d.get("yorumcular", {}).items() if a not in verilen and v["bolum"] >= en_az_bolum]
    if not adaylar:
        return None
    anahtar, v = sorted(adaylar, key=lambda x: (-x[1]["bolum"], x[0]))[0]
    d.setdefault("koyluler", []).append({"anahtar": anahtar, "ad": v["ad"], "unvan": unvan, "bina": bina,
                                         "bolum": d.get("bolum", 0)})
    yer = {1: "Vadinin", 2: "Kampın", 3: "Köyün", 4: "Kasabanın", 5: "Şehrin"}.get(d["asama"], "Ülkenin")
    return f"{yer} yeni {unvan}: @{v['ad']}!"


def surpriz(d, cfg):
    """Yorumdan bağımsız sürpriz olay (veri/olaylar.json). Zarla, arada bir. Dönen: olay ya da None."""
    ayar = cfg.get("surpriz", {})
    if not ayar.get("acik", True) or d.get("kriz") or d.get("zorunlu_soru") or d["bolum"] < ayar.get("ilk_bolum", 4):
        return None
    son = d.get("son_surpriz", -99)
    if d["bolum"] - son < ayar.get("en_az_ara", 3) or zar(d, "surpriz") >= ayar.get("ihtimal", 0.18):
        return None
    yol = KOK / "veri" / "olaylar.json"
    if not yol.exists():
        return None
    gorulen = set(d.get("gorulen_surprizler", []))
    havuz = [o for o in oku(yol)["olaylar"] if o["asama"][0] <= d["asama"] <= o["asama"][1]]
    taze = [o for o in havuz if o["id"] not in gorulen] or havuz
    if not taze:
        return None
    o = sorted(taze, key=lambda o: o["id"])[int(zar(d, "surpriz_sec") * len(taze))]
    for alan, deger in o.get("etki", {}).items():
        d[alan] = d.get(alan, 0) + deger
        d[alan] = max(SINIRLAR[alan][0], min(SINIRLAR[alan][1], d[alan])) if alan in SINIRLAR else max(0, d[alan])
    if o.get("dost"):
        d["dostlar"].append(o["dost"])
    if o.get("sonraki_soru"):
        d["zorunlu_soru"] = o["sonraki_soru"]
    d["son_surpriz"] = d["bolum"]
    d.setdefault("gorulen_surprizler", []).append(o["id"])
    return {"id": o["id"], "metin": metin(o["metin"], d), "olay": o.get("olay")}


def yeni_esik(d, cfg, kader=False):
    """Taban eşik ile son 3 bölümün ortalamasının %80'inden büyüğünü alır; artış bölüm başına en fazla %25
    (aşama değişince de eşik bir anda sıçramaz, tabana adım adım yaklaşır)."""
    taban = cfg["esikler"][str(d["asama"])]
    tavan = (cfg.get("esik_tavan") or {}).get(str(d["asama"]))
    son = d["esik_gecmisi"][-3:]
    hedef = taban
    if son:
        hedef = max(taban, round(sum(son) / len(son) * cfg["esik_ortalama_payi"]))
    hedef = min(hedef, max(d["esik"] + 1, round(d["esik"] * (1 + cfg["esik_buyume_siniri"])))) if d["esik"] else hedef
    if kader:
        hedef = max(min(taban, 3), round(hedef * (1 - cfg["kader_esik_indirimi"])))
    if tavan:                       # katılım düşükken eşik tavanı geçmez (ayarlar > esik_tavan)
        hedef = min(hedef, tavan)
    return int(hedef)


def sonraki_yayin(cfg, simdi=None, dolu=()):
    """Türkiye saatine göre bir sonraki boş yayın saatini verir (dolu: zaten planlı zamanlar)."""
    tz = ZoneInfo(cfg["saat_dilimi"])
    simdi = simdi or datetime.now(tz)
    simdi = simdi.astimezone(tz) + timedelta(minutes=20)  # üretim ve yükleme payı
    dolu = {x for x in dolu}
    for gun in range(0, 8):
        tarih = (simdi + timedelta(days=gun)).date()
        # ayarlar.json > yayin_istisna: belirli bir gün için normal saatlerin yerine geçer (ör. {"2026-12-21": ["20:30"]})
        saatler = cfg.get("yayin_istisna", {}).get(tarih.isoformat()) or cfg["yayin_saatleri"][str(tarih.weekday())]
        for saat in saatler:
            sa, dk = map(int, saat.split(":"))
            an = datetime(tarih.year, tarih.month, tarih.day, sa, dk, tzinfo=tz)
            if an > simdi and an.isoformat() not in dolu:
                return an
    raise RuntimeError("Yayın saati bulunamadı")


def ozet_satiri(d):
    ad = d.get("kurucu") or "Bir insan"
    yer = d.get("vadi") or "Yorumistan'da"
    if d.get("vadi"):
        yer = ek(d["vadi"], "de")
    if d["bolum"] <= 1:
        return "Yorumistan'da ilk sabah."
    return f"Bölüm {d['bolum']} · {ad} {yer} {d['gun'] - 1} gündür {'yalnız' if d['nufus'] == 1 else 'bir arada'}."
