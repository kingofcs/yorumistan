"""Haftalık derleme: haftanın bölümlerini tek uzun videoda birleştirip YouTube'a koyar.

Shorts'lar izleyici getirir ama az kazandırır; uzun video izlenme saati kazandırır.
Video 3 dakikadan kısa olursa YouTube onu da Shorts sayar, bu yüzden en az 190 saniye
olmadan derleme yapılmaz; bölümler bir sonraki haftaya kalır.
Bölüm videoları Zernio'ya yüklenirken alınan adresten indirilir (GitHub her saat temiz başladığı için).
"""
import json
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import motor


def _site(cfg, tam_adres=False):
    import calistir
    return calistir.site_satiri(cfg, tam_adres)

KOK = motor.KOK
EN_AZ_SANIYE = 190


def _hafta(an):
    y, h, _ = an.isocalendar()
    return f"{y}-H{h:02d}"


def _adaylar(d, an):
    """Yayına girmiş ve henüz derlemeye konmamış bölümler."""
    kullanilan = {b for der in d.get("derlemeler", []) for b in der.get("bolumler", [])}
    return [x for x in d.get("arsiv", [])
            if x["bolum"] not in kullanilan and datetime.fromisoformat(x["yayin"]) <= an]


def zamani_mi(d, cfg, an):
    h = cfg.get("haftalik_derleme") or {}
    if not h.get("acik") or an.weekday() != h.get("gun", 6) or an.hour < 9:
        return False
    if any(der.get("hafta") == _hafta(an) for der in d.get("derlemeler", [])):
        return False
    return len(_adaylar(d, an)) >= h.get("en_az_bolum", 5)


def _sure(yol):
    c = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(yol)],
                       capture_output=True, text=True, check=True)
    return float(json.loads(c.stdout)["format"]["duration"])


def _sesi_var(yol):
    c = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                        "-of", "csv=p=0", str(yol)], capture_output=True, text=True, check=True)
    return bool(c.stdout.strip())


def _esitle(giris, cikis):
    """Her parçayı aynı biçime getirir (1080x1920, 30 kare, stereo ses) ki sorunsuz birleşsin."""
    sure = _sure(giris)
    v = ("[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,"
         "pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p[v]")
    if _sesi_var(giris):
        a = "[0:a]aresample=44100,aformat=channel_layouts=stereo[a]"
        girisler = ["-i", str(giris)]
    else:
        a = "[1:a]aformat=channel_layouts=stereo[a]"
        girisler = ["-i", str(giris), "-f", "lavfi", "-t", f"{sure:.3f}", "-i", "anullsrc=r=44100:cl=stereo"]
    subprocess.run(["ffmpeg", "-y", "-v", "error", *girisler, "-filter_complex", f"{v};{a}",
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                    "-c:a", "aac", "-b:a", "160k", "-t", f"{sure:.3f}", str(cikis)], check=True)
    return _sure(cikis)


def _getir(x, klasor):
    """Bölüm videosunu bulur: önce yerel dosya, yoksa Zernio adresinden indirir."""
    yerel = KOK / x.get("dosya", "")
    if x.get("dosya") and yerel.exists():
        return yerel
    if not x.get("video_url"):
        return None
    import requests
    hedef = klasor / f"bolum-{x['bolum']:03d}-indirilen.mp4"
    r = requests.get(x["video_url"], timeout=300)
    r.raise_for_status()
    hedef.write_bytes(r.content)
    return hedef


def _zaman_etiketi(sn):
    sn = int(sn)
    return f"{sn // 60}:{sn % 60:02d}" if sn < 3600 else f"{sn // 3600}:{sn % 3600 // 60:02d}:{sn % 60:02d}"


