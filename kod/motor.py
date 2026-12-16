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


def metin(sablon, d):
    return (sablon.replace("{kurucu}", d.get("kurucu") or "Kurucu").replace("{vadi}", d.get("vadi") or "vadi")
            .replace("{krallik}", d.get("krallik") or "krallık").replace("{unvan}", d.get("unvan") or "lider"))


def soru_hazirla(d, soru_id=None):
    """Bir sonraki soruyu seçer: Aşama 1'de sabit sıra, sonra koşulu tutanlar arasından zarla."""
    havuz = sorular()
    if soru_id is None:
        kullanilan = set(d["kullanilan_kartlar"])
        sirali = sorted([s for s in havuz.values() if s.get("asama") == d["asama"] and "sira" in s
                         and s["id"] not in kullanilan], key=lambda s: s["sira"])
        if sirali:
            soru_id = sirali[0]["id"]
        else:
            adaylar = [s for s in havuz.values() if s.get("asama", 1) <= d["asama"] and s["id"] not in kullanilan
                       and (s.get("asama", 1) == d["asama"]
                            or (s.get("tur") != "isim" and not any(x.get("asama_atla") for x in s["secenekler"])))]
            # Önce bu aşamanın soruları, yoksa önceki aşamalardan kalanlar
            uygun = [s for s in adaylar if s.get("asama", 1) == d["asama"] and kosul_tutuyor(s, d)] \
                or [s for s in adaylar if kosul_tutuyor(s, d)] \
                or [s for s in adaylar if s.get("asama", 1) == d["asama"]] or adaylar
            if not uygun:
                # Güvenlik ağı: havuz bittiyse oyun durmasın, bu aşamanın en eski sorusu yeniden sorulur
                # (aşama atlatan soru varsa o tekrar gelir ki oyun bir aşamada takılı kalmasın)
                eski = [k for k in d["kullanilan_kartlar"] if k in havuz and havuz[k].get("asama") == d["asama"]
                        and havuz[k].get("tur") != "isim"]
                ileri = [k for k in eski if any(x.get("asama_atla") for x in havuz[k]["secenekler"])]
                if d["asama"] < 6 and ileri:
                    eski = ileri
                if not eski:
                    raise RuntimeError("Kart havuzu bitti: veri/kartlar.json'a yeni soru eklenmeli.")
                uygun = [havuz[eski[int(zar(d, "tekrar") * min(len(eski), 5))]]]
            soru_id = sorted(uygun, key=lambda s: s["id"])[int(zar(d, "soru") * len(uygun))]["id"]
    s = havuz[soru_id]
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
    for alan, (alt, ust) in s.get("kosul", {}).items():
        deger = d.get("bolum", 0) - d.get("asama_basi", 0) if alan == "asama_bolum" else d.get(alan, 0)
        if not (alt <= deger <= ust):
            return False
    return True


def kazanani_uygula(d, soru_id, kazanan, oy_ozeti, isim=None):
    """Kazanan yolu durum dosyasına işler. Sonuç metnini ve sahne adını döndürür.
    İsim sorularında izleyicinin önerdiği isim 'isim' ile gelir; kimse yazmadıysa kazanan yedek seçenektir."""
    s = sorular()[soru_id]
    sec = s["secenekler"][kazanan if isim is None else 0]
    if isim and s.get("tur") == "isim":
        sec = dict(sec, etiket=isim, ayarla={s["alan"]: isim},
                   sonuc=s.get("isim_sonuc", "Artık adı {isim}.").replace("{isim}", isim))
        kazanan = isim
    etki, sonuc = dict(sec.get("etki", {})), sec.get("sonuc", "")
    zar_sonucu = None
    if "ihtimal" in sec:
        zar_sonucu = zar(d, "sonuc")
        dal = sec["ihtimal"]["basari"] if zar_sonucu < sec["ihtimal"]["oran"] else sec["ihtimal"]["basarisiz"]
        etki, sonuc = dal.get("etki", {}), dal["sonuc"]
        if dal.get("dost"):
            d["dostlar"].append(dal["dost"])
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
    d["gun"] += gun_artisi
    # Günlük tüketim: yiyecek ve su biter, sağlık düşer
    d["yiyecek"] = max(0, d["yiyecek"] - 1) if d["gun"] > 2 else d["yiyecek"]
    d["su"] = max(0, d["su"] - 1)
    if d["su"] == 0 or (d["yiyecek"] == 0 and d["gun"] > 3):
        d["saglik"] = max(0, d["saglik"] - 10)
        d["mutluluk"] = max(0, d["mutluluk"] - 5)
    if sec.get("asama_atla") and d["asama"] < 6:
        d["asama"] += 1
        d["asama_basi"] = d["bolum"]
    d["kullanilan_kartlar"].append(soru_id)
    sonuc = metin(sonuc, d)
    d["gecmis"].append({
        "bolum": d["bolum"], "soru": soru_id, "kazanan": kazanan, "etiket": metin(sec["etiket"], d),
        "oylar": oy_ozeti, "zar": zar_sonucu, "sonuc": sonuc,
    })
    return {"sonuc": sonuc, "sahne": sec.get("sahne", "genel"), "olay": sec.get("olay"), "etiket": metin(sec["etiket"], d),
            "zar": zar_sonucu}


def yeni_esik(d, cfg, kader=False):
    """Taban eşik ile son 3 bölümün ortalamasının %80'inden büyüğünü alır; artış bölüm başına en fazla %25
    (aşama değişince de eşik bir anda sıçramaz, tabana adım adım yaklaşır)."""
    taban = cfg["esikler"][str(d["asama"])]
    son = d["esik_gecmisi"][-3:]
    hedef = taban
    if son:
        hedef = max(taban, round(sum(son) / len(son) * cfg["esik_ortalama_payi"]))
    hedef = min(hedef, max(d["esik"] + 1, round(d["esik"] * (1 + cfg["esik_buyume_siniri"])))) if d["esik"] else hedef
    if kader:
        hedef = max(5, round(hedef * (1 - cfg["kader_esik_indirimi"])))
    return int(hedef)


def sonraki_yayin(cfg, simdi=None, dolu=()):
    """Türkiye saatine göre bir sonraki boş yayın saatini verir (dolu: zaten planlı zamanlar)."""
    tz = ZoneInfo(cfg["saat_dilimi"])
    simdi = simdi or datetime.now(tz)
    simdi = simdi.astimezone(tz) + timedelta(minutes=20)  # üretim ve yükleme payı
    dolu = {x for x in dolu}
    for gun in range(0, 8):
        tarih = (simdi + timedelta(days=gun)).date()
        for saat in cfg["yayin_saatleri"][str(tarih.weekday())]:
            sa, dk = map(int, saat.split(":"))
            an = datetime(tarih.year, tarih.month, tarih.day, sa, dk, tzinfo=tz)
            if an > simdi and an.isoformat() not in dolu:
                return an
    raise RuntimeError("Yayın saati bulunamadı")


def ozet_satiri(d):
    ad = d.get("kurucu") or "Bir insan"
    yer = d.get("vadi") or "Yorumistan'da"
    if d.get("vadi"):
        yer = f"{d['vadi']}'de"
    if d["bolum"] <= 1:
        return "Yorumistan'da ilk sabah."
    return f"Bölüm {d['bolum']} · {ad} {yer} {d['gun'] - 1} gündür {'yalnız' if d['nufus'] == 1 else 'bir arada'}."
