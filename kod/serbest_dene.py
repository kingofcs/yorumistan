"""Serbest istek deneme: oyunu değiştirmeden hakemi ve görsel çizimini dener (Actions > Serbest istek deneme)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor  # noqa: E402
import serbest  # noqa: E402

import os  # noqa: E402
_a = os.environ.get("GEMINI_API_KEY", "").strip()
print("Anahtar biçimi:", (_a[:3] + "…") if _a else "YOK", "uzunluk", len(_a))
_h = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
print("Cloudflare hesap kimliği uzunluk", len(_h), "boşluklu" if _h != _h.strip() else "temiz", "hex" if _h.strip().isalnum() else "hex değil")
print("Bulunan hesap kimliği uzunluk", len(serbest.cf_kimlik()[0]))
cfg = motor.ayarlar()
d = json.load(open(serbest.KOK / "veri" / "durum.json", encoding="utf-8"))
adaylar = [{"metin": "Barınak ve ufak bir ahır yapsın içinde küçük başlar olan", "begeni": 3, "yazar": "deneme"},
           {"metin": "araba alsın şehre gitsin", "begeni": 1, "yazar": "deneme2"},
           {"metin": "nehirden balık tutmak için bir sal yapsın", "begeni": 2, "yazar": "deneme3"}]
olay = serbest.hakem(d, cfg, adaylar, ["Ateş yak", "Barınak yap", "Avlan"])
print("HAKEM:", json.dumps(olay, ensure_ascii=False, indent=1))
if olay:
    try:
        veri = serbest.jpg_yap(serbest.nano_banana(cfg, olay["sahne_tarifi"], d))
        print("Görsel: Nano Banana")
    except Exception as e:  # noqa: BLE001
        print("Nano Banana olmadı:", str(e)[:150])
        veri = serbest.jpg_yap(serbest.flux(olay["sahne_tarifi"] + ". No people, no faces."))
        print("Görsel: Cloudflare FLUX")
    print("GÖRSEL KONTROLÜ:", serbest.gorsel_uygun_mu(cfg, veri))
    Path("deneme").mkdir(exist_ok=True)
    Path("deneme/serbest-deneme.jpg").write_bytes(veri)
    print("Görsel çizildi:", len(veri), "bayt")
    # kalıcılık: durum.json'a yazılmaz, sadece bu denemenin kopyasında
    print("\nKALICI:", olay["kalici"], olay["anahtar"])
    serbest.kalici_yap(d, cfg, olay, print)
    print("Binalar:", d["binalar"], "dostlar:", d.get("dostlar"))
    ikinci = serbest.sec(d, cfg, adaylar, ["Ateş yak", "Barınak yap", "Avlan"], print)
    print("Aynı yorumlarla ikinci seçim:", ikinci and (ikinci["baslik"], ikinci["kalici"], ikinci["anahtar"]))
# hazır görseli olmayan bir yapı: sahne nesnesi çizilebiliyor mu?
yol = serbest.nesne_ciz(d, cfg, "gozcu-kulesi", "a small wooden watchtower with a ladder and a thatched roof", print)
print("Yeni nesne:", yol)
if yol:
    Path("deneme").mkdir(exist_ok=True)
    Path("deneme/nesne-gozcu-kulesi.png").write_bytes(Path(yol).read_bytes())
