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


def _saat(iso):
    try:
        z = datetime.fromisoformat(iso).astimezone(ZoneInfo("Europe/Istanbul"))
    except (TypeError, ValueError):
        return None
    gunler = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
    return f"{z:%d.%m} {gunler[z.weekday()]} {z:%H:%M}"


def _ne_zaman(iso):
    """Okuması kolay zaman: "bu akşam 20:30", "yarın akşam 20:30", "Cumartesi 20:30"."""
    try:
        z = datetime.fromisoformat(iso).astimezone(ZoneInfo("Europe/Istanbul"))
    except (TypeError, ValueError):
        return "yakında"
    simdi = datetime.now(ZoneInfo("Europe/Istanbul"))
    fark = (z.date() - simdi.date()).days
    vakit = "akşam" if z.hour >= 17 else "öğlen" if z.hour >= 11 else "sabah"
    if fark <= 0:
        return f"bu {vakit} {z:%H:%M}"
    if fark == 1:
        return f"yarın {vakit} {z:%H:%M}"
    gunler = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
    return f"{gunler[z.weekday()]} {z:%H:%M}"


def destek_kunye(d):
    ds = d.get("destek") or {}
    if not ds.get("acik"):
        return ""
    her = int(ds.get("odul_her", 100)) or 100
    puan = int(ds.get("puan", 0))
    return f'<span>Destek gücü {puan} / {(puan // her + 1) * her}</span>'


def canli_oy(d, cfg, linkler):
    """Sayfanın tepesi: şu anki sorunun oyları, eşiğe kalan kişi ve son karar saati.
    Oylar saatlik işte sayıldığı için en fazla bir saat geriden gelir."""
    dugmeler = "".join(f'<a class="dugme" href="{e(u)}">{e(n)}\'da yorum yaz</a>' for n, u in linkler.items())
    bekleyen, aktif = d.get("bekleyen") or {}, d.get("aktif") or {}
    if bekleyen.get("bolum") and not aktif:
        soru = (bekleyen.get("soru") or {}).get("soru")
        return (f'<section class="simdi"><h2>Bölüm {bekleyen["bolum"]} · {_ne_zaman(bekleyen.get("yayin"))}</h2>'
                f'<p class="buyuk">Dünya uyanmak üzere.</p>'
                + (f'<p>İlk soru: <b>{e(soru)}</b> Bölüm yayınlanınca cevabını yorumlara yaz, ilk sen ol!</p>' if soru
                   else '<p>Bölüm yayınlanınca ilk soruya ilk cevabı sen ver!</p>') + f'{dugmeler}</section>')
    if not aktif.get("soru"):
        return (f'<section class="simdi"><h2>Yakında</h2><p class="buyuk">Dünya uyanmak üzere.</p>'
                f'<p>İlk bölüm çok yakında. Kanalları takip et, ilk soruya ilk cevabı sen ver!</p>{dugmeler}</section>')
    soru = aktif["soru"]
    if bekleyen.get("bolum"):
        return (f'<section class="simdi"><h2>Karar verildi</h2><p class="buyuk">{e(soru.get("soru", ""))}</p>'
                f'<p>Yeterli oy toplandı. Ne olduğunu Bölüm {bekleyen["bolum"]} gösterecek: '
                f'{_ne_zaman(bekleyen.get("yayin"))}.</p>{dugmeler}</section>')
    if soru.get("tur") == "isim":
        satirlar = sorted((aktif.get("isimler") or {}).items(), key=lambda x: -x[1])[:8]
    else:
        satirlar = sorted(zip(soru.get("secenekler", []), aktif.get("oylar") or []), key=lambda x: -x[1])
    en_cok = max([n for _, n in satirlar] or [0]) or 1
    oylar = "".join(f'<div class="oy"><div><b>{e(str(ad))}</b><span>{n} oy</span></div>'
                    f'<div class="cubuk"><i style="width:{int(100 * n / en_cok)}%"></i></div></div>'
                    for ad, n in satirlar if n or soru.get("tur") != "isim")
    if not oylar:
        oylar = '<p>Henüz oy yok. İlk fikri sen yaz!</p>'
    oy_veren, esik = aktif.get("oy_veren", 0), aktif.get("esik", 0)
    kalan = max(0, esik - oy_veren)
    son = None
    if aktif.get("yayin"):
        try:
            from datetime import timedelta
            son = _saat((datetime.fromisoformat(aktif["yayin"]) + timedelta(hours=cfg.get("kader_saat", 48))).isoformat())
        except ValueError:
            son = None
    sayilar = [n for _, n in satirlar]
    berabere = len(sayilar) > 1 and sayilar.count(max(sayilar)) > 1 and max(sayilar) > 0
    if not kalan and berabere:
        durum = (f'<span class="kalan">Eşik doldu ama {sayilar.count(max(sayilar))} seçenek berabere: '
                 f'tek bir oy kazananı belirler! Oylama {_ne_zaman(aktif.get("oylama_kapanis"))} saatine kadar açık.</span>')
    elif kalan:
        durum = f'<span class="kalan">Yeni bölüm için {kalan} kişi daha lazım.</span>'
    elif aktif.get("oylama_kapanis"):
        durum = (f'<span class="kalan">Eşik doldu! Oylama {_ne_zaman(aktif["oylama_kapanis"])} saatine kadar açık; '
                 f'sıralamayı değiştirmek için hâlâ yazabilirsin.</span>')
    else:
        durum = '<span class="kalan">Eşik doldu, yeni bölüm hazırlanıyor!</span>'
    sure = f' Kimse yazmazsa {son} civarında kararı zar verir.' if son and kalan else ""
    return (f'<section class="simdi"><h2>Şu anki soru · Bölüm {aktif.get("bolum")}</h2>'
            f'<p class="buyuk">{e(soru.get("soru", ""))}</p>{oylar}'
            f'<p>{oy_veren} kişi oy verdi. {durum}{sure}</p>'
            f'<p style="font-size:14px;color:#8d7a62">Fikrini son bölümün altına yorum olarak yaz; oylar her saat güncellenir.</p>'
            f'{dugmeler}</section>')


