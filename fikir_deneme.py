"""Fikir gruplamasını örnek yorumlarla dener. Hiçbir şey paylaşmaz.

  python kod/fikir_deneme.py          -> ANTHROPIC_API_KEY varsa yapay zekâyla, yoksa kelime eşleştirmesiyle
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fikirler  # noqa: E402
import motor  # noqa: E402
import oylar as oy  # noqa: E402

ORNEK_YOL = [
    "ateş yaksın bence", "ATEŞŞŞ", "odun toplayıp ateş yapsın", "çakmaktaşıyla ateş yaksın ısınsın",
    "kamp ateşi şart", "ateş yak kurtlar gelmesin 🔥", "isinsin artik usudu", "ateş yaksın sonra barınak",
    "barınak yapsın", "dallardan kulübe yapsın", "mağara bulsun orda uyusun", "sığınak lazım yağmur yağacak",
    "çadır kursun", "kendine bi yuva yapsın", "ağaç dallarıyla ev yapsın", "avlansın açtır",
    "balık tutsun nehirden", "meyve toplasın", "tavşan avlasın", "yiyecek bulsun önce",
    "devamı ne zaman", "çok güzel olmuş bu seri", "@ahmet bak buna", "taksi çağırsın eve gitsin",
    "pizza söylesin", "uçakla kaçsın", "kendini öldürsün", "takip edene takip www.ornek.com",
    "amk ne saçma", "ilk", "bu oyunu ben de oynamak istiyorum", "telefonla yardım çağırsın",
    "uyusun sadece", "ateş", "barınak", "avlan", "2", "bence ateş ama önce barınak lazım aslında",
    "yemek bulsun yoksa ölür", "kurtlara karşı ateş yaksın",
]
ORNEK_ISIM = ["Kerem", "bence adı Deniz olsun", "kerem olsun", "Ilgaz", "Arda!!", "deniz", "Batu",
              "yarrak", "çok güzel video", "Kerem Kerem", "adı Toprak olsun", "Mehmet", "Atlas", "atlas olsun"]


def goster(soru, yorumlar, sonuc):
    print(f"\nSORU: {soru['soru']}")
    if soru.get("tur") == "isim":
        sayi, kisi = oy.say_isim(yorumlar, sonuc)
        print(f"{kisi} kişi isim önerdi:", dict(sorted(sayi.items(), key=lambda x: -x[1])))
    else:
        sayi, kisi, _ = oy.say(yorumlar, sonuc, len(soru["yollar"]))
        print(f"{kisi} kişi fikir yazdı:", dict(zip(soru["secenekler"], sayi)))
    for y in yorumlar:
        s = sonuc[y["id"]]
        ne = s.get("isim") or (soru["secenekler"][s["yol"]] if s.get("yol") is not None else "-")
        print(f"  {y['metin'][:42]:<44} {s['tur']:<10} {ne:<14} {s.get('fikir', '')} [{s['kaynak']}]")


def main():
    d = motor.durum_oku()
    d["kurucu"] = "Kerem"
    cfg = motor.ayarlar()
    for soru_id, ornek in (("ilk_gece", ORNEK_YOL), ("uyanis", ORNEK_ISIM)):
        soru = motor.soru_hazirla(d, soru_id)
        yorumlar = [{"id": f"y{k}", "platform": "instagram", "yazar": f"izleyici{k}", "metin": m,
                     "zaman": f"2026-12-14T10:{k:02d}"} for k, m in enumerate(ornek)]
        sonuc = fikirler.Siniflayici(cfg, {}, print).siniflandir(soru, yorumlar, {})
        goster(soru, yorumlar, sonuc)


if __name__ == "__main__":
    main()
