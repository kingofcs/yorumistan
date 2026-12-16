"""Yorumistan tarihi: oyunun durumundan tek dosyalık bir web sayfası üretir.

  python kod/tarih.py site     -> site/index.html (ve harita varsa içine gömülü)

Saatlik iş akışı bu sayfayı Cloudflare Pages'e (CLOUDFLARE_API_TOKEN ve CLOUDFLARE_ACCOUNT_ID
tanımlıysa; adres <proje>.pages.dev) ya da GitHub Pages'e (TARIH_TOKEN tanımlıysa; ayrı bir herkese
açık yorumistan-tarih deposu) yayınlar. Sayfa sadece içerik değişince yeniden yayınlanır.
Sayfada: krallığın künyesi, son kararlar, onur listesi (usta olan yorumcular), en sadık
yorumcular, eski liderler ve komşu krallıklar.
"""
import base64
import html
import io
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor  # noqa: E402

ASAMA_ADI = {1: "Yalnız", 2: "Kamp", 3: "Köy", 4: "Kasaba", 5: "Şehir", 6: "Ülke"}
e = html.escape


def _harita_base64(d):
    if not d.get("dunya"):
        return None
    try:
        import sehir
        img = sehir.harita_ciz(d).convert("RGB")
        b = io.BytesIO()
        img.save(b, "JPEG", quality=86)
        return base64.b64encode(b.getvalue()).decode()
    except Exception as hata:  # noqa: BLE001  harita çizilemezse sayfa yine çıkar
        print("harita çizilemedi:", hata)
        return None


