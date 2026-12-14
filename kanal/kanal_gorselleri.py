"""Yorumistan YouTube kanal görselleri: profil resmi (2 seçenek), banner ve önizleme.
  python kanal/kanal_gorselleri.py
Çıktılar bu klasöre yazılır. Karakterler kod/karakterler.py'den gelir, stil bölümlerle aynıdır.
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

BURASI = Path(__file__).resolve().parent
sys.path.insert(0, str(BURASI.parent / "kod"))
import karakterler  # noqa: E402
from sehir import font  # noqa: E402

SARI = (255, 220, 120)
LACI = (30, 26, 64)
KOYU = (20, 16, 34)
CIZGI = (46, 32, 30)


def dikey_gradyan(w, h, duraklar):
    """duraklar: [(0..1, renk), ...] -> RGBA."""
    img = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        for (t0, c0), (t1, c1) in zip(duraklar, duraklar[1:]):
            if t0 <= t <= t1:
                k = (t - t0) / max(1e-6, t1 - t0)
                renk = tuple(int(a + (b - a) * k) for a, b in zip(c0, c1))
                break
        d.line([(0, y), (w, y)], fill=renk + (255,))
    return img


def yumusak_daire(cap, ss=4):
    m = Image.new("L", (cap * ss, cap * ss), 0)
    ImageDraw.Draw(m).ellipse([0, 0, cap * ss - 1, cap * ss - 1], fill=255)
    return m.resize((cap, cap), Image.LANCZOS)


def tepe(d, w, taban, gen, faz, renk, s=1.0):
    pts = [(0, d.im.size[1])]
    for x in range(0, w + 1, 8):
        y = taban - gen * (0.5 + 0.5 * math.sin(x / (170 * s) + faz)) - gen * 0.4 * math.sin(x / (63 * s) + faz * 1.7)
        pts.append((x, y))
    pts.append((w, d.im.size[1]))
    d.polygon(pts, fill=renk)


def agac(d, x, y, o=1.0):
    d.rectangle([x - 5 * o, y - 30 * o, x + 5 * o, y], fill=(110, 74, 46))
    for r, dy, renk in [(30, 40, (46, 120, 66)), (24, 62, (58, 140, 76)), (16, 80, (72, 160, 88))]:
        d.ellipse([x - r * o, y - dy * o - r * o, x + r * o, y - dy * o + r * o], fill=renk)


def ates(d, x, y, o=1.0, faz=0.0):
    for k in range(3):
        d.line([(x - 30 * o + k * 10 * o, y + 6 * o), (x + 30 * o - k * 10 * o, y - 6 * o)], fill=(100, 66, 40), width=int(9 * o))
    for k, h in enumerate((0.75, 1.0, 0.9, 0.7)):
        ox = (k - 1.5) * 11 * o
        d.polygon([(x + ox - 14 * o, y), (x + ox + 14 * o, y), (x + ox, y - 58 * o * h)], fill=(255, 150 + 30 * k, 40))
    d.polygon([(x - 9 * o, y), (x + 9 * o, y), (x, y - 28 * o)], fill=(255, 235, 140))


def parilti(img, x, y, r, renk=(255, 190, 90), al=110):
    kat = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(kat).ellipse([x - r, y - r, x + r, y + r], fill=renk + (al,))
    img.alpha_composite(kat.filter(ImageFilter.GaussianBlur(r / 2.2)))


def cadir(d, x, y, o=1.0):
    d.polygon([(x - 50 * o, y + 10 * o), (x + 20 * o, y - 60 * o), (x + 50 * o, y + 10 * o)], fill=(126, 90, 54))
    d.polygon([(x - 30 * o, y + 10 * o), (x + 20 * o, y - 40 * o), (x + 30 * o, y + 10 * o)], fill=(70, 48, 30))
    for k in range(6):
        d.line([(x - 50 * o + k * 12 * o, y + 10 * o), (x + 20 * o, y - 60 * o)], fill=(150, 110, 70), width=max(1, int(2 * o)))


def ev(d, x, y, o=1.0, duvar=(236, 214, 170), cati=(186, 74, 52), pencere_isik=True):
    w, h = 64 * o, 48 * o
    d.rectangle([x - w / 2, y - h, x + w / 2, y], fill=duvar, outline=CIZGI, width=max(1, int(2 * o)))
    d.polygon([(x - w / 2 - 8 * o, y - h), (x, y - h - 38 * o), (x + w / 2 + 8 * o, y - h)], fill=cati, outline=CIZGI)
    d.rectangle([x - 8 * o, y - 26 * o, x + 8 * o, y], fill=(110, 74, 46))
    if pencere_isik:
        d.rectangle([x + 14 * o, y - 36 * o, x + 26 * o, y - 24 * o], fill=(255, 214, 120))
        d.rectangle([x - 26 * o, y - 36 * o, x - 14 * o, y - 24 * o], fill=(255, 214, 120))


def bina(d, x, y, w, h, renk, cati=None, seed=0):
    d.rectangle([x, y - h, x + w, y], fill=renk, outline=CIZGI, width=2)
    if cati == "ucgen":
        d.polygon([(x - 4, y - h), (x + w / 2, y - h - w * 0.45), (x + w + 4, y - h)], fill=(80, 90, 130), outline=CIZGI)
    elif cati == "kubbe":
        d.chord([x + w * 0.1, y - h - w * 0.4, x + w * 0.9, y - h + w * 0.4], 180, 360, fill=(90, 150, 170), outline=CIZGI)
    elif cati == "anten":
        d.line([(x + w / 2, y - h), (x + w / 2, y - h - 46)], fill=CIZGI, width=3)
        d.ellipse([x + w / 2 - 5, y - h - 52, x + w / 2 + 5, y - h - 42], fill=(255, 110, 90))
    pw, ph, ara = 10, 12, 9
    sutun = max(1, int((w - 10) // (pw + ara)))
    bas_x = x + (w - (sutun * pw + (sutun - 1) * ara)) / 2
    satir = int((h - 20) // (ph + ara))
    for r in range(satir):
        for c in range(sutun):
            yan = (math.sin((r + 3) * 12.98 + (c + seed) * 78.23) * 43758.5) % 1 > 0.35
            px = bas_x + c * (pw + ara)
            py = y - h + 14 + r * (ph + ara)
            d.rectangle([px, py, px + pw, py + ph], fill=(255, 214, 120) if yan else (60, 64, 96))


def balon(d, x, y, r, renk, yazi=None, yazi_renk=KOYU, f=None, kuyruk="sol"):
    d.ellipse([x - r, y - r * 0.78, x + r, y + r * 0.78], fill=renk, outline=KOYU, width=max(2, int(r * 0.08)))
    yon = -1 if kuyruk == "sol" else 1
    d.polygon([(x + yon * r * 0.25, y + r * 0.6), (x + yon * r * 0.75, y + r * 1.05), (x + yon * r * 0.6, y + r * 0.42)],
              fill=renk, outline=None)
    d.line([(x + yon * r * 0.27, y + r * 0.68), (x + yon * r * 0.75, y + r * 1.05), (x + yon * r * 0.62, y + r * 0.5)],
           fill=KOYU, width=max(2, int(r * 0.08)))
    if yazi:
        d.text((x, y), yazi, font=f, fill=yazi_renk, anchor="mm")


# ---------------------------------------------------------------- profil

def profil_kurucu(yol, N=800):
    """Seçenek A: el sallayan Kurucu, şafakta vadide, arkasında kamp ateşi."""
    img = dikey_gradyan(N, N, [(0, (40, 40, 96)), (0.5, (120, 84, 150)), (0.78, (252, 160, 112)), (1, (252, 190, 130))])
    d = ImageDraw.Draw(img)
    for k in range(40):  # yıldızlar
        x = (math.sin(k * 12.98) * 43758.5) % 1 * N
        y = (math.sin(k * 78.23) * 13758.5) % 1 * N * 0.4
        r = 1.5 + (k % 3)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 250, 220))
    parilti(img, N * 0.5, N * 0.78, 260, (255, 200, 120), 120)
    tepe(d, N, N * 0.80, 90, 1.0, (70, 120, 90))
    tepe(d, N, N * 0.88, 70, 2.6, (90, 145, 100))
    agac(d, 70, N * 0.93, 1.6)
    agac(d, 735, N * 0.92, 1.5)
    o = 5.0
    kur = karakterler.kurucu(olcek=o, poz="el_salla", ifade="gulumse")
    bas_x, bas_y = 400, 360  # kafa merkezi hedefi
    img.alpha_composite(kur, (int(bas_x - 70 * o), int(bas_y - 38 * o)))
    img = img.convert("RGB")
    img.save(yol)
    return img


def profil_balon(yol, N=800):
    """Seçenek B: yorum balonu içinde Y, altta küçük vadi ve ateş."""
    img = dikey_gradyan(N, N, [(0, (44, 38, 92)), (1, (30, 26, 64))])
    d = ImageDraw.Draw(img)
    for k in range(30):
        x = (math.sin(k * 12.98) * 43758.5) % 1 * N
        y = (math.sin(k * 78.23) * 13758.5) % 1 * N * 0.5
        r = 1.5 + (k % 3)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 250, 220, 200))
    # vadi
    tepe(d, N, N * 0.80, 60, 0.4, (70, 120, 90))
    tepe(d, N, N * 0.87, 50, 2.0, (118, 186, 92))
    agac(d, 150, N * 0.90, 1.5)
    agac(d, 660, N * 0.90, 1.4)
    parilti(img, 400, 680, 120, (255, 170, 80), 140)
    d = ImageDraw.Draw(img)
    ates(d, 400, 700, 1.6)
    # balon (4x çiz, küçült: pürüzsüz)
    S = 4
    b = Image.new("RGBA", (N * S, N * S), (0, 0, 0, 0))
    bd = ImageDraw.Draw(b)
    cx, cy, rx, ry = 400 * S, 340 * S, 255 * S, 205 * S
    kal = 16 * S
    bd.ellipse([cx - rx - kal, cy - ry - kal, cx + rx + kal, cy + ry + kal], fill=KOYU)
    bd.polygon([(cx - 90 * S, cy + 150 * S), (cx - 150 * S, cy + 290 * S), (cx + 10 * S, cy + 175 * S)], fill=KOYU)
    bd.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=SARI)
    bd.polygon([(cx - 80 * S, cy + 140 * S), (cx - 128 * S, cy + 258 * S), (cx - 4 * S, cy + 170 * S)], fill=SARI)
    bd.text((cx, cy + 8 * S), "Y", font=font(330 * S), fill=KOYU, anchor="mm")
    b = b.resize((N, N), Image.LANCZOS)
    img.alpha_composite(b)
    img = img.convert("RGB")
    img.save(yol)
    return img


# ---------------------------------------------------------------- banner

BW, BH = 2560, 1440
GUV = (507, 508, 2053, 931)  # 1546x423 güvenli alan


def banner(yol):
    img = dikey_gradyan(BW, BH, [(0, (22, 20, 54)), (0.36, (44, 38, 92)), (0.55, (120, 84, 150)),
                                 (0.66, (252, 160, 112)), (1, (252, 190, 130))])
    # sağa doğru gündüze dönen gök (zaman = büyüme)
    sag = dikey_gradyan(BW, BH, [(0, (70, 120, 200)), (0.5, (110, 170, 230)), (0.66, (200, 228, 248)), (1, (220, 236, 248))])
    maske = Image.new("L", (BW, BH))
    md = ImageDraw.Draw(maske)
    for x in range(BW):
        t = max(0.0, min(1.0, (x - 1150) / 1300))
        md.line([(x, 0), (x, BH)], fill=int(255 * t * t * (3 - 2 * t) * 0.85))
    img = Image.composite(sag, img, maske)
    d = ImageDraw.Draw(img)
    for k in range(160):  # yıldızlar solda
        x = (math.sin(k * 12.98) * 43758.5) % 1 * 1400
        y = (math.sin(k * 78.23) * 13758.5) % 1 * 820
        r = 1.5 + (k % 3)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 250, 220))
    # güneş sağda doğuyor
    parilti(img, 2240, 760, 230, (255, 236, 170), 150)
    d = ImageDraw.Draw(img)
    d.ellipse([2160, 680, 2320, 840], fill=(255, 236, 170))

    yer = 905  # ön yer çizgisi
    tepe(d, BW, 830, 120, 0.7, (70, 120, 90), s=2.2)
    tepe(d, BW, 880, 80, 2.4, (90, 145, 100), s=1.6)
    # ön çayır (TV görünümünde görünen alt kısım)
    zemin = dikey_gradyan(BW, BH - yer, [(0, (118, 186, 92)), (0.5, (96, 164, 80)), (1, (70, 130, 66))])
    img.alpha_composite(zemin, (0, yer))
    d = ImageDraw.Draw(img)
    for k in range(260):  # çimen ve çiçek benekleri
        x = (math.sin(k * 12.98) * 43758.5) % 1 * BW
        y = yer + 60 + (math.sin(k * 78.23) * 13758.5) % 1 * (BH - yer - 60)
        if k % 9 == 0:
            d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(255, 220, 120))
        else:
            d.line([(x, y), (x - 4, y - 12)], fill=(70, 140, 70), width=3)
            d.line([(x, y), (x + 5, y - 10)], fill=(70, 140, 70), width=3)
    # yürüyen yol: soldaki kamptan sağdaki şehre, sonra izleyiciye doğru
    yol_pts = [(x, yer + 18 + 6 * math.sin(x / 90)) for x in range(560, 2140, 10)]
    d.line(yol_pts, fill=(214, 196, 140), width=16, joint="curve")
    d.polygon([(1180, yer + 20), (1380, yer + 20), (1560, BH), (1000, BH)], fill=(214, 196, 140))
    # ön plandaki ağaçlar (yalnızca TV)
    for x, y, o in [(120, 1300, 3.0), (330, 1390, 3.4), (2240, 1330, 3.1), (2460, 1410, 3.5), (700, 1180, 2.0), (1900, 1170, 2.1)]:
        agac(d, x, y, o)

    # sol kenar (TV): orman
    for x, o in [(40, 1.9), (150, 1.5), (250, 1.8), (360, 1.4), (450, 1.6)]:
        agac(d, x, yer + 8, o)
    # 1) kamp: çadır, ateş, el sallayan Kurucu (güvenli alanın sol ucu)
    cadir(d, 575, yer - 6, 1.2)
    parilti(img, 665, yer - 20, 80, (255, 170, 80), 150)
    d = ImageDraw.Draw(img)
    ates(d, 665, yer - 2, 1.1)
    o = 1.1
    kur = karakterler.kurucu(olcek=o, poz="el_salla")
    img.alpha_composite(kur, (int(760 - 70 * o), int(yer + 6 - 228 * o)))
    kpk = karakterler.kopek(olcek=0.75, dost=True)
    img.alpha_composite(kpk.transpose(Image.FLIP_LEFT_RIGHT), (850, int(yer + 4 - kpk.height)))
    d = ImageDraw.Draw(img)
    # 2) köy ve kasaba (yazının altında, alçak)
    for x, o, duvar, cati in [(1010, 0.8, (236, 214, 170), (186, 74, 52)), (1095, 0.95, (236, 214, 170), (160, 90, 60)),
                              (1180, 0.8, (236, 214, 170), (186, 74, 52)), (1340, 0.95, (220, 200, 230), (90, 100, 150)),
                              (1430, 1.05, (220, 200, 230), (90, 100, 150)), (1520, 0.95, (220, 200, 230), (90, 100, 150))]:
        ev(d, x, yer + 2, o, duvar=duvar, cati=cati)
    agac(d, 1260, yer + 6, 0.9)
    bina(d, 1590, yer, 64, 96, (196, 170, 140), "ucgen", 1)
    bina(d, 1665, yer, 70, 104, (170, 160, 190), None, 2)
    # 3) şehir (sağ, yüksek; yazının sağında)
    for x, w, h, renk, cati, s in [(1745, 90, 230, (150, 150, 186), "anten", 3), (1845, 80, 255, (120, 130, 170), None, 4),
                                    (1935, 110, 360, (96, 108, 150), "anten", 5), (2055, 90, 260, (140, 140, 180), None, 6),
                                    (2155, 120, 330, (110, 120, 160), "kubbe", 7), (2285, 90, 220, (150, 150, 186), None, 8),
                                    (2385, 110, 290, (120, 130, 170), "anten", 9), (2505, 90, 200, (140, 140, 180), None, 10)]:
        bina(d, x, yer, w, h, renk, cati, s)
    # yorum balonları yükseliyor (yorumlar şehri büyütür)
    bf = font(34)
    for x, y, r, renk, yazi, yon in [(565, 640, 40, (236, 240, 244), None, "sag"), (660, 560, 34, SARI, "1", "sag"),
                                      (1822, 588, 32, SARI, "2", "sol")]:
        balon(d, x, y, r, renk, yazi, f=bf, kuyruk=yon)
        if yazi is None:
            for k in (-1, 0, 1):
                d.ellipse([x + k * 14 - 5, y - 5, x + k * 14 + 5, y + 5], fill=KOYU)

    # başlık ve slogan (güvenli alanın ortası)
    cx = BW // 2
    d.text((cx, 620), "YORUMİSTAN", font=font(134), fill=SARI, anchor="mm", stroke_width=8, stroke_fill=KOYU)
    d.text((cx, 734), "Kaderi yorumlar yazar", font=font(60), fill=(250, 246, 236), anchor="mm",
           stroke_width=5, stroke_fill=KOYU)
    img = img.convert("RGB")
    img.save(yol, optimize=True)
    return img


# ---------------------------------------------------------------- önizleme

def daireye_kirp(img, cap):
    k = img.resize((cap, cap), Image.LANCZOS).convert("RGBA")
    k.putalpha(yumusak_daire(cap))
    return k


def onizleme(banner_img, profiller, yol):
    W, H = 2200, 1800
    out = Image.new("RGB", (W, H), (238, 238, 242))
    d = ImageDraw.Draw(out)
    f, fk = font(30), font(24, False)
    # 1) tam banner + kırpma alanları
    sc = 1280 / BW
    kucuk = banner_img.resize((1280, int(BH * sc)), Image.LANCZOS)
    out.paste(kucuk, (40, 70))
    d.text((40, 30), "Banner, TV görünümü (tamamı) ve kırpma alanları", font=f, fill=(30, 30, 40))
    for (x0, y0, x1, y1), renk, ad in [((0, 508, 2560, 931), (60, 140, 255), "Masaüstü 2560x423"),
                                        ((352, 508, 2208, 931), (40, 180, 90), "Tablet 1855x423"),
                                        (GUV, (230, 60, 60), "Telefon, güvenli alan 1546x423")]:
        k = [40 + x0 * sc, 70 + y0 * sc, 40 + x1 * sc, 70 + y1 * sc]
        d.rectangle(k, outline=renk, width=3)
    y = 70 + int(BH * sc) + 14
    for renk, ad in [((60, 140, 255), "Masaüstü 2560x423"), ((40, 180, 90), "Tablet 1855x423"),
                     ((230, 60, 60), "Telefon, güvenli alan 1546x423")]:
        d.rectangle([40, y + 6, 64, y + 30], fill=renk)
        d.text((74, y + 4), ad, font=fk, fill=(30, 30, 40))
        y += 36
    # 2) profil daire kırpma ve küçük boyutlar
    x = 1380
    d.text((x, 30), "Profil resimleri: daire kırpma, 98 ve 40 px", font=f, fill=(30, 30, 40))
    for i, (ad, p) in enumerate(profiller):
        yy = 80 + i * 330
        out.paste(daireye_kirp(p, 280), (x, yy), daireye_kirp(p, 280))
        out.paste(daireye_kirp(p, 98), (x + 310, yy + 90), daireye_kirp(p, 98))
        out.paste(daireye_kirp(p, 40), (x + 430, yy + 119), daireye_kirp(p, 40))
        d.text((x + 500, yy + 125), ad, font=f, fill=(30, 30, 40))
    # 3) telefon görünümü: güvenli alan + profil
    for i, (ad, p) in enumerate(profiller):
        tx, ty, tw = 40 + i * 470, 960, 430
        d.rounded_rectangle([tx - 14, ty - 14, tx + tw + 14, ty + 780], 40, fill=(18, 18, 22))
        ekran = Image.new("RGB", (tw, 760), (255, 255, 255))
        ed = ImageDraw.Draw(ekran)
        ed.rectangle([0, 0, tw, 70], fill=(255, 255, 255))
        ed.text((16, 36), "YouTube", font=font(26), fill=(230, 30, 30), anchor="lm")
        guv = banner_img.crop(GUV)
        bh = int(tw * 423 / 1546) - 20
        guv = guv.resize((tw - 24, bh), Image.LANCZOS)
        m = Image.new("L", guv.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, guv.width - 1, guv.height - 1], 14, fill=255)
        ekran.paste(guv, (12, 80), m)
        ay = 80 + bh + 20
        av = daireye_kirp(p, 98)
        ekran.paste(av, (16, ay), av)
        ed.text((130, ay + 26), "Yorumistan", font=font(30), fill=(15, 15, 15), anchor="lm")
        ed.text((130, ay + 66), "@yorumistan · 0 abone", font=font(20, False), fill=(100, 100, 100), anchor="lm")
        ed.rounded_rectangle([16, ay + 120, tw - 16, ay + 172], 26, fill=(15, 15, 15))
        ed.text((tw / 2, ay + 146), "Abone ol", font=font(24), fill=(255, 255, 255), anchor="mm")
        for k in range(3):
            yy = ay + 210 + k * 140
            ed.rounded_rectangle([16, yy, 180, yy + 110], 10, fill=(225, 225, 230))
            ed.rectangle([196, yy + 10, tw - 30, yy + 30], fill=(225, 225, 230))
            ed.rectangle([196, yy + 44, tw - 120, yy + 60], fill=(235, 235, 238))
        out.paste(ekran, (tx, ty))
        d.text((tx, ty + 790), f"Telefon: {ad}", font=fk, fill=(30, 30, 40))
    # 4) masaüstü şeridi
    x0, y0 = 1000, 1010
    d.text((x0, y0 - 44), "Masaüstü görünümü (2560x423 şerit, küçültülmüş)", font=f, fill=(30, 30, 40))
    serit = banner_img.crop((0, 508, 2560, 931)).resize((1160, int(1160 * 423 / 2560)), Image.LANCZOS)
    out.paste(serit, (x0, y0))
    av = daireye_kirp(profiller[0][1], 80)
    out.paste(av, (x0 + 10, y0 + serit.height + 20), av)
    d.text((x0 + 104, y0 + serit.height + 60), "Yorumistan", font=font(30), fill=(15, 15, 15), anchor="lm")
    out.save(yol, optimize=True)


if __name__ == "__main__":
    a = profil_kurucu(BURASI / "profil-a-kurucu.png")
    b = profil_balon(BURASI / "profil-b-yorum-balonu.png")
    bn = banner(BURASI / "banner.png")
    onizleme(bn, [("A: Kurucu", a), ("B: Yorum balonu", b)], BURASI / "onizleme.png")
    for p in sorted(BURASI.glob("*.png")):
        print(p.name, Image.open(p).size, f"{p.stat().st_size / 1e6:.2f} MB")