def onizleme_meta(d, cfg):
    """WhatsApp, Instagram, X'te paylaşılınca görünen başlık, açıklama ve resim."""
    tk = motor.takvim(d)
    ad = d.get("krallik") or d.get("vadi") or "Yorumistan"
    adres = (cfg.get("tarih_sayfasi", {}).get("adres") or "").rstrip("/")
    soru = ((d.get("aktif") or {}).get("soru") or {}).get("soru")
    baslik = f"{ad} · Yorumistan" if ad != "Yorumistan" else "Yorumistan · Yorumlarla büyüyen dünya"
    aciklama = "Bu dünyayı yorumlar kuruyor. İlk bölüm çok yakında!" if not d.get("bolum") else (f"Yıl {tk['yil']}, {tk['mevsim']} · Nüfus {d.get('nufus', 1)} · {d.get('bolum', 0)} bölüm. "
                + (f"Şu anki soru: {soru} " if soru else "") + "Bu dünyayı yorumlar kuruyor.")
    resim = f'<meta property="og:image" content="{e(adres)}/onizleme.jpg">\n<meta property="og:image:width" content="1200">' \
            f'<meta property="og:image:height" content="630">' if adres else ""
    return (f'<meta property="og:type" content="website"><meta property="og:title" content="{e(baslik)}">'
            f'<meta property="og:description" content="{e(aciklama)}"><meta name="description" content="{e(aciklama)}">'
            + (f'<meta property="og:url" content="{e(adres)}/">' if adres else "") + resim
            + '<meta name="twitter:card" content="summary_large_image">')


