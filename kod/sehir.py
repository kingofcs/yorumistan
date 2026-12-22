"""Yorumistan çizim motoru: izometrik vadi, karakter, yazılar ve kodla sentezlenen ses.
Çıktı: 1080x1920, 30 fps, H.264 + AAC mp4. Tarayıcı ya da ücretli araç gerekmez."""
import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import karakterler
import resimli

W, H, FPS = 1080, 1920, 30
SR = 44100
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
for aday in [FONT_DIR, Path("/usr/share/fonts/truetype/dejavu-fonts"), Path("C:/Windows/Fonts")]:
    if (aday / "DejaVuSans-Bold.ttf").exists():
        FONT_DIR = aday
        break


_FONTLAR = {}


def araclari_hazirla():
    """Video çizmeden hemen önce çağrılır. GitHub'da ffmpeg ya da yazı tipi yoksa o an kurar.
    Böylece bölüm çizilmeyen saatlerde kurulum yapılmaz, GitHub dakikası boşa gitmez."""
    global FONT_DIR
    import os
    import shutil
    import subprocess
    if shutil.which("ffmpeg") and (FONT_DIR / "DejaVuSans-Bold.ttf").exists():
        return
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    subprocess.run("sudo apt-get update -qq && sudo apt-get install -y -qq ffmpeg fonts-dejavu-core",
                   shell=True, check=True)
    for aday in [Path("/usr/share/fonts/truetype/dejavu"), Path("/usr/share/fonts/truetype/dejavu-fonts")]:
        if (aday / "DejaVuSans-Bold.ttf").exists():
            FONT_DIR = aday
            _FONTLAR.clear()
            break


def font(boy, kalin=True):
    anahtar = (boy, kalin)
    if anahtar not in _FONTLAR:
        adlar = (["DejaVuSans-Bold.ttf", "arialbd.ttf"] if kalin else ["DejaVuSans.ttf", "arial.ttf"])
        for ad in adlar:
            try:
                _FONTLAR[anahtar] = ImageFont.truetype(str(FONT_DIR / ad), boy)
                break
            except OSError:
                continue
        else:
            raise RuntimeError("DejaVu ya da Arial yazı tipi bulunamadı")
    return _FONTLAR[anahtar]


def lerp(a, b, t):
    return a + (b - a) * t


def renk_lerp(a, b, t):
    return tuple(int(lerp(x, y, t)) for x, y in zip(a, b))


