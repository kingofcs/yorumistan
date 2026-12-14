"""Yorumistan karakterleri: çizimler, portre ve karakter kartı.

Karakterler sabittir; her bölümde aynı görünürler. Çizimler 4 kat büyük çizilip küçültülür (pürüzsüz kenar).
  python kod/karakterler.py   -> ornek/karakter-karti.png
"""
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

KOK = Path(__file__).resolve().parent.parent
SS = 4  # süper örnekleme

TEN = (236, 196, 160)
TEN_GOLGE = (208, 164, 128)
CIZGI = (46, 32, 30)


def _bilgi():
    return json.loads((KOK / "veri" / "karakterler.json").read_text(encoding="utf-8"))


class _Kalem:
    """Birim koordinatlarla çizim (x, y birim; s ölçek)."""

    def __init__(self, gen, yuk, s):
        self.s = s * SS
        self.img = Image.new("RGBA", (int(gen * self.s), int(yuk * self.s)), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def p(self, pts):
        return [(x * self.s, y * self.s) for (x, y) in pts]

    def k(self, x0, y0, x1, y1):
        return [x0 * self.s, y0 * self.s, x1 * self.s, y1 * self.s]

    def w(self, v):
        return max(1, int(v * self.s))

    def elips(self, x0, y0, x1, y1, renk, cizgi=True):
        self.d.ellipse(self.k(x0, y0, x1, y1), fill=renk, outline=CIZGI if cizgi else None, width=self.w(1.6) if cizgi else 0)

    def poli(self, pts, renk, cizgi=True):
        self.d.polygon(self.p(pts), fill=renk, outline=CIZGI if cizgi else None, width=self.w(1.6) if cizgi else 0)

    def yuvarlak(self, x0, y0, x1, y1, r, renk, cizgi=True):
        self.d.rounded_rectangle(self.k(x0, y0, x1, y1), int(r * self.s), fill=renk,
                                 outline=CIZGI if cizgi else None, width=self.w(1.6) if cizgi else 0)

    def cizgi(self, pts, renk, kalin):
        self.d.line(self.p(pts), fill=renk, width=self.w(kalin), joint="curve")

    def kol(self, a, b, kalin, renk):
        # dış çizgi + dolgu, uçlar yuvarlak
        self.cizgi([a, b], CIZGI, kalin + 3.2)
        self.cizgi([a, b], renk, kalin)
        for (x, y) in (a, b):
            r = kalin / 2
            self.d.ellipse(self.k(x - r, y - r, x + r, y + r), fill=renk)

    def saydam(self, cizici):
        """Yarı saydam şekil: ayrı katmanda çiz, üstüne bindir (yoksa alfa yerine geçer)."""
        kat = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        cizici(ImageDraw.Draw(kat))
        self.img.alpha_composite(kat)

    def bitir(self):
        return self.img.resize((self.img.width // SS, self.img.height // SS), Image.LANCZOS)


def _yuz(k, cx, cy, kadin=False, ifade="gulumse", bak=0.0):
    """Göz, kaş, burun, ağız. cx, cy kafa merkezi."""
    for sd in (-1, 1):
        ex = cx + sd * 10.5
        k.elips(ex - 5, cy - 3, ex + 5, cy + 8, (252, 250, 246), cizgi=False)
        k.elips(ex - 3.2 + bak * 1.6, cy - 0.5, ex + 3.2 + bak * 1.6, cy + 6.5, (52, 36, 30), cizgi=False)
        k.elips(ex - 1.6 + bak * 1.6, cy + 0.8, ex + 0.2 + bak * 1.6, cy + 2.6, (255, 255, 255), cizgi=False)
        k.cizgi([(ex - 5.5, cy - 1.5), (ex + 5.5, cy - 2)], CIZGI, 1.4)  # üst kapak
        kas_y = cy - 9 if ifade != "sasir" else cy - 12
        ic, dis = (ex - sd * 6, kas_y + 1.5), (ex + sd * 6, kas_y - 1.0)
        k.cizgi([ic, dis], (70, 44, 32) if not kadin else (96, 52, 36), 2.6 if not kadin else 1.9)
    k.cizgi([(cx + 1, cy + 6), (cx + 3, cy + 13), (cx - 1, cy + 14)], TEN_GOLGE, 1.6)  # burun
    if ifade == "sasir":
        k.elips(cx - 3.5, cy + 18, cx + 3.5, cy + 25, (120, 50, 50))
    else:
        k.d.arc(k.k(cx - 8, cy + 11, cx + 8, cy + 23), 20, 160, fill=(130, 60, 54), width=k.w(2.0))
        if kadin:
            k.cizgi([(cx - 4, cy + 21.5), (cx + 4, cy + 21.5)], (196, 106, 100), 1.6)
    for sd in (-1, 1):  # allık
        k.saydam(lambda d, sd=sd: d.ellipse(k.k(cx + sd * 15 - 4.5, cy + 9, cx + sd * 15 + 4.5, cy + 14), fill=(240, 140, 120, 70)))


def kurucu(olcek=1.0, poz="ayakta", ifade="gulumse"):
    """Kurucu: 140x232 birim, ayaklar alt ortada (70, 228). poz: ayakta | el_salla."""
    k = _Kalem(140, 232, olcek)
    tunik, tunik_g = (214, 104, 52), (178, 82, 40)
    pant = (88, 84, 58)
    # bacaklar ve sargılı ayaklar
    k.yuvarlak(50, 140, 67, 218, 7, pant)
    k.yuvarlak(73, 140, 90, 218, 7, pant)
    for x0 in (46, 71):
        k.elips(x0, 210, x0 + 24, 228, (128, 90, 56))
        k.cizgi([(x0 + 5, 214), (x0 + 19, 212)], (170, 130, 86), 1.4)
    # sol kol (arka)
    k.kol((40, 88), (30, 136), 11, tunik_g)
    k.kol((30, 124), (28, 142), 9, TEN)
    # gövde: tunik
    k.poli([(42, 76), (98, 76), (106, 102), (112, 156), (70, 162), (28, 156), (34, 102)], tunik)
    k.poli([(80, 78), (98, 76), (106, 102), (112, 156), (88, 159)], tunik_g, cizgi=False)
    k.cizgi([(42, 76), (98, 76), (106, 102), (112, 156)], CIZGI, 1.6)
    k.cizgi([(58, 78), (70, 96), (82, 78)], tunik_g, 2.0)  # yaka
    k.yuvarlak(31, 118, 109, 128, 4, (150, 110, 70))  # ip kemer
    k.cizgi([(64, 128), (60, 146)], (150, 110, 70), 3)
    k.cizgi([(70, 128), (74, 148)], (150, 110, 70), 3)
    # sağ kol
    if poz == "el_salla":
        k.kol((100, 86), (120, 58), 11, tunik)
        k.kol((120, 58), (126, 30), 9, TEN)
        k.elips(119, 18, 133, 34, TEN)
    else:
        k.kol((100, 88), (110, 136), 11, tunik)
        k.kol((110, 124), (112, 142), 9, TEN)
        k.elips(104, 136, 118, 150, TEN)
    k.elips(22, 136, 36, 150, TEN)
    # boyun ve kafa
    k.yuvarlak(62, 62, 78, 82, 4, TEN_GOLGE)
    k.elips(40, 34, 50, 52, TEN)  # kulaklar
    k.elips(90, 34, 100, 52, TEN)
    k.elips(43, 12, 97, 72, TEN)
    # kısa sakal
    k.saydam(lambda d: d.chord(k.k(47, 24, 93, 71.5), 30, 150, fill=(110, 72, 48, 110)))
    # saç: dağınık tutam
    sac = (74, 46, 30)
    k.d.chord(k.k(40, 4, 100, 56), 180, 360, fill=sac, outline=CIZGI, width=k.w(1.6))
    k.poli([(42, 30), (46, 16), (56, 22), (60, 8), (70, 18), (78, 4), (86, 18), (94, 12), (98, 30)], sac, cizgi=False)
    k.poli([(42, 30), (40, 44), (48, 34)], sac, cizgi=False)
    k.poli([(98, 30), (100, 44), (92, 34)], sac, cizgi=False)
    k.cizgi([(56, 18), (62, 28)], (110, 72, 48), 1.6)
    k.cizgi([(76, 12), (80, 26)], (110, 72, 48), 1.6)
    _yuz(k, 70, 38, ifade=ifade)
    return k.bitir()


def kopek(olcek=1.0, dost=False):
    """Köpek: yana bakan, 170x120 birim, ayaklar altta. dost=True boynunda turuncu bez."""
    k = _Kalem(170, 120, olcek)
    kara, beyaz = (38, 34, 40), (246, 242, 236)
    k.cizgi([(130, 58), (150, 40), (160, 30)], CIZGI, 9)  # kuyruk
    k.cizgi([(130, 58), (150, 40), (160, 30)], kara, 6)
    for x in (52, 66, 108, 122):  # bacaklar
        k.yuvarlak(x - 5, 70, x + 5, 112, 5, kara)
        k.elips(x - 7, 104, x + 8, 115, beyaz)
    k.elips(40, 38, 142, 84, kara)  # gövde
    k.elips(52, 60, 100, 84, beyaz, cizgi=False)  # göğüs ve karın
    k.elips(12, 14, 64, 62, kara)  # kafa
    k.elips(2, 36, 34, 58, beyaz)  # burun kısmı
    k.elips(0, 38, 9, 46, (20, 18, 22), cizgi=False)
    k.d.arc(k.k(6, 44, 22, 56), 20, 150, fill=CIZGI, width=k.w(1.6))
    k.elips(26, 26, 36, 36, (252, 250, 246), cizgi=False)
    k.elips(28, 28, 34, 35, (60, 40, 24), cizgi=False)
    k.elips(29, 28.5, 31, 30.5, (255, 255, 255), cizgi=False)
    k.poli([(44, 18), (54, 0), (60, 22)], kara)  # dik kulak
    k.poli([(52, 22), (70, 20), (66, 46)], (60, 54, 62))  # düşük kulak
    k.elips(14, 16, 30, 28, beyaz, cizgi=False)  # alın lekesi
    if dost:
        k.poli([(46, 52), (66, 50), (60, 70)], (214, 104, 52))
        k.yuvarlak(40, 46, 70, 54, 3, (214, 104, 52))
    return k.bitir()


def yolcu(olcek=1.0, ifade="gulumse"):
    """Yolcu: 150x240 birim, ayaklar alt ortada (72, 236)."""
    k = _Kalem(150, 240, olcek)
    pel, pel_g = (40, 128, 140), (28, 96, 106)
    sac = (120, 62, 40)
    k.cizgi([(122, 60), (128, 236)], CIZGI, 6)  # sopa
    k.cizgi([(122, 60), (128, 236)], (140, 100, 62), 3.6)
    # uzun saç: omuzların arkasına düşer
    k.poli([(42, 30), (102, 30), (110, 96), (96, 120), (48, 120), (34, 96)], sac)
    # pelerin
    k.poli([(44, 78), (100, 78), (118, 214), (72, 220), (26, 214)], pel)
    k.poli([(84, 80), (100, 78), (118, 214), (94, 217)], pel_g, cizgi=False)
    k.cizgi([(44, 78), (26, 214), (72, 220), (118, 214), (100, 78)], CIZGI, 1.6)
    k.poli([(62, 82), (82, 82), (86, 206), (58, 206)], (232, 216, 180))  # iç giysi
    k.yuvarlak(54, 128, 90, 136, 3, (150, 110, 70))
    k.cizgi([(98, 84), (44, 150)], (110, 76, 46), 4)  # çanta askısı
    k.yuvarlak(30, 144, 56, 170, 5, (140, 96, 58))
    for x0 in (52, 76):  # çizmeler
        k.yuvarlak(x0, 206, x0 + 18, 232, 6, (78, 54, 40))
    k.kol((104, 90), (122, 70), 10, pel)  # sopayı tutan kol
    k.elips(114, 62, 128, 76, TEN)
    # boyun açık, kapüşon arkada
    k.d.chord(k.k(38, 62, 106, 100), 180, 360, fill=pel_g, outline=CIZGI, width=k.w(1.6))
    k.yuvarlak(64, 62, 80, 84, 4, TEN_GOLGE)
    k.elips(45, 14, 99, 74, TEN)
    # saç: ortadan ayrık, yüzü çerçeveler
    k.d.chord(k.k(42, 6, 102, 58), 180, 360, fill=sac, outline=CIZGI, width=k.w(1.6))
    k.poli([(44, 32), (40, 70), (50, 46)], sac, cizgi=False)
    k.poli([(100, 32), (104, 70), (94, 46)], sac, cizgi=False)
    k.cizgi([(72, 8), (70, 26)], (150, 84, 56), 1.6)
    _yuz(k, 72, 40, kadin=True, ifade=ifade)
    return k.bitir()


def portre(kim="kurucu", cap=300, ifade="gulumse"):
    """Yuvarlak yakın çekim (kafa ve omuz)."""
    if kim == "kurucu":
        tam = kurucu(olcek=cap / 92, ifade=ifade)
        merkez = (70, 44)
    elif kim == "yolcu":
        tam = yolcu(olcek=cap / 92, ifade=ifade)
        merkez = (72, 46)
    else:
        tam = kopek(olcek=cap / 80, dost=True)
        merkez = (36, 40)
    o = tam.width / {"kurucu": 140, "yolcu": 150}.get(kim, 170)
    cx, cy = merkez[0] * o, merkez[1] * o + cap * 0.14
    kes = tam.crop((int(cx - cap / 2), int(cy - cap / 2), int(cx + cap / 2), int(cy + cap / 2)))
    zemin = Image.new("RGBA", (cap, cap), (0, 0, 0, 0))
    ImageDraw.Draw(zemin).ellipse([0, 0, cap - 1, cap - 1], fill=(250, 214, 150, 255))
    zemin.alpha_composite(kes)
    maske = Image.new("L", (cap * 4, cap * 4), 0)
    ImageDraw.Draw(maske).ellipse([0, 0, cap * 4 - 1, cap * 4 - 1], fill=255)
    maske = maske.resize((cap, cap), Image.LANCZOS)
    sonuc = Image.new("RGBA", (cap + 16, cap + 16), (0, 0, 0, 0))
    halka = Image.new("L", ((cap + 16) * 4, (cap + 16) * 4), 0)
    ImageDraw.Draw(halka).ellipse([0, 0, (cap + 16) * 4 - 1, (cap + 16) * 4 - 1], fill=255)
    sonuc.paste((255, 220, 120, 255), (0, 0), halka.resize((cap + 16, cap + 16), Image.LANCZOS))
    sonuc.paste(zemin, (8, 8), maske)
    return sonuc


def karakter_karti(yol, font):
    """1080x1350 karakter kartı. font: sehir.font fonksiyonu."""
    W, H = 1080, 1350
    bilgi = _bilgi()
    img = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(30 + 40 * t), int(26 + 30 * t), int(64 + 20 * t)))
    d.text((W / 2, 70), "YORUMİSTAN", font=font(76), fill=(255, 220, 120), anchor="mm",
           stroke_width=5, stroke_fill=(20, 16, 34))
    d.text((W / 2, 140), "Karakterler", font=font(44, False), fill=(235, 235, 250), anchor="mm")
    kutular = [(40, 190, 530, 740), (550, 190, 1040, 740), (40, 760, 530, 1310), (550, 760, 1040, 1310)]
    sira = [("kurucu", kurucu(1.45, poz="el_salla")), ("kopek", kopek(2.0, dost=True)),
            ("yolcu", yolcu(1.4)), ("anlatici", None)]
    for (x0, y0, x1, y1), (kod, resim) in zip(kutular, sira):
        kat = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(kat).rounded_rectangle((x0, y0, x1, y1), 34, fill=(255, 255, 255, 34),
                                              outline=(255, 220, 120, 120), width=3)
        img.alpha_composite(kat)
        b = bilgi[kod]
        cx = (x0 + x1) // 2
        alt = y0 + 380
        if resim is not None:
            golge = Image.new("RGBA", img.size, (0, 0, 0, 0))
            ImageDraw.Draw(golge).ellipse([cx - 110, alt - 14, cx + 110, alt + 14], fill=(0, 0, 0, 70))
            img.alpha_composite(golge.filter(ImageFilter.GaussianBlur(4)))
            img.alpha_composite(resim, (cx - resim.width // 2, alt - resim.height + 6))
        else:
            # anlatıcı: ses dalgası simgesi
            cy = alt - 170
            d.ellipse([cx - 120, cy - 120, cx + 120, cy + 120], fill=(255, 220, 120))
            for n, h in enumerate((40, 90, 140, 90, 40)):
                x = cx - 72 + n * 36
                d.rounded_rectangle([x - 11, cy - h / 2, x + 11, cy + h / 2], 11, fill=(40, 30, 70))
        ty = alt + 34
        d.text((cx, ty), b["ad"], font=font(50), fill=(255, 220, 120), anchor="mm")
        y = ty + 52
        for s in b.get("kart", []):
            d.text((cx, y), s, font=font(29, False), fill=(232, 232, 245), anchor="mm")
            y += 38
    img.convert("RGB").save(yol, quality=93)
    return yol


def _bol(metin, f, gen):
    kelimeler, satirlar, s = metin.split(), [], ""
    for k in kelimeler:
        dene = (s + " " + k).strip()
        if f.getlength(dene) <= gen:
            s = dene
        else:
            satirlar.append(s)
            s = k
    if s:
        satirlar.append(s)
    return satirlar


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import sehir
    hedef = KOK / "ornek"
    hedef.mkdir(exist_ok=True)
    print(karakter_karti(hedef / "karakter-karti.png", sehir.font))