def onizleme_resmi(d, yol):
    """1200x630 paylaşım resmi: aşamanın geniş arka planı, ad, künye ve şu anki soru."""
    from PIL import Image, ImageDraw
    import sehir
    kok = motor.KOK / "gorseller"
    asama = d.get("asama", 1)
    arka = next((kok / f"arka-{a}-genis.jpg" for a in range(asama, 0, -1) if (kok / f"arka-{a}-genis.jpg").exists()), None)
    W_, H_ = 1200, 630
    if arka:
        g = Image.open(arka).convert("RGB")
        o = max(W_ / g.width, H_ / g.height)
        g = g.resize((int(g.width * o) + 1, int(g.height * o) + 1), Image.LANCZOS)
        g = g.crop(((g.width - W_) // 2, (g.height - H_) // 2, (g.width - W_) // 2 + W_, (g.height - H_) // 2 + H_))
    else:
        g = Image.new("RGB", (W_, H_), (91, 58, 34))
    kat = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    kd = ImageDraw.Draw(kat)
    for y in range(H_):     # alta doğru koyulaşan perde, yazı okunsun
        kd.line([(0, y), (W_, y)], fill=(30, 18, 10, int(40 + 170 * (y / H_) ** 1.6)))
    g = Image.alpha_composite(g.convert("RGBA"), kat)
    dr = ImageDraw.Draw(g)
    tk = motor.takvim(d)
    ad = d.get("krallik") or d.get("vadi") or "Yorumistan"
    sehir.golgeli_yazi(dr, (W_ / 2, 300), ad, sehir.font(84), (255, 240, 220), kenar=6, kenar_renk=(60, 30, 15))
    kunye = f"Yıl {tk['yil']} · {tk['mevsim']} · Nüfus {d.get('nufus', 1)} · {d.get('bolum', 0)} bölüm"
    sehir.golgeli_yazi(dr, (W_ / 2, 395), kunye, sehir.font(36, False), (255, 230, 200), kenar=4, kenar_renk=(40, 20, 10))
    soru = ((d.get("aktif") or {}).get("soru") or {}).get("soru")
    alt = f"Şu anki soru: {soru}" if soru else "Bu dünyayı yorumlar kuruyor"
    f = sehir.font(34)
    satirlar, satir = [], ""
    for k in alt.split():                       # en çok iki satır
        if f.getlength(f"{satir} {k}".strip()) > W_ - 140 and satir:
            satirlar.append(satir)
            satir = k
        else:
            satir = f"{satir} {k}".strip()
    satirlar.append(satir)
    if len(satirlar) > 2:
        satirlar = satirlar[:2]
        satirlar[1] = satirlar[1].rstrip(" ?.!,") + "…"
    for i, st in enumerate(satirlar):
        sehir.golgeli_yazi(dr, (W_ / 2, 500 + i * 48 - (len(satirlar) - 1) * 10), st, f, (255, 215, 140),
                           kenar=4, kenar_renk=(40, 20, 10))
    sehir.golgeli_yazi(dr, (W_ / 2, 90), "YORUMİSTAN", sehir.font(40), (255, 255, 255), kenar=4, kenar_renk=(40, 20, 10))
    g.convert("RGB").save(yol, quality=86)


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
    simdiki = canli_oy(d, cfg, linkler)
    link_html = " · ".join(f'<a href="{e(u)}">{e(n)}</a>' for n, u in linkler.items())
    guncel = datetime.now(ZoneInfo("Europe/Istanbul")).strftime("%d.%m.%Y %H:%M")
    bolum = lambda baslik, ic: f"<section><h2>{baslik}</h2><ul>{ic}</ul></section>" if ic else ""  # noqa: E731
    return f'''<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(ad)} · Yorumistan tarihi</title>
<meta name="ozet" content="__OZET__">
{onizleme_meta(d, cfg)}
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
.oy{{margin:9px 0}} .oy div{{display:flex;justify-content:space-between;font-size:16px}}
.cubuk{{height:12px;background:#ecdcbc;border-radius:6px;overflow:hidden;margin-top:3px}}
.cubuk i{{display:block;height:100%;width:0;margin:0;border-radius:6px;background:linear-gradient(90deg,#c46230,#e08a45)}}
.kalan{{font-weight:bold;color:#8a4a22}} .dugme{{display:inline-block;margin:10px 8px 0 0;padding:8px 16px;border-radius:20px;background:#8a4a22;color:#fff;text-decoration:none;font-size:15px}}
footer{{text-align:center;color:#8d7a62;font-size:14px;padding:0 16px 30px}} a{{color:#8a4a22}}
</style></head><body>
<header><h1>{e(ad)}</h1><p>Yorumlarla büyüyen dünyanın tarihi</p>
<div class="kunye"><span>{e(unvan + kurucu)} · {motor.kurucu_yasi(d)} yaşında</span><span>Yıl {tk["yil"]} · {tk["mevsim"]}</span>
<span>{ASAMA_ADI.get(d.get("asama", 1), "")}</span><span>Nüfus {d.get("nufus", 1)}</span><span>{d.get("bolum", 0)} bölüm</span>{destek_kunye(d)}</div></header>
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
    try:
        onizleme_resmi(motor.durum_oku(), hedef / "onizleme.jpg")
    except Exception as hata:  # noqa: BLE001  resim olmasa da sayfa yayınlanır
        print("önizleme resmi çizilemedi:", hata, file=sys.stderr)
    return ozet


if __name__ == "__main__":
    hedef = Path(next((a for a in sys.argv[1:] if not a.startswith("--")), "site"))
    ozet = uret(hedef)
    print(ozet if "--ozet" in sys.argv else f"Tarih sayfası: {hedef / 'index.html'} ({ozet})")