def sayfa(d, cfg):
    tk = motor.takvim(d)
    ad = d.get("krallik") or d.get("vadi") or "Yorumistan"
    kurucu = d.get("kurucu") or "Henüz isimsiz kurucu"
    unvan = f"{d['unvan']} " if d.get("unvan") else ""
    linkler = cfg.get("tarih_sayfasi", {}).get("linkler", {})
    gecmis = [g for g in d.get("gecmis", []) if g.get("sonuc")]
    satirlar = []
    for g in reversed(gecmis[-60:]):
        ek = "".join(f'<div class="ek">{e(x)}</div>' for x in g.get("ek") or [])
        sahip = f'<div class="sahip">Fikri ilk yazan: @{e(g["fikir_sahibi"])}</div>' if g.get("fikir_sahibi") else ""
        soru = f'<div class="soru">{e(g["soru_metni"])}</div>' if g.get("soru_metni") else ""
        kisi = f' · {g["toplam"]} kişi' if g.get("toplam") else ""
        satirlar.append(f'''<li><div class="no">Bölüm {g["bolum"]}{kisi}</div>{soru}
          <div class="karar">“{e(str(g.get("etiket", "")))}”</div><div class="sonuc">{e(g["sonuc"])}</div>{sahip}{ek}</li>''')
    ustalar = "".join(f'<li><b>@{e(k["ad"])}</b> · {e(k["unvan"])} <span>(Bölüm {k["bolum"]})</span></li>'
                      for k in d.get("koyluler", []))
    sadik = sorted(d.get("yorumcular", {}).values(), key=lambda v: -v["bolum"])[:15]
    sadik_html = "".join(f'<li><b>@{e(v["ad"])}</b> <span>{v["bolum"]} bölümde fikir yazdı</span></li>' for v in sadik)
    eski = "".join(f'<li><b>{e(str(k["ad"]))}</b> <span>{k["yil"]}. yıla kadar hüküm sürdü</span></li>'
                   for k in d.get("eski_kurucular", []))
    krallar = ""
    if d.get("dunya"):
        tanim = {k["ad"]: k for k in motor.oku(motor.KOK / "veri" / "krallik.json")["krallar"]}
        for kad, k in d["dunya"]["krallar"].items():
            il = k["iliski"]
            durum = "Dost" if il >= 30 else "Düşman" if il <= -30 else "Tarafsız"
            r, g_, b = tanim.get(kad, {}).get("renk", [120, 120, 120])
            krallar += (f'<li><i style="background:rgb({r},{g_},{b})"></i><b>{e(kad)}</b> '
                        f'<span>{durum} · {len(k["sehirler"])} şehir</span></li>')
        for t in d["dunya"].get("topraklar", []):
            krallar += f'<li><i style="background:#c46230"></i><b>{e(t["sehir"])}</b> <span>{e(t["kimden"])} krallığından alındı (Bölüm {t["bolum"]})</span></li>'
    harita = _harita_base64(d)
    harita_html = f'<img class="harita" src="data:image/jpeg;base64,{harita}" alt="Dünya haritası">' if harita else ""
    aktif = d.get("aktif") or {}
    simdiki = ""
    if aktif.get("soru"):
        simdiki = (f'<section class="simdi"><h2>Şu anki soru · Bölüm {aktif.get("bolum")}</h2>'
                   f'<p class="buyuk">{e(aktif["soru"].get("soru", ""))}</p>'
                   f'<p>Fikrini son bölümün altına yorum olarak yaz. En çok söylenen fikir olur.</p></section>')
    link_html = " · ".join(f'<a href="{e(u)}">{e(n)}</a>' for n, u in linkler.items())
    guncel = datetime.now(ZoneInfo("Europe/Istanbul")).strftime("%d.%m.%Y %H:%M")
    bolum = lambda baslik, ic: f"<section><h2>{baslik}</h2><ul>{ic}</ul></section>" if ic else ""  # noqa: E731
    return f'''<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(ad)} · Yorumistan tarihi</title>
<meta name="ozet" content="__OZET__">
<style>
body{{margin:0;background:#f3ead7;color:#3a2a1c;font:17px/1.5 Georgia,"Times New Roman",serif}}
header{{background:linear-gradient(#5b3a22,#7a4a2a);color:#fff3dc;padding:34px 20px 26px;text-align:center}}
header h1{{margin:0;font-size:34px;letter-spacing:.5px}} header p{{margin:6px 0 0;opacity:.9}}
.kunye{{display:flex;flex-wrap:wrap;justify-content:center;gap:10px;margin-top:14px}}
.kunye span{{background:rgba(255,255,255,.14);border-radius:20px;padding:4px 14px;font-size:15px}}
main{{max-width:760px;margin:0 auto;padding:10px 16px 50px}}
section{{background:#fffaf0;border:1px solid #e2d2b0;border-radius:16px;padding:18px 20px;margin:18px 0;box-shadow:0 2px 6px rgba(80,50,20,.06)}}
h2{{margin:0 0 10px;font-size:21px;color:#8a4a22}} ul{{list-style:none;margin:0;padding:0}}
li{{padding:9px 0;border-bottom:1px dashed #e4d4b4}} li:last-child{{border:0}} li span{{color:#7d6a55;font-size:15px}}
.no{{font-size:13px;color:#9a8466;text-transform:uppercase;letter-spacing:.6px}} .soru{{color:#6b5640;font-style:italic}}
.karar{{font-weight:bold;font-size:18px}} .sahip{{color:#2f6f45;font-size:15px}} .ek{{color:#8a4a22;font-size:15px}}
.harita{{width:100%;border-radius:14px;margin-bottom:10px}} i{{display:inline-block;width:12px;height:12px;border-radius:6px;margin-right:8px}}
.simdi{{background:#fff3dc;border-color:#d9a066}} .buyuk{{font-size:21px;font-weight:bold;margin:4px 0}}
footer{{text-align:center;color:#8d7a62;font-size:14px;padding:0 16px 30px}} a{{color:#8a4a22}}
</style></head><body>
<header><h1>{e(ad)}</h1><p>Yorumlarla büyüyen dünyanın tarihi</p>
<div class="kunye"><span>{e(unvan + kurucu)} · {motor.kurucu_yasi(d)} yaşında</span><span>Yıl {tk["yil"]} · {tk["mevsim"]}</span>
<span>{ASAMA_ADI.get(d.get("asama", 1), "")}</span><span>Nüfus {d.get("nufus", 1)}</span><span>{d.get("bolum", 0)} bölüm</span></div></header>
<main>{simdiki}
{f'<section><h2>Dünya</h2>{harita_html}<ul>{krallar}</ul></section>' if (harita_html or krallar) else ""}
{bolum("Onur listesi: usta olan yorumcular", ustalar)}
{bolum("En sadık yorumcular", sadik_html)}
{bolum("Eski liderler", eski)}
{bolum("Kararlar", "".join(satirlar))}
</main><footer>{link_html}<br>Son güncelleme: {guncel} · Bu sayfa her saat kendiliğinden güncellenir.</footer>
</body></html>'''


def uret(hedef):
    """Sayfayı yazar; içeriğin özetini (son güncelleme saati hariç) sayfaya gömer ve döndürür.
    Özet değişmediyse yeniden yayınlamaya gerek yok (Cloudflare'in aylık yayın hakkı korunur)."""
    import hashlib
    import re
    metin = sayfa(motor.durum_oku(), motor.ayarlar())
    ozet = hashlib.sha256(re.sub(r"Son güncelleme: [^·]*", "", metin).encode()).hexdigest()[:16]
    hedef.mkdir(parents=True, exist_ok=True)
    (hedef / "index.html").write_text(metin.replace("__OZET__", ozet), encoding="utf-8")
    return ozet


if __name__ == "__main__":
    hedef = Path(next((a for a in sys.argv[1:] if not a.startswith("--")), "site"))
    ozet = uret(hedef)
    print(ozet if "--ozet" in sys.argv else f"Tarih sayfası: {hedef / 'index.html'} ({ozet})")
