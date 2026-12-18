"""Destek gücü: izleyicilerin toplu hareketleri oyuna ödül olarak döner.

Platformlar kimin beğendiğini, paylaştığını ya da takip ettiğini söylemez; sadece toplamları verir.
Bu yüzden ödül kişiye değil bütün vadiye gelir:

    destek puanı = beğeni x1 + yorum x1 + paylaşım (arkadaşına gönder) x4 + yeni takipçi x10

- Beğeni ve paylaşım: oyunun bütün gönderilerinden (bölümler, hatırlatmalar, tanıtım), Zernio istatistiği.
- Yorum: kanalın kendi cevapları sayılmasın diye oyunun kendi okuduğu izleyici yorumları.
- Takipçi: ayarlar > destek > takipci_taban üstündeki takipçiler (oyun başlamadan önceki takipçiler sayılmaz).

Puan her 'odul_her' (varsayılan 100) eşiğini geçince bir sonraki bölümde vadiye yardım gelir.
İstatistikler platformlarda gecikmeli güncellendiği için en çok 'aralik_saat' saatte bir okunur.
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor  # noqa: E402

ODULLER = {
    1: ("Vadiye bereket yağdı: yiyecek ve su arttı, {kurucu} güç topladı.", {"yiyecek": 4, "su": 4, "saglik": 15}),
    2: ("Haber yayıldı, yolcular erzak bıraktı: yiyecek, su ve şifa geldi.", {"yiyecek": 5, "su": 4, "saglik": 12, "mutluluk": 6}),
}
VARSAYILAN_ODUL = ("Destek büyüdü: vadiye yardım kervanı geldi, bir aile de yerleşti!",
                   {"yiyecek": 6, "su": 5, "saglik": 10, "mutluluk": 8, "nufus": 1})


def gonderiler(d, cfg):
    """Oyunun bütün Zernio gönderileri: arşivdeki bölümler, hatırlatmalar, şu anki bölüm, tanıtım."""
    ids = []
    for b in d.get("arsiv", []):
        ids += [b.get("zernio"), (b.get("hatirlatma") or {}).get("zernio")]
    a = d.get("aktif") or {}
    ids += [a.get("zernio"), (a.get("hatirlatma") or {}).get("zernio")]
    for g in (cfg.get("tanitim", {}).get("gonderiler") or {}).values():
        ids.append(g.get("gonderi_id"))
    return list(dict.fromkeys(i for i in ids if i))


def yorum_sayisi(d):
    """İzleyici yorumları (küfür ve spam hariç), bölüm bölüm saklanır."""
    ds = d.setdefault("destek", {})
    sayac = ds.setdefault("yorumlar", {})
    a = d.get("aktif") or {}
    if a.get("bolum"):
        sayac[str(a["bolum"])] = sum(1 for s in (a.get("siniflar") or {}).values()
                                     if s.get("tur") not in ("kufur", "spam", "reklam"))
    return sum(sayac.values())


def guncelle(d, cfg, an, log=print, zorla=False):
    ayar = cfg.get("destek", {})
    ds = d.setdefault("destek", {})
    ds["acik"] = bool(ayar.get("acik", True))
    ds["odul_her"] = int(ayar.get("odul_her", 100))
    if not ds["acik"]:
        return ds
    yorum = yorum_sayisi(d)
    son = ds.get("okundu")
    if not zorla and son and an - datetime.fromisoformat(son) < timedelta(hours=float(ayar.get("aralik_saat", 2))):
        ds["puan"] = ds.get("begeni", 0) + yorum + 4 * ds.get("paylasim", 0) + 10 * ds.get("takip", 0)
        return ds
    from zernio import Zernio
    z = Zernio()
    begeni = paylasim = 0
    for gid in gonderiler(d, cfg):
        try:
            v = z.gonderi_istatistik(gid)
        except RuntimeError as hata:
            log(f"Destek: {gid} istatistiği okunamadı ({str(hata)[:80]})")
            continue
        for p in v.get("platformAnalytics") or []:
            an_ = p.get("analytics") or {}
            begeni += int(an_.get("likes") or 0)
            paylasim += int(an_.get("shares") or 0)
    hesaplar = [h["zernio_hesap_id"] for h in cfg["platformlar"].values() if h.get("acik") and h.get("zernio_hesap_id")]
    takip = ds.get("takip", 0)
    try:
        toplam = sum(z.takipciler(hesaplar).values())
        takip = max(0, toplam - int(ayar.get("takipci_taban", 0)))
    except RuntimeError as hata:
        log(f"Destek: takipçi sayısı okunamadı ({str(hata)[:80]})")
    ds.update(begeni=max(begeni, ds.get("begeni", 0)), paylasim=max(paylasim, ds.get("paylasim", 0)),
              takip=takip, okundu=an.isoformat())
    ds["puan"] = ds["begeni"] + yorum + 4 * ds["paylasim"] + 10 * ds["takip"]
    log(f"Destek gücü {ds['puan']}: {ds['begeni']} beğeni, {yorum} yorum, {ds['paylasim']} paylaşım, {ds['takip']} yeni takipçi")
    return ds


def odul_ver(d):
    """Geçilen her yeni eşik için bir ödül uygular. Dönen: videoda söylenecek cümleler."""
    ds = d.get("destek") or {}
    if not ds.get("acik"):
        return []
    her = int(ds.get("odul_her", 100)) or 100
    verilen = int(ds.get("odul_sayisi", 0))
    hak = int(ds.get("puan", 0)) // her
    cumleler = []
    while verilen < hak:
        verilen += 1
        metin, etki = ODULLER.get(verilen, VARSAYILAN_ODUL)
        for alan, deger in etki.items():
            d[alan] = d.get(alan, 0) + deger
            if alan in motor.SINIRLAR:
                d[alan] = max(motor.SINIRLAR[alan][0], min(motor.SINIRLAR[alan][1], d[alan]))
        cumleler.append(f"Destek gücü {verilen * her} puanı geçti! " + metin.replace("{kurucu}", d.get("kurucu") or "kurucu"))
    ds["odul_sayisi"] = verilen
    return cumleler[-1:]   # birden çok eşik geçildiyse videoda sonuncusu söylenir, etkilerin hepsi uygulanır