def kolay(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def aralik(t, bas, son):
    return max(0.0, min(1.0, (t - bas) / max(1e-6, son - bas)))


# ---------------------------------------------------------------- dünya

CX, UST = 540, 760          # haritanın en üst köşesi
TW, TH = 96, 48             # karo genişliği ve yüksekliği
N = 11                      # 11x11 karo


def iso(i, j):
    return CX + (i - j) * TW / 2, UST + (i + j) * TH / 2


def nehir_mi(i, j):
    # vadinin sağ arkasından sol önüne kıvrılan nehir
    merkez = 2.2 + 0.55 * i + 1.1 * math.sin(i * 0.6)
    return abs(j - merkez) < 0.75


AGACLAR = [(0, 6), (1, 8), (0, 9), (2, 10), (1, 10), (3, 9), (0, 10), (8, 0), (9, 1), (10, 0), (10, 2),
           (9, 3), (7, 0), (10, 4), (8, 2), (0, 4), (1, 5)]
KAYALAR = [(6, 9), (9, 6), (4, 1)]
KARAKTER_KARO = (6.0, 7.6)


def _gurultu(i, j):
    return (math.sin(i * 12.9898 + j * 78.233) * 43758.5453) % 1


def arazi_ciz(mevsim="yaz"):
    """Sabit arazi katmanı (RGBA). Her bölümde aynı açı, böylece büyüme gözle takip edilir."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # arka tepeler
    for k, (renk, taban, gen) in enumerate([((70, 120, 90), 720, 1.0), ((90, 145, 100), 745, 0.8)]):
        noktalar = [(0, H)]
        for x in range(0, W + 1, 20):
            y = taban - 90 * gen * (0.5 + 0.5 * math.sin(x / 170 + k * 2.1)) - 40 * math.sin(x / 63 + k)
            noktalar.append((x, y))
        noktalar.append((W, H))
        d.polygon(noktalar, fill=renk + (255,))
    # zemin kalınlığı (ön yüzler)
    kal = 38
    sol = [iso(0, N), iso(N, N), (iso(N, N)[0], iso(N, N)[1] + kal), (iso(0, N)[0], iso(0, N)[1] + kal)]
    sag = [iso(N, 0), iso(N, N), (iso(N, N)[0], iso(N, N)[1] + kal), (iso(N, 0)[0], iso(N, 0)[1] + kal)]
    d.polygon(sol, fill=(120, 84, 56, 255))
    d.polygon(sag, fill=(98, 66, 44, 255))
    # karolar
    for i in range(N):
        for j in range(N):
            p = [iso(i, j), iso(i + 1, j), iso(i + 1, j + 1), iso(i, j + 1)]
            g = _gurultu(i, j)
            if nehir_mi(i + 0.5, j + 0.5):
                renk = renk_lerp((58, 140, 205), (70, 155, 215), g)
            elif mevsim == "kis":
                renk = renk_lerp((225, 232, 240), (240, 245, 250), g)
            else:
                renk = renk_lerp((118, 186, 92), (138, 200, 104), g)
            d.polygon(p, fill=renk + (255,))
    # nehir kıyısı kumu
    for i in range(N):
        for j in range(N):
            if not nehir_mi(i + 0.5, j + 0.5) and (nehir_mi(i + 0.5, j + 1.5) or nehir_mi(i + 0.5, j - 0.5)):
                x, y = iso(i + 0.5, j + 0.5)
                d.ellipse([x - 16, y - 6, x + 16, y + 6], fill=(214, 196, 140, 255))
    for (i, j) in KAYALAR:
        x, y = iso(i + 0.5, j + 0.5)
        d.ellipse([x - 22, y - 16, x + 22, y + 10], fill=(128, 128, 136, 255))
        d.ellipse([x - 14, y - 20, x + 10, y - 2], fill=(160, 160, 168, 255))
    return img


def agac_ciz(d, x, y, olcek=1.0):
    d.rectangle([x - 5 * olcek, y - 30 * olcek, x + 5 * olcek, y], fill=(110, 74, 46))
    for k, (r, dy, renk) in enumerate([(30, 40, (46, 120, 66)), (24, 62, (58, 140, 76)), (16, 80, (72, 160, 88))]):
        r *= olcek
        dy *= olcek
        d.ellipse([x - r, y - dy - r, x + r, y - dy + r], fill=renk)


def agaclar_katmani():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for (i, j) in sorted(AGACLAR, key=lambda a: a[0] + a[1]):
        x, y = iso(i + 0.5, j + 0.5)
        agac_ciz(d, x, y + 8, 1.0 + 0.25 * _gurultu(j, i))
    return img


def insan_sprite(gomlek=(200, 60, 60), boy=1.0):
    s = Image.new("RGBA", (60, 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(s)
    d.line([(24, 70), (22, 104)], fill=(60, 50, 70), width=7)
    d.line([(36, 70), (38, 104)], fill=(60, 50, 70), width=7)
    d.rounded_rectangle([16, 34, 44, 76], 8, fill=gomlek)
    d.line([(17, 40), (8, 66)], fill=gomlek, width=7)
    d.line([(43, 40), (52, 66)], fill=gomlek, width=7)
    d.ellipse([18, 6, 42, 32], fill=(236, 196, 160))
    d.chord([17, 3, 43, 24], 180, 360, fill=(70, 44, 30))
    return s


def ates_ciz(d, x, y, t):
    for k in range(3):
        d.line([(x - 30 + k * 10, y + 6), (x + 30 - k * 10, y - 6)], fill=(100, 66, 40), width=9)
    for k in range(4):
        f = 0.6 + 0.4 * math.sin(t * 14 + k * 1.7)
        h = 58 * f
        ox = (k - 1.5) * 11
        d.polygon([(x + ox - 14, y), (x + ox + 14, y), (x + ox, y - h)], fill=(255, 150 + 30 * k, 40))
    d.polygon([(x - 9, y), (x + 9, y), (x, y - 28)], fill=(255, 235, 140))


def barinak_ciz(d, x, y):
    d.polygon([(x - 50, y + 10), (x + 20, y - 60), (x + 50, y + 10)], fill=(126, 90, 54))
    d.polygon([(x - 30, y + 10), (x + 20, y - 40), (x + 30, y + 10)], fill=(70, 48, 30))
    for k in range(6):
        d.line([(x - 50 + k * 12, y + 10), (x + 20, y - 60)], fill=(150, 110, 70), width=2)


def kuyu_ciz(d, x, y):
    d.ellipse([x - 30, y - 14, x + 30, y + 14], fill=(140, 140, 150))
    d.ellipse([x - 20, y - 9, x + 20, y + 9], fill=(40, 60, 90))
    d.line([(x - 26, y), (x - 26, y - 50)], fill=(110, 74, 46), width=5)
    d.line([(x + 26, y), (x + 26, y - 50)], fill=(110, 74, 46), width=5)
    d.line([(x - 30, y - 50), (x + 30, y - 50)], fill=(110, 74, 46), width=6)


BINA_KARO = {"ates": (6.4, 8.9), "barinak": (4.6, 7.9), "kuyu": (7.6, 7.2)}


# ---------------------------------------------------------------- gökyüzü

GECE = ((10, 14, 38), (34, 36, 78))
SAFAK = ((70, 76, 150), (252, 160, 112))
GUNDUZ = ((96, 170, 236), (196, 228, 248))


def gok(p):
    """p: 0 gece, 0.5 şafak, 1 gündüz -> (üst, alt) renk."""
    if p < 0.5:
        k = kolay(p / 0.5)
        return renk_lerp(GECE[0], SAFAK[0], k), renk_lerp(GECE[1], SAFAK[1], k)
    k = kolay((p - 0.5) / 0.5)
    return renk_lerp(SAFAK[0], GUNDUZ[0], k), renk_lerp(SAFAK[1], GUNDUZ[1], k)


_Y = np.linspace(0, 1, 900, dtype=np.float32)[:, None, None]


def gok_dizisi(p):
    ust, alt = gok(p)
    ust = np.array(ust, np.float32)
    alt = np.array(alt, np.float32)
    g = ust * (1 - _Y) + alt * _Y
    return np.broadcast_to(g, (900, W, 3))


def isik(p):
    """Araziye vurulan ışık çarpanı."""
    gece, safak, gun = np.array([0.32, 0.36, 0.6]), np.array([1.0, 0.82, 0.72]), np.array([1.0, 1.0, 1.0])
    if p < 0.5:
        return gece + (safak - gece) * kolay(p / 0.5)
    return safak + (gun - safak) * kolay((p - 0.5) / 0.5)


GUNES = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
for _r, _al in [(150, 40), (110, 70), (80, 255)]:
    _k = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
    ImageDraw.Draw(_k).ellipse([150 - _r, 150 - _r, 150 + _r, 150 + _r], fill=(255, 236, 170, _al))
    GUNES.alpha_composite(_k)

YILDIZLAR = [(int(_gurultu(k, 1) * W), int(_gurultu(1, k) * 600), 1 + int(_gurultu(k, k) * 3)) for k in range(90)]


# ---------------------------------------------------------------- yazı ve paneller

def golgeli_yazi(d, xy, metin, f, renk=(255, 255, 255), anchor="mm", kenar=6, kenar_renk=(20, 20, 30)):
    d.text(xy, metin, font=f, fill=renk, anchor=anchor, stroke_width=kenar, stroke_fill=kenar_renk)


def satirlara_bol(metin, f, genislik):
    kelimeler, satirlar, satir = metin.split(), [], ""
    for k in kelimeler:
        deneme = (satir + " " + k).strip()
        if f.getlength(deneme) <= genislik:
            satir = deneme
        else:
            satirlar.append(satir)
            satir = k
    if satir:
        satirlar.append(satir)
    return satirlar


def panel(img, kutu, saydamlik=200, renk=(18, 22, 40), yaricap=36):
    x0, y0, x1, y1 = [int(v) for v in kutu]
    x0c, y0c = max(0, x0), max(0, y0)
    x1c, y1c = min(img.width, x1), min(img.height, y1)
    if x1c <= x0c or y1c <= y0c:
        return
    kat = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    ImageDraw.Draw(kat).rounded_rectangle((0, 0, x1 - x0 - 1, y1 - y0 - 1), yaricap, fill=renk + (saydamlik,))
    kat = kat.crop((x0c - x0, y0c - y0, x1c - x0, y1c - y0))
    img.alpha_composite(kat, (x0c, y0c))


# ---------------------------------------------------------------- ses

def ses_uret(olaylar, sure, tohum=7, anlatim=None):
    rng = np.random.default_rng(tohum)
    n = int(sure * SR)
    t = np.arange(n) / SR
    out = np.zeros(n, np.float32)
    # rüzgâr: süzülmüş gürültü, yavaş dalgalanma
    g = rng.standard_normal(n).astype(np.float32)
    k = np.exp(-np.arange(400) / 80.0).astype(np.float32)
    ruzgar = np.convolve(g, k / k.sum(), mode="same")
    out += ruzgar * (0.18 + 0.08 * np.sin(2 * np.pi * 0.13 * t)).astype(np.float32)
    # sakin müzik: yumuşak akorlar
    akorlar = [(220.0, 261.63, 329.63), (196.0, 246.94, 293.66), (174.61, 220.0, 261.63), (196.0, 246.94, 329.63)]
    uz = 4.0
    for a in range(int(sure / uz) + 1):
        bas = a * uz
        i0, i1 = int(bas * SR), min(n, int((bas + uz + 1.5) * SR))
        if i0 >= n:
            break
        tt = np.arange(i1 - i0) / SR
        zarf = np.minimum(1, tt / 1.2) * np.exp(-np.maximum(0, tt - uz + 0.5) / 0.8)
        ses = sum(np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt) for f in akorlar[a % 4])
        out[i0:i1] += (0.035 * zarf * ses).astype(np.float32)
    for (zaman, tur) in olaylar:
        i0 = int(zaman * SR)
        if i0 >= n:
            continue
        if tur == "kus":
            for c in range(3):
                uz_ = int(0.09 * SR)
                tt = np.arange(uz_) / SR
                f = 3200 + 1400 * np.sin(np.pi * tt / tt[-1]) + 300 * c
                s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / tt[-1])
                j = i0 + int(c * 0.13 * SR)
                out[j:j + uz_] += 0.07 * s[: max(0, min(uz_, n - j))]
        elif tur == "vuus":
            uz_ = int(1.2 * SR)
            gg = rng.standard_normal(uz_).astype(np.float32)
            kk = np.exp(-np.arange(60) / 12.0)
            gg = np.convolve(gg, kk / kk.sum(), mode="same")
            zarf = np.sin(np.pi * np.arange(uz_) / uz_) ** 2
            out[i0:i0 + uz_] += (0.55 * gg * zarf)[: max(0, min(uz_, n - i0))]
        elif tur in ("pop", "cin", "tik", "fanfar"):
            frek = {"pop": [660.0], "cin": [880.0, 1318.5], "tik": [1800.0], "fanfar": [523.25, 659.25, 783.99, 1046.5]}[tur]
            uz_ = int({"pop": 0.18, "cin": 0.9, "tik": 0.03, "fanfar": 1.6}[tur] * SR)
            tt = np.arange(uz_) / SR
            s = np.zeros(uz_)
            for m, f in enumerate(frek):
                gec = 0.12 * m if tur == "fanfar" else 0
                s += np.sin(2 * np.pi * f * tt) * np.exp(-np.maximum(0, tt - gec) * (6 if tur != "tik" else 90)) * (tt >= gec)
            out[i0:i0 + uz_] += (0.22 * s)[: max(0, min(uz_, n - i0))]
    # yumuşak giriş ve çıkış, sınırlama
    sol = np.minimum(1, t / 0.6) * np.minimum(1, (sure - t) / 0.8)
    out *= sol.astype(np.float32)
    out = np.tanh(out * 1.4) * 0.8
    if anlatim is not None:
        # konuşma varken müzik ve efektler kısılır
        a = np.zeros(n, np.float32)
        a[: min(n, len(anlatim))] = anlatim[:n]
        pen = int(0.25 * SR)
        zarf = np.convolve(np.abs(a), np.ones(pen, np.float32) / pen, mode="same")
        kis = 1 - 0.68 * np.clip(zarf / 0.04, 0, 1)
        out = out * 0.8 * kis + a
        tepe = float(np.max(np.abs(out)))
        if tepe > 0.97:
            out *= 0.97 / tepe
    return out


def wav_yaz(yol, ses):
    s16 = (np.clip(ses, -1, 1) * 32767).astype(np.int16)
    st = np.stack([s16, s16], axis=1)
    with wave.open(str(yol), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(st.tobytes())


# ---------------------------------------------------------------- sahne

class CizimSahne:
    resimli = False

    def __init__(self, durum):
        self.durum = durum
        self.arazi = arazi_ciz("kis" if durum.get("mevsim") == "kis" else "yaz")
        self.agaclar = agaclar_katmani()
        a = np.asarray(self.arazi, np.float32)
        self.arazi_rgb, self.arazi_a = a[..., :3], a[..., 3:4] / 255
        b = np.asarray(self.agaclar, np.float32)
        self.agac_rgb, self.agac_a = b[..., :3], b[..., 3:4] / 255
        self.insan = karakterler.kurucu(0.66)
        dostlar = durum.get("dostlar", [])
        self.kopek = karakterler.kopek(0.42, dost=True) if "Köpek" in dostlar else None
        self.yolcu = karakterler.yolcu(0.6) if "Yolcu" in dostlar else None
        self._portre = None

    def portre(self):
        if self._portre is None:
            self._portre = karakterler.portre("kurucu", 280)
        return self._portre

    def arka_plan(self, p, t):
        """Gökyüzü + güneş + yıldızlar + ışıklandırılmış arazi -> RGBA Image."""
        frame = np.zeros((H, W, 3), np.float32)
        frame[:900] = gok_dizisi(p)
        frame[900:] = frame[899]
        img = Image.fromarray(frame.astype(np.uint8), "RGB").convert("RGBA")
        d = ImageDraw.Draw(img)
        yildiz = max(0.0, 1 - p * 2.2)
        if yildiz > 0:
            for (x, y, r) in YILDIZLAR:
                parlak = int(255 * yildiz * (0.6 + 0.4 * math.sin(t * 3 + x)))
                d.ellipse([x - r, y - r, x + r, y + r], fill=(parlak, parlak, parlak))
        gy = lerp(840, 330, kolay(aralik(p, 0.25, 1.0)))
        if p > 0.2:
            img.alpha_composite(GUNES, (820 - 150, int(gy) - 150))
        arr = np.asarray(img, np.float32)[..., :3]
        lux = isik(p).astype(np.float32)
        arr = arr * (1 - self.arazi_a) + self.arazi_rgb * lux * self.arazi_a
        # nehir parıltısı
        out = Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")
        d = ImageDraw.Draw(out)
        for k in range(14):
            i = (k * 0.8 + t * 0.35) % N
            j = 2.2 + 0.55 * i + 1.1 * math.sin(i * 0.6)
            x, y = iso(i, j)
            al = int(120 * p * (0.5 + 0.5 * math.sin(t * 2 + k)))
            d.line([(x - 12, y), (x + 12, y)], fill=(230, 245, 255, al), width=3)
        return out, lux

    def nesneler(self, img, lux, t, insan_durumu):
        """Binalar, karakter, ağaçlar (derinlik sırasıyla)."""
        kat = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(kat)
        for b in self.durum.get("binalar", []):
            if b in BINA_KARO:
                x, y = iso(*BINA_KARO[b])
                {"ates": lambda: ates_ciz(d, x, y, t), "barinak": lambda: barinak_ciz(d, x, y),
                 "kuyu": lambda: kuyu_ciz(d, x, y)}[b]()
        x, y = iso(*KARAKTER_KARO)
        x += insan_durumu.get("dx", 0)
        aci = insan_durumu.get("aci", 0)
        bob = insan_durumu.get("bob", 0)
        sp = self.insan.rotate(aci, resample=Image.BICUBIC, expand=True, center=(self.insan.width / 2, self.insan.height - 8))
        d.ellipse([x - 26, y - 6, x + 26, y + 8], fill=(0, 0, 0, 60))
        kat.alpha_composite(sp, (int(x - sp.width / 2), int(y - sp.height + 6 - bob + (aci / 90) * 30)))
        for resim, karo in ((self.kopek, (7.1, 8.0)), (self.yolcu, (5.0, 9.2))):  # önden arkaya değil, arkadan öne
            if resim is not None:
                ox, oy_ = iso(*karo)
                d.ellipse([ox - 24, oy_ - 6, ox + 24, oy_ + 7], fill=(0, 0, 0, 60))
                kat.alpha_composite(resim, (int(ox - resim.width / 2), int(oy_ - resim.height + 5)))
        if insan_durumu.get("soru"):
            s = insan_durumu["soru"]
            r = 34 * s
            bx, by = x + 46, y - 190
            d.ellipse([bx - r, by - r, bx + r, by + r], fill=(255, 255, 255, int(240 * s)))
            d.polygon([(bx - 16 * s, by + r - 6), (bx - 2, by + r - 2), (bx - 26 * s, by + r + 18 * s)], fill=(255, 255, 255, int(240 * s)))
            if s > 0.5:
                d.text((bx, by + 2), "?", font=font(44), fill=(30, 30, 50), anchor="mm")
        # ışık: nesneleri araziyle aynı renk tonuna boya
        arr = np.asarray(kat, np.float32)
        arr[..., :3] *= lux
        img.alpha_composite(Image.fromarray(arr.astype(np.uint8), "RGBA"))
        ag = np.asarray(img, np.float32)[..., :3]
        ag = ag * (1 - self.agac_a) + self.agac_rgb * lux * self.agac_a
        return Image.fromarray(ag.astype(np.uint8), "RGB").convert("RGBA")


def Sahne(durum, plan=None, sonuc_sahne=None, sonuc_etiket=""):
    """gorseller/ klasöründe vadi görseli varsa resimli (masal kitabı) sahne, yoksa eski kod çizimi."""
    if resimli.hazir():
        return resimli.ResimliSahne(durum, plan, sonuc_sahne, sonuc_etiket)
    return CizimSahne(durum)


# Yazıların yeri: resimli sahnede gökyüzüne (üst), eski çizimde alta
YAZI_Y = 600 if resimli.hazir() else 1440
SORU_Y = 470 if resimli.hazir() else 1330
FIKIR_Y = 470 if resimli.hazir() else 1300


def kuslar(d, t, bas, p):
    if t < bas:
        return
    for k in range(4):
        x = (t - bas) * 120 + k * 70 - 200
        y = 380 + k * 26 + 10 * math.sin(t * 5 + k)
        kanat = 10 * math.sin(t * 12 + k)
        renk = (40, 40, 60) if p > 0.5 else (20, 20, 30)
        d.line([(x - 14, y - kanat), (x, y), (x + 14, y - kanat)], fill=renk, width=3)


def durum_cubugu(img, d_, gor, t):
    """Üstte gün, nüfus, kaynaklar ve iki çubuk."""
    if gor <= 0:
        return
    kay = int(lerp(-260, 0, kolay(gor)))
    panel(img, (40, 60 + kay, W - 40, 250 + kay), 215)
    d = ImageDraw.Draw(img)
    f = font(38)
    import motor
    tk = motor.takvim(d_)
    ogeler = [f"Yıl {tk['yil']} · {tk['mevsim']}", f"Nüfus {d_['nufus']}", f"Yiyecek {d_['yiyecek']}", f"Su {d_['su']}", f"Odun {d_['odun']}"]
    if d_.get("asama", 1) >= 5 and d_.get("dunya"):
        ogeler[-1] = f"Ordu {motor.ordu_gucu(d_)}"
    boy = 38
    while boy > 26 and sum(font(boy).getlength(o) for o in ogeler) + 42 * (len(ogeler) - 1) > W - 160:
        boy -= 2          # sayılar büyüyünce satır taşmasın
    f = font(boy)
    bosluk = (W - 160 - sum(f.getlength(o) for o in ogeler)) / max(1, len(ogeler) - 1)
    x = 80
    for o in ogeler:
        d.text((x, 108 + kay), o, font=f, fill=(255, 255, 255), anchor="lm")
        x += f.getlength(o) + min(42, bosluk)
    for k, (ad, deger, renk) in enumerate([("Sağlık", d_["saglik"], (110, 220, 120)), ("Mutluluk", d_["mutluluk"], (255, 200, 80))]):
        y = 175 + kay + k * 0
        x0 = 80 + k * 480
        d.text((x0, y + 18), ad, font=font(30, False), fill=(220, 225, 240), anchor="lm")
        bx = x0 + 150
        d.rounded_rectangle([bx, y + 4, bx + 290, y + 32], 14, fill=(60, 64, 90))
        dolu = 290 * deger / 100 * kolay(aralik(gor, 0.3, 1))
        d.rounded_rectangle([bx, y + 4, bx + max(28, dolu), y + 32], 14, fill=renk)


def baslik_ust(img, metin, al):
    if al <= 0:
        return
    d = ImageDraw.Draw(img)
    d.text((W / 2, 300), metin, font=font(34), fill=(255, 255, 255, int(255 * al)), anchor="mm",
           stroke_width=4, stroke_fill=(20, 20, 30))


def alt_yazi(img, metin, gor, y=None, boy=58):
    if gor <= 0 or not metin:
        return
    y = YAZI_Y if y is None else y
    f = font(boy)
    satirlar = satirlara_bol(metin, f, 900)
    yuk = len(satirlar) * (boy + 18) + 60
    kay = int(lerp(60, 0, kolay(gor)))
    panel(img, (60, y - yuk / 2 + kay, W - 60, y + yuk / 2 + kay), int(200 * kolay(gor)))
    d = ImageDraw.Draw(img)
    for k, s in enumerate(satirlar):
        yy = y - (len(satirlar) - 1) * (boy + 18) / 2 + k * (boy + 18) + kay
        d.text((W / 2, yy), s, font=f, fill=(255, 255, 255, int(255 * kolay(gor))), anchor="mm")


def acik_soru(img, soru, t, bas, isim_mi=False):
    """Bölüm sonu: açık soru ve altında yazılıyormuş gibi bir yorum kutusu (numaralı seçenek yok)."""
    gor = aralik(t, bas, bas + 0.6)
    if gor <= 0:
        return
    d = ImageDraw.Draw(img)
    f = font(66)
    satirlar = satirlara_bol(soru, f, 920)
    y0 = SORU_Y
    panel(img, (50, y0 - 64, W - 50, y0 - 64 + len(satirlar) * 86 + 44), int(225 * gor), (30, 26, 70))
    for k, s in enumerate(satirlar):
        golgeli_yazi(d, (W / 2, y0 + k * 86), s, f, (255, 240, 170), kenar=0)
    # yorum kutusu: biri fikrini yazıyor
    g = kolay(aralik(t, bas + 1.2, bas + 1.8))
    if g <= 0:
        return
    y = y0 + len(satirlar) * 86 + 40
    kay = int(lerp(140, 0, g))
    kutu = (90, y + kay, W - 90, y + 120 + kay)
    panel(img, kutu, int(240 * g), (250, 250, 255), 60)
    d = ImageDraw.Draw(img)
    r = 38
    cx, cy = kutu[0] + 26 + r, (kutu[1] + kutu[3]) / 2
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 200, 80))
    d.ellipse([cx - 13, cy - 24, cx + 13, cy + 2], fill=(255, 255, 255))
    d.pieslice([cx - 26, cy + 4, cx + 26, cy + 50], 180, 360, fill=(255, 255, 255))
    ipucu = "Bir isim yaz..." if isim_mi else "Fikrini yaz..."
    harf = int(len(ipucu) * aralik(t, bas + 1.8, bas + 3.6))
    imlec = "|" if int(t * 2.5) % 2 == 0 else " "
    d.text((cx + r + 26, cy), ipucu[:harf] + imlec, font=font(50, False), fill=(110, 110, 130), anchor="lm")
    d.rounded_rectangle([kutu[2] - 150, cy - 34, kutu[2] - 24, cy + 34], 34, fill=(70, 150, 230))
    d.text((kutu[2] - 87, cy), "Gönder", font=font(30), fill=(255, 255, 255), anchor="mm")


def cagri(img, t, bas, bolum_sonraki, esik, isim_mi=False):
    gor = kolay(aralik(t, bas, bas + 0.5))
    if gor <= 0:
        return
    d = ImageDraw.Draw(img)
    nabiz = 1 + 0.04 * math.sin((t - bas) * 6)
    f = font(int((56 if isim_mi else 62) * nabiz))
    golgeli_yazi(d, (W / 2, 1790), "İsim önerini yorumlara yaz!" if isim_mi else "Fikrini yorumlara yaz!", f, (255, 255, 255))
    y = 1858
    d.rounded_rectangle([140, y - 18, W - 140, y + 18], 18, fill=(40, 40, 70))
    dolu = max(36, int((W - 280) * 0.02))
    d.rounded_rectangle([140, y - 18, 140 + dolu, y + 18], 18, fill=(255, 200, 80))
    d.text((W / 2, y), f"Bölüm {bolum_sonraki} için 0/{esik} kişi", font=font(28), fill=(255, 255, 255), anchor="mm")


# ---------------------------------------------------------------- videolar

def _ffmpeg(cikti, ses_yolu):
    return subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-", "-i", str(ses_yolu), "-c:v", "libx264", "-preset", "medium", "-crf", "23",
        "-maxrate", "7M", "-bufsize", "14M",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(cikti),
    ], stdin=subprocess.PIPE)


def bolum1_kare(sahne, durum, soru, esik, t):
    baslik = "YORUMİSTAN"
    p = 0.0 if t < 3 else kolay(aralik(t, 3, 14)) if t < 34 else lerp(1, 0.6, aralik(t, 34, 36))
    img, lux = sahne.arka_plan(p, t)
    # insan: yatıyor -> doğruluyor -> birkaç adım
    aci = 90 * (1 - kolay(aralik(t, 7.5, 9.5)))
    # yürüyüş: 10-13.4 sn arası sağa yürür; döngü kareleri alınan yola bağlı, ayaklar yerde kaymaz
    YB, YS = 10.0, 13.4
    yurur = YB <= t < YS
    u = aralik(t, YB, YS)
    yol = u * u * (3 - 2 * u)
    dx = 640 * yol                                  # sahnede ~0.33 ekran genişliği
    adim_px = resimli.DH * resimli.BOY["kurucu"] * resimli.ADIM_BOYU["kurucu-yurume"]
    faz = dx * 0.6 / adim_px
    bob, egim = 0, 0
    soru_bal = kolay(aralik(t, 18, 18.6)) if t < 34 else 0
    img = sahne.nesneler(img, lux, t, {"aci": aci, "dx": dx, "bob": bob, "egim": egim, "soru": soru_bal,
                                       "adim_faz": faz if yurur else None,
                                       "poz": "yuruyor" if yurur else None})
    d = ImageDraw.Draw(img)
    kuslar(d, t, 8, p)
    # açılış başlığı
    if t < 3.6:
        al = kolay(aralik(t, 0.2, 1.0)) * (1 - kolay(aralik(t, 3.0, 3.6)))
        harf = int(len(baslik) * kolay(aralik(t, 0.2, 1.4)))
        kat = Image.new("RGBA", img.size, (0, 0, 0, 0))
        dd = ImageDraw.Draw(kat)
        dd.text((W / 2, 700), baslik[:harf], font=font(130), fill=(255, 220, 120, int(255 * al)), anchor="mm",
                stroke_width=8, stroke_fill=(30, 20, 40, int(255 * al)))
        dd.text((W / 2, 830), "Bölüm 1 · Uyanış", font=font(58, False), fill=(255, 255, 255, int(255 * al)), anchor="mm")
        dd.text((W / 2, 1000 if sahne.resimli else 1540), "Bu dünyayı yorumların kuracak.", font=font(56), fill=(255, 255, 255, int(255 * al)),
                anchor="mm", stroke_width=5, stroke_fill=(20, 20, 30, int(255 * al)))
        img.alpha_composite(kat)
    baslik_ust(img, "YORUMİSTAN · Bölüm 1", kolay(aralik(t, 4, 5)))
    alt_yazi(img, "Boş bir vadi. Tek bir insan.", aralik(t, 3.6, 4.2) * (1 - aralik(t, 7.2, 7.6)))
    alt_yazi(img, "Ve uyanıyor...", aralik(t, 7.8, 8.3) * (1 - aralik(t, 11.6, 12.0)))
    alt_yazi(img, "Elinde hiçbir şey yok. Ne olacağına sen karar vereceksin.", aralik(t, 12.2, 12.8) * (1 - aralik(t, 17.2, 17.6)))
    durum_cubugu(img, durum, aralik(t, 12.5, 13.5), t)
    pg = kolay(aralik(t, 12.8, 13.4)) * (1 - kolay(aralik(t, 17.0, 17.6)))
    pr = sahne.portre() if pg > 0 else None
    px, py, ky = (W - 200, 1010, 1150) if sahne.resimli else (270, 560, 700)
    if pg > 0 and pr is not None:
        boy = int(pr.width * (0.8 + 0.2 * pg))
        pr = pr.resize((boy, boy), Image.LANCZOS)
        a = np.asarray(pr).copy()
        a[..., 3] = (a[..., 3] * pg).astype(np.uint8)
        img.alpha_composite(Image.fromarray(a, "RGBA"), (px - boy // 2, py - boy // 2))
        kat = Image.new("RGBA", (540, 160), (0, 0, 0, 0))
        dd = ImageDraw.Draw(kat)
        golgeli_yazi(dd, (270, 40), "İlk insan", font(46), (255, 220, 120))
        golgeli_yazi(dd, (270, 98), "Adı yok... henüz.", font(36, False), (255, 255, 255))
        b = np.asarray(kat).copy()
        b[..., 3] = (b[..., 3] * pg).astype(np.uint8)
        img.alpha_composite(Image.fromarray(b, "RGBA"), (px - 270, ky))
    acik_soru(img, soru["soru"], t, 18.0, soru.get("tur") == "isim")
    cagri(img, t, 29.0, 2, esik, soru.get("tur") == "isim")
    if t > 34.5:  # döngü: son kare ilk kareye yaklaşır
        kat = Image.new("RGBA", img.size, (5, 8, 25, int(200 * aralik(t, 34.5, 36))))
        img.alpha_composite(kat)
    return img


def bolum1_videosu(durum, soru, esik, cikti, kapak=None, anlatim=None):
    """Bölüm 1 (Uyanış): gece -> şafak, insan uyanır, durum paneli, ilk soru, çağrı."""
    sure = 36.0
    sahne = Sahne(durum, plan=[(0, "gece"), (3.5, "aksam"), (9.0, "gun")])
    olaylar = [(0.3, "vuus"), (3.3, "cin")] + [(x, "kus") for x in (8.5, 10.2, 12.8, 15.1, 22.4, 27.0)]
    olaylar += [(18.0, "cin"), (19.3, "pop")] + [(20.0 + k * 0.35, "tik") for k in range(5)]
    olaylar += [(29.0 + k * 0.5, "tik") for k in range(10)] + [(32.0, "fanfar")]
    ses_yolu = Path(cikti).with_suffix(".wav")
    wav_yaz(ses_yolu, ses_uret(olaylar, sure, anlatim=anlatim))
    proc = _ffmpeg(cikti, ses_yolu)
    for kare in range(int(sure * FPS)):
        t = kare / FPS
        img = bolum1_kare(sahne, durum, soru, esik, t)
        rgb = img.convert("RGB")
        proc.stdin.write(rgb.tobytes())
        if kapak and abs(t - 24.0) < 1e-6:
            kapak_yap(rgb, 1, soru, kapak)
    proc.stdin.close()
    proc.wait()
    ses_yolu.unlink(missing_ok=True)
    if proc.returncode:
        raise RuntimeError("ffmpeg başarısız")
    return cikti


def kapak_yap(kare, bolum, soru, yol):
    img = kare.copy().convert("RGBA")
    panel(img, (90, 330, W - 90, 590), 225, (30, 26, 70))
    d = ImageDraw.Draw(img)
    d.text((W / 2, 410), f"Bölüm {bolum}", font=font(84), fill=(255, 220, 120), anchor="mm")
    d.text((W / 2, 520), soru["baslik"].upper(), font=font(72), fill=(255, 255, 255), anchor="mm")
    img.convert("RGB").save(yol, quality=92)


def story_gorseli(kapak_yolu, bolum, yol):
    """Instagram story için 'yeni bölüm yayında' görseli."""
    img = Image.open(kapak_yolu).convert("RGBA").filter(ImageFilter.GaussianBlur(6))
    panel(img, (80, 700, W - 80, 1220), 225, (30, 26, 70))
    d = ImageDraw.Draw(img)
    d.text((W / 2, 800), "YORUMİSTAN", font=font(90), fill=(255, 220, 120), anchor="mm")
    d.text((W / 2, 930), f"Bölüm {bolum} yayında", font=font(64), fill=(255, 255, 255), anchor="mm")
    d.text((W / 2, 1060), "Kararı sen ver,", font=font(50, False), fill=(230, 230, 245), anchor="mm")
    d.text((W / 2, 1130), "yorumunu yaz.", font=font(50, False), fill=(230, 230, 245), anchor="mm")
    img.convert("RGB").save(yol, quality=92)


# ---------------------------------------------------------------- bölüm 2 ve sonrası

def fikir_karti(img, fikirler, toplam, kazanan, gor, baslik="Siz bunları dediniz", y0=None):
    """En çok söylenen 3 fikir, kişi sayısı ve yüzdesiyle. fikirler: [(etiket, kişi)]."""
    if gor <= 0:
        return
    y0 = FIKIR_Y if y0 is None else y0
    renkler = [(255, 200, 80), (70, 150, 230), (90, 190, 110)]
    satir = max(1, len(fikirler))
    panel(img, (50, y0 - 100, W - 50, y0 + satir * 120 + 30), int(215 * kolay(gor)))
    d = ImageDraw.Draw(img)
    d.text((W / 2, y0 - 50), baslik, font=font(54), fill=(255, 220, 120), anchor="mm")
    d.text((W / 2, y0 + 2), f"{toplam} kişi fikrini yazdı", font=font(36, False), fill=(230, 230, 245), anchor="mm")
    if not fikirler:
        d.text((W / 2, y0 + 90), "Kimse yazmadı, zar atıldı.", font=font(46), fill=(255, 255, 255), anchor="mm")
        return
    for k, (etiket, sayi) in enumerate(fikirler):
        y = y0 + 50 + k * 120
        oran = sayi / max(1, toplam)
        dolu = int(860 * oran * kolay(aralik(gor, 0.2 + k * 0.1, 1)))
        d.rounded_rectangle([110, y, 970, y + 88], 26, fill=(60, 64, 90))
        d.rounded_rectangle([110, y, 110 + max(52, dolu), y + 88], 26, fill=renkler[k % 3])
        yazi = f"\u201c{etiket}\u201d"
        d.text((140, y + 44), yazi, font=font(46), fill=(255, 255, 255), anchor="lm", stroke_width=3, stroke_fill=(20, 20, 30))
        d.text((950, y + 44), f"%{round(oran * 100)}", font=font(44), fill=(255, 255, 255), anchor="rm",
               stroke_width=3, stroke_fill=(20, 20, 30))
        if kazanan is not None and etiket == kazanan and gor >= 1:
            d.rounded_rectangle([102, y - 8, 978, y + 96], 30, outline=(255, 255, 255), width=6)


def kis_mi(durum):
    import motor
    return motor.takvim(durum)["mevsim"] == "Kış"


_KAR = None


def kar_yagdir(img, t, yogunluk=1.0):
    """Kış mevsiminde yavaşça yağan kar taneleri."""
    global _KAR
    if _KAR is None:
        r = np.random.default_rng(11)
        _KAR = r.random((140, 4))
    d = ImageDraw.Draw(img)
    for x0, y0, hiz, boy in _KAR[: int(140 * yogunluk)]:
        y = (y0 * H + t * (60 + 90 * hiz)) % H
        x = (x0 * W + 25 * math.sin(t * 0.8 + y0 * 10)) % W
        r_ = 2 + 4 * boy
        d.ellipse([x - r_, y - r_, x + r_, y + r_], fill=(255, 255, 255, 200))


_OLAY_ONBELLEK = {}
YEDEK_OLAY = {"savas-ilan": "sehir-kapisi", "zafer": "ulke", "ittifak": "ulke", "kusatma": "sehir-kapisi"}


def soru_ismi_miydi(onceki):
    import motor
    return motor.sorular().get(onceki.get("soru_id"), {}).get("tur") == "isim"


def olay_sahnesi(img, ad, t, al):
    """Büyük anlar için hazır olay görseli (gorseller/sahne-<ad>.jpg): sonuç anında yavaş yakınlaşarak gelir."""
    if ad not in _OLAY_ONBELLEK and not any((KOK_GORSEL / f"sahne-{ad}{u}").exists() for u in (".jpg", ".png")):
        ad = YEDEK_OLAY.get(ad, ad)      # görseli henüz üretilmemiş olaylar için yakın bir sahne
    if ad not in _OLAY_ONBELLEK:
        yol = next((Path(__file__).resolve().parent.parent / "gorseller" / f"sahne-{ad}{u}"
                    for u in (".jpg", ".png") if (Path(__file__).resolve().parent.parent / "gorseller" / f"sahne-{ad}{u}").exists()), None)
        g = None
        if yol:
            g = Image.open(yol).convert("RGBA")
            o = max(W * 1.08 / g.width, H * 1.08 / g.height)
            g = g.resize((int(g.width * o), int(g.height * o)), Image.LANCZOS)
        _OLAY_ONBELLEK[ad] = g
    g = _OLAY_ONBELLEK[ad]
    if g is None:
        return img
    z = 1.0 + 0.07 * aralik(t, 7.4, 13.8)
    gw, gh = g.width / 1.08 / z * 1.0, g.height / 1.08 / z
    cx, cy = g.width / 2, g.height / 2
    kare = g.resize((W, H), Image.BILINEAR, box=(cx - gw / 2, cy - gh / 2, cx + gw / 2, cy + gh / 2))
    img = img.convert("RGBA")
    return Image.blend(img, kare, max(0.0, min(1.0, al)))


def bolum_karesi(sahne, durum, bolum, onceki, soru, esik, t):
    p = 0.55 + 0.45 * kolay(aralik(t, 0, 8))
    img, lux = sahne.arka_plan(p, t)
    img = sahne.nesneler(img, lux, t, {"soru": kolay(aralik(t, 24, 24.6)) if t < 33 else 0,
                                       "poz": "dusunuyor" if t >= 24 else getattr(sahne, "sonuc_pozu", "ayakta")})
    if kis_mi(durum):
        kar_yagdir(img, t)
    olay_al = aralik(t, 7.4, 8.0) * (1 - aralik(t, 13.0, 13.8)) if onceki.get("olay") else 0
    if onceki.get("harita") and durum.get("dunya"):
        img = harita_goster(img, durum, aralik(t, 13.2, 13.8) * (1 - aralik(t, 17.3, 17.9)), ("bolum", bolum))
    if olay_al > 0:
        img = olay_sahnesi(img, onceki["olay"], t, olay_al)
    d = ImageDraw.Draw(img)
    if olay_al < 1:
        kuslar(d, t, 9, p)
    baslik_ust(img, f"YORUMİSTAN · Bölüm {bolum}", 1.0)
    if t < 2.8:
        al = 1 - aralik(t, 2.3, 2.8)
        alt_yazi(img, onceki["kanca"], al, boy=70)
        # ilk saniyelerde bu bölümün sorusu: izleyici sonunda ne olacağını baştan bilsin
        on = kolay(aralik(t, 0.45, 0.9)) * (1 - aralik(t, 2.4, 2.8))
        if on > 0:
            soru_onizleme(img, soru["soru"], on)
    fikir_karti(img, onceki["fikirler"], onceki["toplam"], onceki["kazanan_etiket"],
                aralik(t, 2.8, 4.2) * (1 - aralik(t, 7.4, 7.8)))
    kart_alt = FIKIR_Y + max(1, len(onceki.get("fikirler") or [])) * 120
    dokum = onceki.get("dokum") or []
    if dokum and 4.2 < t < 7.4:
        platform_dokumu(img, dokum, aralik(t, 4.2, 4.7) * (1 - aralik(t, 7.0, 7.4)), kart_alt + 60)
    if onceki.get("fikir_sahibi") and 4.6 < t < 7.4:
        al = aralik(t, 4.6, 5.1) * (1 - aralik(t, 7.0, 7.4))
        kim = "İsmi ilk öneren" if soru_ismi_miydi(onceki) else "Bu fikri ilk yazan"
        alt_yazi(img, f"{kim}: @{onceki['fikir_sahibi']}", al,
                 y=kart_alt + (110 if not dokum else 110 + 70 * len(dokum) + 60), boy=46)
    if onceki.get("beraberlik") and 4.4 < t < 7.4:
        golgeli_yazi(d, (W / 2, 1180), "Beraberlik! Zar atıldı.", font(54), (255, 220, 120))
    alt_yazi(img, onceki["sonuc"], aralik(t, 8.0, 8.6) * (1 - aralik(t, 17.4, 17.8)), boy=60)
    durum_cubugu(img, durum, aralik(t, 18.0, 19.0), t)
    srb = onceki.get("serbest")
    if srb:
        img = serbest_sahnesi(img, srb, t)
    else:
        alt_yazi(img, onceki.get("ozet", ""), aralik(t, 18.4, 19.0) * (1 - aralik(t, 23.4, 23.8)), boy=50)
    acik_soru(img, soru["soru"], t, 24.0, soru.get("tur") == "isim")
    cagri(img, t, 33.0, bolum + 1, esik, soru.get("tur") == "isim")
    destek_sayaci(img, durum, 1.0 - aralik(t, 17.3, 17.8))   # sonra üstte durum çubuğu var
    destek_tablosu(img, durum, kolay(aralik(t, 27.0, 27.6)) * (1 - aralik(t, 36.0, 36.4)), t)
    return img


def platform_dokumu(img, satirlar, al, y0):
    """Sonuç kartının altında platform başına oylar: 'YouTube: ateş yak 3 · barınak 1'."""
    if al <= 0:
        return
    f = font(37)
    yuk = 70 * len(satirlar) + 20
    panel(img, (60, y0, W - 60, y0 + yuk), int(200 * kolay(al)))
    d = ImageDraw.Draw(img)
    renk = {"YouTube": (255, 110, 110), "Instagram": (240, 130, 220), "TikTok": (120, 230, 230)}
    for k, s in enumerate(satirlar):
        ad, _, govde = s.partition(": ")
        while d.textlength(s, font=f) > W - 150 and len(govde) > 8:
            govde = govde[:-2].rstrip(" ·") + "…"
            s = f"{ad}: {govde}"
        y = y0 + 45 + k * 70
        genislik = d.textlength(s, font=f)
        x = (W - genislik) / 2
        d.text((x, y), ad + ":", font=f, fill=renk.get(ad, (255, 220, 120)), anchor="lm", stroke_width=3, stroke_fill=(20, 20, 30))
        d.text((x + d.textlength(ad + ": ", font=f), y), govde, font=f, fill=(255, 255, 255), anchor="lm",
               stroke_width=3, stroke_fill=(20, 20, 30))


_SERBEST_ONBELLEK = {}


def serbest_sahnesi(img, srb, t):
    """İzleyicinin serbest fikri: 'SÜRPRİZ!' rozeti, fikrin görseli (sahne tam ekran ya da nesne kartı),
    sonuç cümlesi ve fikir sahibinin adı. Eski zamanla 18.2-23.8 arası."""
    al = aralik(t, 18.2, 18.8) * (1 - aralik(t, 23.3, 23.8))
    if al <= 0:
        return img
    yol, tur = srb.get("gorsel"), srb.get("gorsel_tur")
    if yol and yol not in _SERBEST_ONBELLEK:
        try:
            _SERBEST_ONBELLEK[yol] = Image.open(yol).convert("RGBA")
        except OSError:
            _SERBEST_ONBELLEK[yol] = None
    g = _SERBEST_ONBELLEK.get(yol) if yol else None
    img = img.convert("RGBA")
    if g is not None and tur == "sahne":
        z = 1.0 + 0.06 * aralik(t, 18.2, 23.8)
        o = max(W / g.width, H / g.height) * z
        b = g.resize((int(g.width * o), int(g.height * o)), Image.BILINEAR)
        x, y = (b.width - W) // 2, (b.height - H) // 2
        img = Image.blend(img, b.crop((x, y, x + W, y + H)), kolay(al))
    elif g is not None:                       # hazır nesne görseli: ortada kart
        k = 600
        n = g.copy()
        n.thumbnail((k, k))
        panel(img, (W / 2 - k / 2 - 30, 760, W / 2 + k / 2 + 30, 760 + k + 40), int(210 * kolay(al)))
        katman = Image.new("RGBA", img.size, (0, 0, 0, 0))
        katman.paste(n, (int(W / 2 - n.width / 2), int(780 + (k - n.height) / 2)), n)
        katman.putalpha(katman.getchannel("A").point(lambda v: int(v * kolay(al))))
        img = Image.alpha_composite(img, katman)
    d = ImageDraw.Draw(img)
    f = font(64)
    rozet = "SÜRPRİZ! SENİN FİKRİN"
    gen = d.textlength(rozet, font=f) + 70
    ry = 330
    d.rounded_rectangle([W / 2 - gen / 2, ry, W / 2 + gen / 2, ry + 100], 50,
                        fill=(255, 196, 60, int(240 * kolay(al))))
    d.text((W / 2, ry + 50), rozet, font=f, fill=(40, 25, 10, int(255 * kolay(al))), anchor="mm")
    alt_yazi(img, srb["satir"].replace("Sürpriz! ", ""), al, boy=54)
    if srb.get("sahibi"):
        alt_yazi(img, f"Fikir: @{srb['sahibi']}", al, y=1520, boy=46)
    return img


def soru_onizleme(img, soru, al):
    """Açılıştaki küçük önizleme: 'Sonunda karar senin: ...'."""
    f = font(42)
    satirlar = satirlara_bol(soru, f, 880)[:2]
    y0 = 1500
    panel(img, (70, y0 - 70, W - 70, y0 + len(satirlar) * 56 + 10), int(215 * al), (30, 26, 70))
    d = ImageDraw.Draw(img)
    d.text((W / 2, y0 - 34), "SONUNDA KARAR SENİN", font=font(30), fill=(255, 200, 80, int(255 * al)), anchor="mm")
    for k, st in enumerate(satirlar):
        d.text((W / 2, y0 + 22 + k * 56), st, font=f, fill=(255, 255, 255, int(255 * al)), anchor="mm")


def destek_sayaci(img, durum, al):
    """Sağ üstte topluluğun destek puanı ve bir sonraki ödüle kalan (ödül sistemi açıksa)."""
    ds = durum.get("destek") or {}
    if al <= 0 or not ds.get("acik"):
        return
    al = min(1.0, al)
    puan, her = int(ds.get("puan", 0)), int(ds.get("odul_her", 100)) or 100
    hedef = (puan // her + 1) * her
    x1, y1, x2, y2 = W - 390, 176, W - 40, 256
    panel(img, (x1, y1, x2, y2), int(225 * al), (30, 26, 70), 37)
    d = ImageDraw.Draw(img)
    d.text((x1 + 26, (y1 + y2) / 2 - 14), "DESTEK GÜCÜ", font=font(22), fill=(255, 200, 80, int(255 * al)), anchor="lm")
    d.text((x1 + 26, (y1 + y2) / 2 + 16), f"{puan:,} / {hedef:,}".replace(",", "."),
           font=font(30), fill=(255, 255, 255, int(255 * al)), anchor="lm")
    oran = (puan % her) / her
    d.rounded_rectangle([x2 - 112, y1 + 29, x2 - 22, y1 + 51], 11, fill=(70, 66, 110))
    d.rounded_rectangle([x2 - 112, y1 + 29, x2 - 112 + max(14, int(90 * oran)), y1 + 51], 11, fill=(255, 200, 80))


DESTEK_SATIRLARI = [("BEĞENİ", "+1", (220, 60, 80)), ("YORUM", "+1", (60, 140, 230)),
                    ("ARKADAŞINA GÖNDER", "+4", (60, 180, 110)), ("TAKİP ET", "+10", (240, 170, 40))]


def destek_tablosu(img, durum, al, t):
    """Sonda: hangi hareket kaç destek puanı ve puan dolunca ne olacağı."""
    ds = durum.get("destek") or {}
    if al <= 0 or not ds.get("acik"):
        return
    puan, her = int(ds.get("puan", 0)), int(ds.get("odul_her", 100)) or 100
    hedef = (puan // her + 1) * her
    x1, x2, y = 90, W - 90, 1060
    kay = int(lerp(60, 0, al))
    panel(img, (x1 - 20, y - 90 + kay, x2 + 20, y + 4 * 84 + 30 + kay), int(220 * al), (24, 22, 52), 34)
    d = ImageDraw.Draw(img)
    d.text((W / 2, y - 46 + kay), f"DESTEK GÜCÜ {puan:,} / {hedef:,}".replace(",", ".") + "  →  VADİYE YARDIM",
           font=font(32), fill=(255, 200, 80, int(255 * al)), anchor="mm")
    for k, (ad, deger, renk) in enumerate(DESTEK_SATIRLARI):
        yy = y + k * 84 + kay
        d.rounded_rectangle([x1, yy, x2, yy + 66], 33, fill=(14, 14, 30, int(235 * al)), outline=renk + (int(255 * al),), width=4)
        d.ellipse([x1 + 12, yy + 9, x1 + 60, yy + 57], fill=renk + (int(255 * al),))
        d.text((x1 + 84, yy + 33), ad, font=font(36), fill=(255, 255, 255, int(255 * al)), anchor="lm")
        d.text((x2 - 30, yy + 33), deger, font=font(40), fill=(255, 220, 120, int(255 * al)), anchor="rm")


# Bölüm videosu eski 38 sn'lik akışla çizilir ama 27,6 sn'ye sıkıştırılır: kanca ve sorunun önizlemesi
# ilk 3 saniyede, oy ve sonuç daha hızlı, durum kısa, soru, çağrı ve destek tablosu sonda.
# (eski_bas, eski_bit, yeni_bas, yeni_bit)
ZAMAN_PARCALARI = [(0.0, 2.8, 0.0, 3.0), (2.8, 7.4, 3.0, 6.6), (7.4, 17.8, 6.6, 13.6),
                   (17.8, 24.0, 13.6, 17.6), (24.0, 38.0, 17.6, 27.6)]
BOLUM_SURE = ZAMAN_PARCALARI[-1][3]


def eski_zaman(t):
    """Yeni videodaki saniye -> eski akıştaki saniye."""
    for eb, ee, yb, ye in ZAMAN_PARCALARI:
        if t <= ye:
            return eb + (t - yb) * (ee - eb) / (ye - yb)
    return ZAMAN_PARCALARI[-1][1]


def yeni_zaman(t_eski):
    """Eski akıştaki saniye -> yeni videodaki saniye (anlatım ve ses efektleri için)."""
    for eb, ee, yb, ye in ZAMAN_PARCALARI:
        if t_eski <= ee:
            return yb + (max(t_eski, eb) - eb) * (ye - yb) / (ee - eb)
    return BOLUM_SURE


def bolum_videosu(durum, bolum, onceki, soru, esik, cikti, kapak=None, anlatim=None):
    """Bölüm 2 ve sonrası (27,6 sn): kanca ve soru önizlemesi, oy sonucu, sonuç, kısa durum, yeni soru, çağrı."""
    sure = BOLUM_SURE
    bas_hava = resimli.SONUC_HAVASI.get(onceki.get("soru_id"), "gun")
    son_hava = resimli.SORU_HAVASI.get(soru.get("id"), "gun")
    plan = [(0, bas_hava)] + ([(8.0, "gun")] if bas_hava != "gun" else []) + ([(22.0, son_hava)] if son_hava != "gun" else [])
    sahne = Sahne(durum, plan=plan, sonuc_sahne=onceki.get("sahne"), sonuc_etiket=onceki.get("kazanan_etiket", ""))
    olaylar = [(0.2, "vuus"), (0.6, "cin"), (2.8, "cin")] + [(3.0 + k * 0.12, "tik") for k in range(10)]
    olaylar += [(4.3, "pop"), (8.0, "fanfar")] + [(x, "kus") for x in (10.5, 13.0, 20.2, 27.5)] + [(24.0, "cin")]
    olaylar += [(25.3, "pop")] + [(26.0 + k * 0.35, "tik") for k in range(5)] + [(27.2, "fanfar")]
    olaylar = [(yeni_zaman(z), ad) for z, ad in olaylar]
    ses_yolu = Path(cikti).with_suffix(".wav")
    wav_yaz(ses_yolu, ses_uret(olaylar, sure, tohum=bolum, anlatim=anlatim))
    proc = _ffmpeg(cikti, ses_yolu)
    for kare in range(int(sure * FPS)):
        t = kare / FPS
        rgb = bolum_karesi(sahne, durum, bolum, onceki, soru, esik, eski_zaman(t)).convert("RGB")
        proc.stdin.write(rgb.tobytes())
        if kapak and kare == int(yeni_zaman(29) * FPS):
            kapak_yap(rgb, bolum, soru, kapak)
    proc.stdin.close()
    proc.wait()
    ses_yolu.unlink(missing_ok=True)
    if proc.returncode:
        raise RuntimeError("ffmpeg başarısız")
    return cikti


def hatirlatma_videosu(durum, bolum, soru, ilk, toplam, esik, cikti, anlatim=None):
    """48 saatte eşik dolmazsa: kısa hatırlatma (12 sn)."""
    sure = 12.0
    sahne = Sahne(durum, plan=[(0, resimli.SORU_HAVASI.get(soru.get("id"), "gun"))])
    olaylar = [(0.2, "vuus"), (1.0, "cin")] + [(6.0 + k * 0.5, "tik") for k in range(10)]
    ses_yolu = Path(cikti).with_suffix(".wav")
    wav_yaz(ses_yolu, ses_uret(olaylar, sure, tohum=bolum + 1000, anlatim=anlatim))
    proc = _ffmpeg(cikti, ses_yolu)
    for kare in range(int(sure * FPS)):
        t = kare / FPS
        img, lux = sahne.arka_plan(0.9, t)
        img = sahne.nesneler(img, lux, t, {"soru": 1.0, "poz": "dusunuyor"})
        baslik_ust(img, f"YORUMİSTAN · Bölüm {bolum}", 1.0)
        alt_yazi(img, f"{durum.get('kurucu') or 'Kurucu'} hâlâ senin kararını bekliyor.", aralik(t, 0.3, 0.9) * (1 - aralik(t, 3.6, 4.0)))
        fikir_karti(img, ilk, toplam, None, aralik(t, 4.0, 5.0), baslik="Şu ana kadar")
        d = ImageDraw.Draw(img)
        if t > 6:
            golgeli_yazi(d, (W / 2, 1830), f"Bölüm {bolum + 1} için {toplam}/{esik} kişi", font(56), (255, 220, 120))
        proc.stdin.write(img.convert("RGB").tobytes())
    proc.stdin.close()
    proc.wait()
    ses_yolu.unlink(missing_ok=True)
    if proc.returncode:
        raise RuntimeError("ffmpeg başarısız")
    return cikti


def ozet_videosu(durum, kararlar, cikti, kapak=None):
    """Haftalık kısa özet (Shorts/Reels): "Şimdiye kadar" + son kararlar kart kart + çağrı.
    kararlar: [{"bolum", "etiket", "sonuc"}] (en çok 6). Seslendirme yok, kredi harcamaz."""
    kararlar = kararlar[-6:]
    adim = 3.2
    bas = 3.0
    son = bas + adim * len(kararlar)
    sure = son + 4.5
    sahne = Sahne(durum, plan=[(0, "gun")], sonuc_sahne="sevincli")
    olaylar = [(0.2, "vuus"), (1.0, "cin")] + [(bas + k * adim, "pop") for k in range(len(kararlar))] + [(son, "fanfar")]
    olaylar += [(x, "kus") for x in (2.0, 9.0, 16.0)]
    ses_yolu = Path(cikti).with_suffix(".wav")
    wav_yaz(ses_yolu, ses_uret(olaylar, sure, tohum=int(durum.get("bolum", 1)) + 500))
    proc = _ffmpeg(cikti, ses_yolu)
    kurucu = durum.get("kurucu") or "Kurucu"
    yer = durum.get("krallik") or durum.get("vadi") or "Yorumistan"
    for kare in range(int(sure * FPS)):
        t = kare / FPS
        img, lux = sahne.arka_plan(0.9, t)
        img = sahne.nesneler(img, lux, t, {"soru": 0, "poz": "sevincli" if t >= son else "ayakta"})
        if kis_mi(durum):
            kar_yagdir(img, t)
        d = ImageDraw.Draw(img)
        baslik_ust(img, "YORUMİSTAN · Şimdiye kadar", 1.0)
        if t < bas:
            alt_yazi(img, f"{kurucu} ve {yer}: bu hafta sizin kararlarınızla neler oldu?",
                     aralik(t, 0.3, 0.9) * (1 - aralik(t, bas - 0.4, bas)), boy=60)
        for k, x in enumerate(kararlar):
            b0 = bas + k * adim
            if b0 <= t < b0 + adim:
                al = aralik(t, b0, b0 + 0.4) * (1 - aralik(t, b0 + adim - 0.3, b0 + adim))
                golgeli_yazi(d, (W / 2, 440), f"Bölüm {x['bolum']}", font(48), (255, 220, 120))
                alt_yazi(img, f"“{x['etiket']}” dediniz.", al, y=560, boy=56)
                alt_yazi(img, x["sonuc"], al, y=760, boy=48)
        if t >= son:
            al = aralik(t, son, son + 0.5)
            alt_yazi(img, "Sıradaki kararı sen ver! Son bölüme yorumunu yaz.", al, boy=60)
        rgb = img.convert("RGB")
        proc.stdin.write(rgb.tobytes())
        if kapak and kare == int((bas + 0.8) * FPS):
            rgb.save(kapak, quality=90)
    proc.stdin.close()
    proc.wait()
    ses_yolu.unlink(missing_ok=True)
    if proc.returncode:
        raise RuntimeError("ffmpeg başarısız")
    return cikti


# ------------------------------------------------------------------ dünya haritası (krallıklar)

BIZIM_RENK = (196, 98, 48)       # pas turuncusu sancak
HARITA_W, HARITA_H = 960, 860
BOLGELER = {
    "merkez": [(0.35, 0.36), (0.65, 0.36), (0.68, 0.62), (0.5, 0.72), (0.32, 0.62)],
    "kuzey": [(0.04, 0.04), (0.96, 0.04), (0.78, 0.30), (0.65, 0.36), (0.35, 0.36), (0.22, 0.30)],
    "bati": [(0.04, 0.04), (0.22, 0.30), (0.35, 0.36), (0.32, 0.62), (0.20, 0.80), (0.04, 0.96)],
    "dogu": [(0.96, 0.04), (0.96, 0.96), (0.80, 0.80), (0.68, 0.62), (0.65, 0.36), (0.78, 0.30)],
    "guney": [(0.04, 0.96), (0.20, 0.80), (0.32, 0.62), (0.5, 0.72), (0.68, 0.62), (0.80, 0.80), (0.96, 0.96)],
}
ETIKET_YERI = {"merkez": (0.5, 0.52), "kuzey": (0.5, 0.15), "bati": (0.165, 0.49), "dogu": (0.835, 0.49), "guney": (0.5, 0.83)}
SEHIR_YERI = {"kuzey": [(0.32, 0.25), (0.68, 0.24), (0.5, 0.27)], "bati": [(0.24, 0.66), (0.14, 0.30), (0.12, 0.80)],
              "dogu": [(0.76, 0.66), (0.84, 0.30), (0.86, 0.80)], "guney": [(0.24, 0.89), (0.76, 0.89), (0.5, 0.915)]}


def _parsomen():
    yol = next((KOK_GORSEL / f"harita{u}" for u in (".png", ".jpg") if (KOK_GORSEL / f"harita{u}").exists()), None)
    if yol:
        g = Image.open(yol).convert("RGBA")
        o = max(HARITA_W / g.width, HARITA_H / g.height)
        g = g.resize((int(g.width * o + 1), int(g.height * o + 1)), Image.LANCZOS)
        x0, y0 = (g.width - HARITA_W) // 2, (g.height - HARITA_H) // 2
        return g.crop((x0, y0, x0 + HARITA_W, y0 + HARITA_H))
    rnd = np.random.default_rng(7)
    taban = np.zeros((HARITA_H, HARITA_W, 3), np.float32) + np.array([233, 214, 172], np.float32)
    gurultu = rnd.normal(0, 9, (HARITA_H // 8, HARITA_W // 8)).astype(np.float32)
    gurultu = np.array(Image.fromarray(gurultu).resize((HARITA_W, HARITA_H), Image.BICUBIC))
    yy, xx = np.mgrid[0:HARITA_H, 0:HARITA_W]
    kenar = ((xx / HARITA_W - 0.5) ** 2 + (yy / HARITA_H - 0.5) ** 2) * 120
    taban = taban + gurultu[..., None] - kenar[..., None]
    return Image.fromarray(np.clip(taban, 0, 255).astype(np.uint8)).convert("RGBA")


KOK_GORSEL = Path(__file__).resolve().parent.parent / "gorseller"


def harita_ciz(durum):
    """Dünya haritası: bizim krallık ortada, dört komşu çevrede. Fethedilen şehirler bizim renkte görünür."""
    import motor
    dunya = durum.get("dunya") or {}
    tanim = {k["ad"]: k for k in motor.oku(motor.KOK / "veri" / "krallik.json")["krallar"]}
    img = _parsomen()
    kat = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(kat)
    P = lambda p: (p[0] * HARITA_W, p[1] * HARITA_H)  # noqa: E731
    # deniz (doğu kıyısı)
    d.polygon([P((0.90, 0.04)), P((0.96, 0.04)), P((0.96, 0.96)), P((0.88, 0.96)), P((0.92, 0.6))], fill=(90, 150, 200, 120))
    for ad, k in tanim.items():
        d.polygon([P(p) for p in BOLGELER[k["bolge"]]], fill=tuple(k["renk"]) + (70,), outline=(90, 70, 50, 200), width=3)
    d.polygon([P(p) for p in BOLGELER["merkez"]], fill=BIZIM_RENK + (110,), outline=(90, 50, 30, 230), width=4)
    img.alpha_composite(kat)
    d = ImageDraw.Draw(img)
    f_buyuk, f_kucuk, f_sehir = font(34), font(24, False), font(23)
    topraklar = {t["sehir"] for t in dunya.get("topraklar", [])}
    for ad, k in tanim.items():
        sehirler = k["sehirler"]
        for i, sehir in enumerate(sehirler):
            x, y = P(SEHIR_YERI[k["bolge"]][i % 3])
            bizim = sehir in topraklar
            if bizim:   # fethedilen şehirle başkent arasında yol
                d.line([P(ETIKET_YERI["merkez"]), (x, y)], fill=BIZIM_RENK + (255,), width=5)
            renk = BIZIM_RENK if bizim else tuple(k["renk"])
            d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=renk, outline=(40, 30, 20), width=3)
            d.text((x, y + 30), sehir, font=f_sehir, fill=(60, 40, 25), anchor="mm")
        lx, ly = P(ETIKET_YERI[k["bolge"]])
        golgeli_yazi(d, (lx, ly - 36), ad, f_buyuk, tuple(k["renk"]), kenar=4, kenar_renk=(250, 240, 215))
        il = dunya.get("krallar", {}).get(ad, {}).get("iliski", k["iliski"])
        durum_ad, renk = ("Dost", (40, 130, 60)) if il >= 30 else ("Düşman", (170, 40, 40)) if il <= -30 else ("Tarafsız", (110, 95, 70))
        d.text((lx, ly + 4), durum_ad, font=f_kucuk, fill=renk, anchor="mm")
    bizim_ad = durum.get("krallik") or durum.get("vadi") or "Yorumistan"
    mx, my = P(ETIKET_YERI["merkez"])
    d.polygon([(mx, my - 78), (mx + 26, my - 66), (mx, my - 54)], fill=BIZIM_RENK)        # sancak
    d.line([(mx, my - 80), (mx, my - 30)], fill=(60, 40, 25), width=4)
    golgeli_yazi(d, (mx, my), bizim_ad, font(44), (255, 240, 220), kenar=5, kenar_renk=(90, 45, 20))
    d.rounded_rectangle([2, 2, HARITA_W - 3, HARITA_H - 3], 26, outline=(110, 80, 50), width=6)
    maske = Image.new("L", img.size, 0)
    ImageDraw.Draw(maske).rounded_rectangle([0, 0, HARITA_W - 1, HARITA_H - 1], 28, fill=255)
    img.putalpha(maske)
    return img


_HARITA_ONBELLEK = {}


def harita_goster(img, durum, al, anahtar):
    if al <= 0:
        return img
    if anahtar not in _HARITA_ONBELLEK:
        _HARITA_ONBELLEK.clear()
        _HARITA_ONBELLEK[anahtar] = harita_ciz(durum)
    h = _HARITA_ONBELLEK[anahtar]
    img = img.convert("RGBA")
    kat = Image.new("RGBA", img.size, (0, 0, 0, 0))
    kay = int(lerp(50, 0, kolay(al)))
    kat.paste(h, ((W - HARITA_W) // 2, 900 + kay), h)
    if al < 1:
        a = kat.getchannel("A").point(lambda v: int(v * al))
        kat.putalpha(a)
    img.alpha_composite(kat)
    return img
