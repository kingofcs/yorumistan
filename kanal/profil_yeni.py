"""Yorumistan profil resmi, ikinci tur: üç farklı fikir + karşılaştırma önizlemesi.
  python kanal/profil_yeni.py
C: izometrik ada (oyundaki vadi haritası), D: yol ayrımı (Y harfi bir seçim yolu), E: arma (kalkan, ateş, yorum).
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw

from kanal_gorselleri import (BURASI, GUV, KOYU, SARI, CIZGI, dikey_gradyan, daireye_kirp, font)

N, S = 800, 4  # çıktı boyu, süper örnekleme
M = N * S


def yildizlar(d, adet, alt, w=M, r0=1.5 * S, renk=(255, 250, 220)):
    for k in range(adet):
        x = (math.sin(k * 12.98) * 43758.5) % 1 * w
        y = (math.sin(k * 78.23) * 13758.5) % 1 * alt
        r = r0 + (k % 3) * S
        d.ellipse([x - r, y - r, x + r, y + r], fill=renk)


def bitir(img, yol):
    out = img.resize((N, N), Image.LANCZOS).convert("RGB")
    out.save(yol, optimize=True)
    return out


def ates(d, x, y, o):
    for k in range(3):
        d.line([(x - 30 * o + k * 10 * o, y + 6 * o), (x + 30 * o - k * 10 * o, y - 6 * o)], fill=(100, 66, 40), width=int(9 * o))
    for k, h in enumerate((0.75, 1.0, 0.9, 0.7)):
        ox = (k - 1.5) * 11 * o
        d.polygon([(x + ox - 14 * o, y), (x + ox + 14 * o, y), (x + ox, y - 58 * o * h)], fill=(255, 150 + 30 * k, 40))
    d.polygon([(x - 9 * o, y), (x + 9 * o, y), (x, y - 28 * o)], fill=(255, 235, 140))


def agac(d, x, y, o):
    d.rectangle([x - 5 * o, y - 30 * o, x + 5 * o, y], fill=(110, 74, 46))
    for r, dy, renk in [(30, 40, (46, 120, 66)), (24, 62, (58, 140, 76)), (16, 80, (72, 160, 88))]:
        d.ellipse([x - r * o, y - dy * o - r * o, x + r * o, y - dy * o + r * o], fill=renk)


# ---------------------------------------------------------------- C: ada

def profil_ada(yol):
    img = dikey_gradyan(M, M, [(0, (36, 32, 80)), (1, (64, 52, 120))])
    d = ImageDraw.Draw(img)
    yildizlar(d, 40, M * 0.45)
    cx, ust = M / 2, 300 * S
    tw, th, n = 134 * S, 67 * S, 5

    def iso(i, j):
        return cx + (i - j) * tw / 2, ust + (i + j) * th / 2

    kal = 60 * S
    sol = [iso(0, n), iso(n, n), (iso(n, n)[0], iso(n, n)[1] + kal), (iso(0, n)[0], iso(0, n)[1] + kal)]
    sag = [iso(n, 0), iso(n, n), (iso(n, n)[0], iso(n, n)[1] + kal), (iso(n, 0)[0], iso(n, 0)[1] + kal)]
    d.polygon(sol, fill=(134, 94, 62), outline=KOYU, width=4 * S)
    d.polygon(sag, fill=(104, 70, 46), outline=KOYU, width=4 * S)
    for i in range(n):
        for j in range(n):
            nehir = j == 2 or (j == 3 and i == 0)
            g = ((i * 7 + j * 3) % 5) / 5
            renk = (58 + int(12 * g), 140 + int(14 * g), 205) if nehir else (118 + int(20 * g), 186 + int(14 * g), 92 + int(12 * g))
            d.polygon([iso(i, j), iso(i + 1, j), iso(i + 1, j + 1), iso(i, j + 1)], fill=renk)
    d.polygon([iso(0, 0), iso(n, 0), iso(n, n), iso(0, n)], outline=KOYU, width=4 * S)

    def merkez(i, j):
        return iso(i + 0.5, j + 0.5)

    # sol arka: ağaçlar; ön sol: ateş; sağ: evler ve bir kule (büyüme)
    for (i, j) in [(0, 0), (1, 0), (0, 1)]:
        x, y = merkez(i, j)
        agac(d, x, y + 6 * S, 1.6 * S)
    x, y = merkez(1, 4)
    ates(d, x, y, 1.5 * S)
    for (i, j, o) in [(3, 0, 1.2), (4, 1, 1.3), (3, 4, 1.1)]:
        x, y = merkez(i, j)
        w, h = 60 * S * o, 44 * S * o
        d.rectangle([x - w / 2, y - h, x + w / 2, y], fill=(236, 214, 170), outline=KOYU, width=3 * S)
        d.polygon([(x - w / 2 - 8 * S, y - h), (x, y - h - 36 * S * o), (x + w / 2 + 8 * S, y - h)], fill=(186, 74, 52), outline=KOYU, width=3 * S)
        d.rectangle([x - 7 * S, y - 24 * S * o, x + 7 * S, y], fill=(110, 74, 46))
    x, y = merkez(4, 3)
    w, h = 64 * S, 190 * S
    d.rectangle([x - w / 2, y - h, x + w / 2, y], fill=(110, 120, 160), outline=KOYU, width=3 * S)
    for r in range(7):
        for c in range(2):
            px, py = x - 20 * S + c * 26 * S, y - h + 16 * S + r * 24 * S
            d.rectangle([px, py, px + 14 * S, py + 14 * S], fill=(255, 214, 120) if (r + c) % 3 else (60, 64, 96))
    d.line([(x, y - h), (x, y - h - 40 * S)], fill=KOYU, width=4 * S)
    d.ellipse([x - 7 * S, y - h - 48 * S, x + 7 * S, y - h - 34 * S], fill=(255, 110, 90))
    # köprü
    x, y = merkez(2, 2)
    d.polygon([(x - 34 * S, y - 4 * S), (x + 6 * S, y - 22 * S), (x + 34 * S, y + 4 * S), (x - 6 * S, y + 22 * S)], fill=(160, 112, 70), outline=KOYU, width=2 * S)
    return bitir(img, yol)


# ---------------------------------------------------------------- D: yol ayrımı

def profil_yol(yol):
    img = dikey_gradyan(M, M, [(0, (34, 30, 78)), (0.30, (110, 80, 150)), (0.47, (252, 160, 112)), (0.55, (252, 190, 130)), (1, (252, 190, 130))])
    d = ImageDraw.Draw(img)
    yildizlar(d, 30, M * 0.25)
    ufuk = 430 * S
    # tepeler ve çayır
    pts = [(0, M)]
    for x in range(0, M + 1, 16):
        pts.append((x, ufuk - 40 * S * (0.5 + 0.5 * math.sin(x / (120 * S) + 1.3))))
    pts.append((M, M))
    d.polygon(pts, fill=(70, 120, 90))
    d.rectangle([0, ufuk, M, M], fill=(118, 186, 92))
    d.rectangle([0, ufuk + 150 * S, M, M], fill=(104, 172, 84))
    # Y biçimli yol: alttan gelen gövde, ufukta iki kola ayrılır
    cx = M / 2
    catal = ufuk + 120 * S
    yol_ici = [(cx - 120 * S, M), (cx - 60 * S, catal), (cx - 230 * S, ufuk + 6 * S), (cx - 170 * S, ufuk + 6 * S),
               (cx, catal - 40 * S), (cx + 170 * S, ufuk + 6 * S), (cx + 230 * S, ufuk + 6 * S), (cx + 60 * S, catal), (cx + 120 * S, M)]
    d.polygon(yol_ici, fill=(232, 212, 156), outline=KOYU, width=10 * S)
    # ortadaki kesik çizgiler
    for a, b in [((cx, M), (cx, catal + 10 * S))]:
        for k in range(4):
            y0 = M - k * 70 * S
            d.line([(cx, y0 - 10 * S), (cx, y0 - 46 * S)], fill=(255, 255, 255), width=10 * S)
    # sol kolun ucunda kamp ateşi, sağ kolun ucunda şehir
    ates(d, cx - 220 * S, ufuk - 4 * S, 1.5 * S)
    for x, w, h in [(cx + 150 * S, 44 * S, 130 * S), (cx + 196 * S, 56 * S, 190 * S), (cx + 254 * S, 44 * S, 110 * S)]:
        d.rectangle([x, ufuk - h, x + w, ufuk], fill=(110, 120, 160), outline=KOYU, width=3 * S)
        for r in range(int(h // (28 * S))):
            d.rectangle([x + 12 * S, ufuk - h + 12 * S + r * 28 * S, x + w - 12 * S, ufuk - h + 24 * S + r * 28 * S], fill=(255, 214, 120))
    # üstte büyük Y harfi değil: yolun kendisi harf; tepede küçük yorum balonu
    bx, by, r = cx, 190 * S, 88 * S
    d.ellipse([bx - r - 8 * S, by - r * 0.8 - 8 * S, bx + r + 8 * S, by + r * 0.8 + 8 * S], fill=KOYU)
    d.polygon([(bx - 10 * S, by + 60 * S), (bx, by + 120 * S), (bx + 30 * S, by + 60 * S)], fill=KOYU)
    d.ellipse([bx - r, by - r * 0.8, bx + r, by + r * 0.8], fill=SARI)
    d.polygon([(bx - 2 * S, by + 60 * S), (bx + 2 * S, by + 102 * S), (bx + 22 * S, by + 60 * S)], fill=SARI)
    d.text((bx, by + 2 * S), "?", font=font(120 * S), fill=KOYU, anchor="mm")
    return bitir(img, yol)


# ---------------------------------------------------------------- E: arma

def profil_arma(yol):
    img = dikey_gradyan(M, M, [(0, (36, 32, 80)), (1, (24, 20, 56))])
    d = ImageDraw.Draw(img)
    yildizlar(d, 36, M)
    cx = M / 2

    def kalkan(pay):
        u, a = 120 * S - pay, 720 * S + pay
        sx = 250 * S + pay
        pts = [(cx - sx, u)]
        for t in [k / 20 for k in range(21)]:
            pts.append((cx - sx + 2 * sx * t, u + 26 * S * math.sin(math.pi * t)))  # hafif bombe
        pts = [(cx - sx, u), (cx + sx, u)]
        for t in [k / 24 for k in range(25)]:  # sağ kenar aşağı, sivri uca
            y = u + (a - u) * t
            x = cx + sx * (1 - t ** 2.2)
            pts.append((x, y))
        for t in [k / 24 for k in range(24, -1, -1)]:
            y = u + (a - u) * t
            x = cx - sx * (1 - t ** 2.2)
            pts.append((x, y))
        return pts

    d.polygon(kalkan(26 * S), fill=KOYU)
    d.polygon(kalkan(14 * S), fill=SARI)
    d.polygon(kalkan(0), fill=(44, 40, 96))
    # kalkanın içi: vadi, ateş ve üstte yorum balonu
    ic = Image.new("RGBA", (M, M), (0, 0, 0, 0))
    idr = ImageDraw.Draw(ic)
    pts = [(0, M)]
    for x in range(0, M + 1, 16):
        pts.append((x, 470 * S - 40 * S * (0.5 + 0.5 * math.sin(x / (110 * S) + 0.6))))
    pts.append((M, M))
    idr.polygon(pts, fill=(70, 120, 90))
    idr.rectangle([0, 520 * S, M, M], fill=(118, 186, 92))
    ates(idr, cx, 560 * S, 2.6 * S)
    agac(idr, cx - 165 * S, 540 * S, 1.5 * S)
    agac(idr, cx + 165 * S, 540 * S, 1.5 * S)
    maske = Image.new("L", (M, M), 0)
    ImageDraw.Draw(maske).polygon(kalkan(0), fill=255)
    img.paste(ic, (0, 0), Image.composite(ic.getchannel("A"), Image.new("L", (M, M), 0), maske))
    d = ImageDraw.Draw(img)
    bx, by, r = cx, 290 * S, 120 * S
    d.ellipse([bx - r - 10 * S, by - r * 0.78 - 10 * S, bx + r + 10 * S, by + r * 0.78 + 10 * S], fill=KOYU)
    d.polygon([(bx - 70 * S, by + 60 * S), (bx - 110 * S, by + 150 * S), (bx - 10 * S, by + 80 * S)], fill=KOYU)
    d.ellipse([bx - r, by - r * 0.78, bx + r, by + r * 0.78], fill=(250, 246, 236))
    d.polygon([(bx - 62 * S, by + 60 * S), (bx - 92 * S, by + 128 * S), (bx - 18 * S, by + 76 * S)], fill=(250, 246, 236))
    d.text((bx, by + 4 * S), "Y", font=font(150 * S), fill=KOYU, anchor="mm")
    # üstte üç yıldız (rozet)
    for k, dx in enumerate((-110, 0, 110)):
        x, y, R = cx + dx * S, 72 * S if dx == 0 else 84 * S, 26 * S
        pts = []
        for m in range(10):
            a = -math.pi / 2 + m * math.pi / 5
            rr = R if m % 2 == 0 else R * 0.45
            pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
        d.polygon(pts, fill=SARI, outline=KOYU, width=3 * S)
    return bitir(img, yol)


# ---------------------------------------------------------------- karşılaştırma

def karsilastirma(secenekler, banner_img, yol):
    W, H = 2100, 1520
    out = Image.new("RGB", (W, H), (238, 238, 242))
    d = ImageDraw.Draw(out)
    f, fk = font(32), font(24, False)
    d.text((40, 30), "Yeni profil fikirleri: daire kırpma, 98 px ve 40 px", font=f, fill=(30, 30, 40))
    for i, (ad, p) in enumerate(secenekler):
        x = 40 + i * 690
        for cap, dx, dy in [(300, 0, 90), (98, 330, 190), (40, 450, 219)]:
            k = daireye_kirp(p, cap)
            out.paste(k, (x + dx, dy), k)
        d.text((x, 410), ad, font=font(30), fill=(30, 30, 40))
    # telefon görünümleri
    for i, (ad, p) in enumerate(secenekler):
        tx, ty, tw = 40 + i * 690, 500, 430
        d.rounded_rectangle([tx - 14, ty - 14, tx + tw + 14, ty + 520], 40, fill=(18, 18, 22))
        ekran = Image.new("RGB", (tw, 500), (255, 255, 255))
        ed = ImageDraw.Draw(ekran)
        ed.text((16, 36), "YouTube", font=font(26), fill=(230, 30, 30), anchor="lm")
        bh = int(tw * 423 / 1546) - 20
        guv = banner_img.crop(GUV).resize((tw - 24, bh), Image.LANCZOS)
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
        # yorum satırında küçük avatar (40 px)
        yy = ay + 200
        av2 = daireye_kirp(p, 40)
        ekran.paste(av2, (16, yy), av2)
        ed.text((66, yy + 12), "@yorumistan", font=font(18), fill=(15, 15, 15), anchor="lm")
        ed.text((66, yy + 34), "Oylama başladı, yorumlara yaz!", font=font(18, False), fill=(60, 60, 60), anchor="lm")
        out.paste(ekran, (tx, ty))
    # karanlık mod şeridi
    d.rectangle([0, 1080, W, H], fill=(15, 15, 15))
    d.text((40, 1110), "Karanlık mod", font=f, fill=(240, 240, 240))
    for i, (ad, p) in enumerate(secenekler):
        x = 40 + i * 690
        for cap, dx in [(200, 0), (98, 230), (40, 350)]:
            k = daireye_kirp(p, cap)
            out.paste(k, (x + dx, 1170 + (200 - cap) // 2), k)
        d.text((x, 1400), ad, font=fk, fill=(220, 220, 220))
    out.save(yol, optimize=True)


if __name__ == "__main__":
    c = profil_ada(BURASI / "profil-c-ada.png")
    dd = profil_yol(BURASI / "profil-d-yol-ayrimi.png")
    e = profil_arma(BURASI / "profil-e-arma.png")
    bn = Image.open(BURASI / "banner.png").convert("RGB")
    karsilastirma([("C: Ada", c), ("D: Yol ayrımı", dd), ("E: Arma", e)], bn, BURASI / "onizleme-profil-2.png")
    for p in sorted(BURASI.glob("profil-[cde]*.png")) + [BURASI / "onizleme-profil-2.png"]:
        print(p.name, Image.open(p).size, f"{p.stat().st_size / 1e6:.2f} MB")