def haftalik(d, cfg, an, canli, log):
    import sehir
    sehir.araclari_hazirla()
    h = cfg["haftalik_derleme"]
    klasor = KOK / "cikti" / "derleme"
    klasor.mkdir(parents=True, exist_ok=True)
    parcalar, bolumler, bolumler_bilgi, toplam = [], [], [], 0.0
    for x in sorted(_adaylar(d, an), key=lambda x: x["bolum"]):
        try:
            kaynak = _getir(x, klasor)
        except Exception as e:  # noqa: BLE001
            log(f"derleme: Bölüm {x['bolum']} indirilemedi: {e}")
            kaynak = None
        if not kaynak:
            continue
        parca = klasor / f"parca-{x['bolum']:03d}.mp4"
        sure = _esitle(kaynak, parca)
        parcalar.append(parca)
        bolumler.append(x["bolum"])
        bolumler_bilgi.append((toplam, x))
        toplam += sure
    if len(parcalar) < h.get("en_az_bolum", 5) or toplam < EN_AZ_SANIYE:
        log(f"derleme: yeterli bölüm yok ({len(parcalar)} bölüm, {toplam:.0f} sn), gelecek haftaya kaldı")
        return
    liste = klasor / "liste.txt"
    liste.write_text("".join(f"file '{p.resolve()}'\n" for p in parcalar), encoding="utf-8")
    video = klasor / f"derleme-{_hafta(an)}.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(liste),
                    "-c", "copy", "-movflags", "+faststart", str(video)], check=True)
    ilk, son = bolumler[0], bolumler[-1]
    baslik = f"Yorumistan · Bölüm {ilk}–{son} bir arada: bu hafta neler oldu?"
    bolum_satirlari = [f"{_zaman_etiketi(t)} Bölüm {x['bolum']}: {x['baslik']}" for t, x in bolumler_bilgi]
    metin = "\n".join([
        f"Yorumistan'da bu hafta: Bölüm {ilk}–{son} arasında olan her şey tek videoda.",
        "Her kararı yorumlarda siz verdiniz. Sıradaki kararı vermek için kanaldaki son Shorts'a yorum yaz.",
        "", *bolum_satirlari, "", *_site(cfg, True), "", " ".join(cfg["hashtagler"])])
    saat, dakika = (int(p) for p in h.get("saat", "17:00").split(":"))
    yayin = an.replace(hour=saat, minute=dakika, second=0, microsecond=0)
    if yayin < an + timedelta(minutes=30):
        yayin = an + timedelta(minutes=30)
    kayit = {"hafta": _hafta(an), "bolumler": bolumler, "yayin": yayin.isoformat(),
             "sure_sn": round(toplam), "zernio": None}
    if not canli:
        log(f"[deneme] derleme {baslik} ({toplam:.0f} sn) -> {yayin:%d.%m %H:%M} planlanırdı. Video: {video}")
        log("[deneme] açıklama:\n" + metin)
    else:
        from zernio import Zernio
        z = Zernio()
        hid = cfg["platformlar"]["youtube"]["zernio_hesap_id"]
        g = z.planla(metin, z.yukle(video), yayin.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ"),
                     {"youtube": hid}, anahtar=f"yorumistan-derleme-{_hafta(an)}",
                     youtube={"baslik": baslik, "kategori": cfg["platformlar"]["youtube"].get("kategori", "20"),
                              "etiketler": ["yorumistan", "oyun", "şehir kurma", "derleme"]})
        kayit["zernio"] = (g.get("post") or g).get("id") or g.get("_id")
        log(f"derleme planlandı: {baslik} -> {yayin:%d.%m %H:%M}")
    d.setdefault("derlemeler", []).append(kayit)
    d["derlemeler"] = d["derlemeler"][-30:]
    d["arsiv"] = d.get("arsiv", [])[-80:]



# ------------------------------------------------------------------ kısa haftalık özet (Shorts/Reels)

def ozet_zamani_mi(d, cfg, an):
    h = cfg.get("haftalik_ozet") or {}
    if not h.get("acik") or an.weekday() != h.get("gun", 6) or an.hour < 9:
        return False
    if any(o.get("hafta") == _hafta(an) for o in d.get("ozetler", [])):
        return False
    return len(_yeni_kararlar(d)) >= h.get("en_az_karar", 3)


def _yeni_kararlar(d):
    son = max([o.get("son_bolum", 0) for o in d.get("ozetler", [])] or [0])
    return [g for g in d.get("gecmis", []) if g.get("bolum", 0) > son and g.get("sonuc")]


def ozet(d, cfg, an, canli, log):
    """Haftanın kararlarını 20-25 saniyelik dikey videoda özetler; Shorts ve Reels'e koyar.
    Seriyi yeni bulan izleyici konuyu yakalar ve son bölüme yorum yazmaya gider."""
    import sehir
    sehir.araclari_hazirla()
    h = cfg["haftalik_ozet"]
    klasor = KOK / "cikti"
    klasor.mkdir(exist_ok=True)
    kararlar = _yeni_kararlar(d)[-6:]
    video = klasor / f"ozet-{_hafta(an)}.mp4"
    kapak = klasor / f"ozet-{_hafta(an)}-kapak.jpg"
    sehir.ozet_videosu(d, kararlar, video, kapak=kapak)
    import kalite
    sorunlar = kalite.kontrol(video, en_az_sn=10)
    if sorunlar:
        raise RuntimeError(f"Haftalık özet kalite kontrolünden geçmedi: {sorunlar}")
    ilk, son = kararlar[0]["bolum"], kararlar[-1]["bolum"]
    baslik = f"Yorumistan: şimdiye kadar neler oldu? (Bölüm {ilk}–{son})"
    metin = "\n".join([f"Yorumistan'da bu hafta: Bölüm {ilk}–{son} arasında verdiğiniz kararlar.",
                       "Sıradaki kararı sen ver: kanaldaki son bölüme yorumunu yaz!",
                       *_site(cfg), "",
                       " ".join(cfg["hashtagler"])])
    saat, dakika = (int(p) for p in h.get("saat", "13:00").split(":"))
    yayin = an.replace(hour=saat, minute=dakika, second=0, microsecond=0)
    if yayin < an + timedelta(minutes=30):
        yayin = an + timedelta(minutes=30)
    kayit = {"hafta": _hafta(an), "son_bolum": son, "yayin": yayin.isoformat(), "zernio": None}
    if not canli:
        log(f"[deneme] haftalık özet {baslik} -> {yayin:%d.%m %H:%M} planlanırdı. Video: {video}")
    else:
        from zernio import Zernio
        import calistir
        z = Zernio()
        hesaplar = calistir.acik_hesaplar(cfg)
        g = z.planla(metin, z.yukle(video), yayin.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ"),
                     hesaplar, anahtar=f"yorumistan-ozet-{_hafta(an)}",
                     youtube={"baslik": baslik + " #shorts", "kategori": cfg["platformlar"]["youtube"].get("kategori", "20"),
                              "etiketler": ["yorumistan", "oyun", "şehir kurma", "özet"]},
                     kapak_url=z.yukle(kapak, "image/jpeg"))
        kayit["zernio"] = (g.get("post") or g).get("id") or g.get("_id")
        log(f"haftalık özet planlandı: {baslik} -> {yayin:%d.%m %H:%M}")
    d.setdefault("ozetler", []).append(kayit)
    d["ozetler"] = d["ozetler"][-30:]
