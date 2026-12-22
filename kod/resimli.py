"""Resimli sahne: Gemini ile çizilen masal kitabı görselleriyle bölüm kareleri.

gorseller/ klasöründeki dosyaları kullanır (adlar görsel belgesindeki tablolarla aynı):
  arka-<aşama>-<gun|aksam|gece|firtina>.jpg|png   dikey vadi
  kurucu-<poz>.png, kopek-<poz>.png, yolcu-<poz>.png   beyaz zeminli ya da şeffaf figürler
  nesne-<ad>.png                                       beyaz zeminli nesneler
Beyaz zeminli dosyalar yüklenirken kesilir (kesici.py); yeni bir poz gorseller/ klasörüne
konduğu an kullanılmaya başlar. Eksik görselin yerine en yakını kullanılır:
  arka plan: aynı aşamanın gündüz görseli renk tonlanarak, yoksa önceki aşama;
  poz: kurucu-ayakta.
"""
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, ImageDraw, ImageEnhance, ImageFilter

import kesici

KOK = Path(__file__).resolve().parent.parent
KLASOR = KOK / "gorseller"
W, H = 1080, 1920
PAY = 1.08                      # kamera hareketi için dünya ekrandan bu kadar büyük
DW, DH = int(W * PAY), int(H * PAY)
HAVALAR = ("gun", "aksam", "gece", "firtina")

# Gündüz görselinden türetilen sürümlerin renk tonu (eksik akşam/gece/fırtına için)
TON = {"gun": (1.0, 1.0, 1.0, 1.0), "aksam": (1.08, 0.86, 0.68, 0.92),
       "gece": (0.42, 0.50, 0.78, 0.62), "firtina": (0.62, 0.66, 0.74, 0.80)}
# Figürlerin her havadaki ışığı (çarpan)
FIGUR_ISIK = {"gun": (1.0, 1.0, 1.0), "aksam": (1.05, 0.86, 0.72),
              "gece": (0.48, 0.55, 0.80), "firtina": (0.66, 0.70, 0.78)}

# Bir önceki bölümün sonucuna (kart seçeneğindeki "sahne") göre Kerem'in pozu
SONUC_POZU = {"ates": "ates-basinda", "barinak": "insa", "av": "mizrak", "nehir": "su-iciyor",
              "yagmur": "insa", "kuyu": "insa", "orman": "odun", "tepe": "isaret", "kiyi": "yuruyor",
              "firtina": "korkmus", "kopek": "el-sallar", "dinlen": "uyuyor", "calis": "odun",
              "tabela": "sevincli", "yolcu": "el-sallar", "saklan": "korkmus", "alet": "ayakta",
              "sevincli": "sevincli", "el-sallar": "el-sallar", "yuruyor": "yuruyor", "ayakta": "ayakta"}
ALET_POZU = {"balta": "balta", "mızrak": "mizrak", "mizrak": "mizrak", "olta": "olta"}
# Sorulara göre bölüm sonundaki hava (soru sorulurken)
SORU_HAVASI = {"ilk_gece": "aksam", "firtina": "firtina"}
# Önceki soruya göre bölüm başındaki hava
SONUC_HAVASI = {"ilk_gece": "gece", "firtina": "firtina"}

# Yerleşim (dünya koordinatı, 0-1). Ayak hizası alt üçte birin içinde.
YER = {"koyluler": (0.55, 0.80), "kurucu": (0.30, 0.905), "kopek": (0.72, 0.915), "yolcu": (0.80, 0.895),
       "ates": (0.52, 0.875), "barinak": (0.86, 0.845), "kuyu": (0.12, 0.86)}
# Pozların ayakta duran Kerem'e göre boyu (oturan, diz çöken, yatan daha kısa görünür)
POZ_BOY = {"uyanis": 0.60, "ates-basinda": 0.58, "ates-yakiyor": 0.66, "uyuyor": 0.33, "su-iciyor": 0.62,
           "korkmus": 0.66, "insa": 0.72, "odun": 1.0, "sevincli": 1.08, "lider": 1.0, "balta": 1.0,
           "el-sallar": 1.04, "isaret": 0.96, "mizrak": 0.98, "olta": 1.2, "yuruyor": 1.0}
# Havada duran pozlar: ayak yerden bu oranda (figür boyuna göre) yukarıda, gölge yerde kalır
POZ_HAVA = {"sevincli": 0.10}
# Köpek ve Yolcu pozları: dikey boy çarpanı (oturan köpek = 1.0, ayakta Yolcu = 1.0)
KOPEK_BOY = {"oturuyor": 1.0, "cekingen": 0.66, "kosuyor": 0.8, "uyuyor": 0.5,
             "yurume-1": 0.8, "yurume-2": 0.8, "yurume-3": 0.8, "yurume-4": 0.8}
KOPEK_KAY = {"cekingen": (0.09, 0.015), "uyuyor": (0.08, 0.02)}   # geniş pozlar ateşe binmesin: sağa ve öne
YOLCU_BOY = {"anlatiyor": 0.84}
KOSARAK_GELIR = ("av", "kiyi", "orman", "nehir")      # bu sonuçlarda köpek koşarak sahneye girer
GEZI = ("kiyi", "tepe", "nehir", "orman")              # Yolcu haritaya bakar
# Kurulan yapıların sahnedeki yerleri (sırayla dolar) ve genişlikleri (ekran oranı)
NESNE_YUVA = [(0.86, 0.835), (0.12, 0.845), (0.68, 0.80), (0.38, 0.79), (0.95, 0.79), (0.05, 0.79)]
NESNE_GEN = {"barinak": 0.30, "cadir": 0.26, "kuyu": 0.20, "odun": 0.20, "kurutma": 0.26, "yagmur-kabi": 0.20,
             "kulube": 0.30, "tarla": 0.34, "ahir": 0.32, "degirmen": 0.34, "kopru-ahsap": 0.30, "ev": 0.30,
             "pazar": 0.40, "demirci": 0.34, "kopru-tas": 0.34, "sur": 0.40, "liman": 0.34, "bayrak": 0.16}
BOY = {"kurucu": 0.285, "kopek": 0.15, "yolcu": 0.28, "ates": 0.12, "barinak": 0.16, "kuyu": 0.11}


def hazir():
    return (KLASOR / "arka-1-gun.jpg").exists() or (KLASOR / "arka-1-gun.png").exists()


def _bul(ad):
    for uz in (".png", ".jpg", ".jpeg", ".webp"):
        p = KLASOR / f"{ad}{uz}"
        if p.exists():
            return p
    if ad.startswith("nesne-"):                     # izleyici fikriyle kurulan, sonradan çizilen yapılar (serbest.py)
        p = KOK / "veri" / "serbest" / f"{ad}.png"
        if p.exists():
            return p
    return None


def _figur(ad, yukseklik):
    """Figürü yükler; şeffaf değilse beyaz zemini keser; istenen yüksekliğe ölçekler."""
    p = _bul(ad)
    if not p:
        return None
    img = Image.open(p)
    if img.mode != "RGBA" or img.getchannel("A").getextrema()[0] == 255:
        yumusak = p.name.startswith(("kopek", "nesne-ates-sonmus"))   # beyaz tüy ve kül: delik açma
        img = kesici.kes(img, delik=not yumusak, kapat=6 if yumusak else 3)
    olcek = yukseklik / img.height
    return img.resize((max(1, int(img.width * olcek)), int(yukseklik)), Image.LANCZOS)


def _ton(img, hava):
    r, g, b, parlak = TON[hava]
    a = np.asarray(img, np.float32)
    a = a * np.array([r, g, b], np.float32) * parlak
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def _isikla(fig, hava):
    if fig is None or hava == "gun":
        return fig
    r, g, b = FIGUR_ISIK[hava]
    a = np.asarray(fig, np.float32).copy()
    a[..., :3] *= np.array([r, g, b], np.float32)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def _kolay(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# Yürüme döngüleri: <ad>-1..4.png. Sıra: bir adımın kareleri (4. kare 1.'nin benzeri olan döngülerde 3 kare yeter)
DONGU = {"koylu-coban-yurume": [1, 2, 3], "koylu-yasli-yurume": [1, 2, 3], "koylu-demirci-yurume": [1, 2, 3],
         "koylu-ciftci-yurume": [1, 2, 3], "koylu-kiz-yurume": [1, 2, 3], "koylu-tuccar-yurume": [1, 2, 3],
         "kurucu-yurume": [1, 2, 3], "kurucu-lider-yurume": [1, 2, 3], "yolcu-yurume": [1, 2, 3],
         "kopek-yurume": [1, 2, 3, 4]}
# Bir adımda figür boyunun ne kadarı yol alınır (ayak yerde kaymasın diye hız buna göre)
ADIM_BOYU = {"kurucu-yurume": 0.2, "kurucu-lider-yurume": 0.2, "yolcu-yurume": 0.19, "kopek-yurume": 0.3}


# Arkadan geçen köylüler: boy (yetişkin = 1), hız çarpanı (yaşlı yavaş)
KOYLULER = {"koylu-ciftci": (1.0, 1.0), "koylu-demirci": (0.97, 1.0), "koylu-tuccar": (1.0, 0.95),
            "koylu-yasli": (0.93, 0.6), "koylu-kiz": (0.7, 1.05), "koylu-coban": (0.82, 1.1)}


def yurume_karesi(ad, faz):
    """faz = atılan adım sayısı (ondalıklı). Döngünün o anki karesinin poz adını döndürür (ör. 'yurume-2')."""
    sira = DONGU.get(ad)
    if not sira or not _bul(f"{ad}-1"):
        return None
    adim_kare = len(sira) if ad != "kopek-yurume" else 2        # köpek: 4 kare = 2 adım (tırıs)
    k = sira[int(faz * adim_kare) % len(sira)]
    return f"{ad.split('-', 1)[1]}-{k}"


class ResimliSahne:
    resimli = True

    def __init__(self, durum, plan=None, sonuc_sahne=None, sonuc_etiket=""):
        """plan: [(saniye, hava), ...] hava geçiş anahtarları (sıralı)."""
        self.durum = durum
        self.asama = int(durum.get("asama", 1) or 1)
        self.plan = plan or [(0, "gun")]
        self._arka, self._fig, self._yagmur = {}, {}, None
        self.binalar = set(durum.get("binalar", []))
        dostlar = durum.get("dostlar", [])
        self.kopek_var = "Köpek" in dostlar
        self.yolcu_var = "Yolcu" in dostlar
        self.koylu_var = self.asama >= 3 or int(durum.get("nufus", 1) or 1) >= 5
        self.sonuc_sahne = sonuc_sahne or ""
        poz = SONUC_POZU.get(sonuc_sahne or "", "ayakta")
        if sonuc_sahne == "alet":
            poz = next((v for k, v in ALET_POZU.items() if k in (sonuc_etiket or "").lower()), "ayakta")
        self.sonuc_pozu = poz
        self.rnd = random.Random(int(durum.get("bolum", 1)) * 7919)
        self.yildizlar = [(self.rnd.random() * DW, self.rnd.random() * DH * 0.36, self.rnd.random() * 6.28)
                          for _ in range(26)]

    # ------------------------------------------------------------ varlıklar
    def arka(self, hava):
        if hava not in self._arka:
            img = None
            for a in range(self.asama, 0, -1):
                p = _bul(f"arka-{a}-{hava}")
                if p:
                    img = Image.open(p).convert("RGB")
                    break
                p = _bul(f"arka-{a}-gun")
                if p:
                    img = _ton(Image.open(p).convert("RGB"), hava)
                    break
            if img is None:
                raise RuntimeError("gorseller/arka-1-gun bulunamadı")
            # dünyaya oturt: genişliği DW'ye göre ölçekle, dikeyde ortala/kırp
            olcek = max(DW / img.width, DH / img.height)
            img = img.resize((int(img.width * olcek + 0.5), int(img.height * olcek + 0.5)), Image.LANCZOS)
            x0, y0 = (img.width - DW) // 2, (img.height - DH) // 2
            self._arka[hava] = img.crop((x0, y0, x0 + DW, y0 + DH))
        return self._arka[hava]

    def figur(self, kim, poz, hava):
        anahtar = (kim, poz, hava)
        if anahtar not in self._fig:
            yuk = int(DH * BOY.get(kim, 0.28))
            if kim == "nesne" and poz.startswith("ates"):
                # yanan ve sönmüş ateşin taş çemberi aynı genişlikte olsun
                f = _figur(f"{kim}-{poz}", 1000)
                if f is not None:
                    gen = DW * 0.27
                    f = f.resize((int(gen), int(f.height * gen / f.width)), Image.LANCZOS)
            else:
                if kim == "kurucu" and _bul(f"kurucu-{poz}"):
                    yuk = int(yuk * POZ_BOY.get(poz, 1.0))
                if kim == "kopek" and _bul(f"kopek-{poz}"):
                    yuk = int(yuk * KOPEK_BOY.get(poz, 1.0))
                if kim == "yolcu" and _bul(f"yolcu-{poz}"):
                    yuk = int(yuk * YOLCU_BOY.get(poz, 1.0))
                if kim == "koyluler":
                    # grup görseli geniş: genişliği ekranın %64'ü olsun (arkada, uzakta duruyorlar)
                    p = _bul(f"koyluler-{poz}")
                    if p:
                        with Image.open(p) as g:
                            yuk = int(DW * 0.64 * g.height / g.width)
                f = _figur(f"{kim}-{poz}", yuk)
            if f is None and kim == "kurucu":
                f = _figur("kurucu-ayakta", yuk)
            if f is None and kim == "kopek":
                f = _figur("kopek-oturuyor", yuk)
            if f is None and kim == "yolcu":
                f = _figur("yolcu-ayakta", int(DH * BOY["yolcu"]))
            if f is None and kim == "koyluler":
                f = _figur("koyluler-calisiyor", yuk)
            self._fig[anahtar] = _isikla(f, hava)
        return self._fig[anahtar]

    def portre(self):
        p = _bul("kurucu-portre")
        return Image.open(p).convert("RGBA").resize((280, 280), Image.LANCZOS) if p else None

    # ------------------------------------------------------------ zaman
    def hava_agirlik(self, t):
        """(hava1, hava2, karışım) -- iki hava arasında 2,5 saniyelik geçiş."""
        onceki = self.plan[0][1]
        for bas, hava in self.plan[1:]:
            if t < bas:
                return onceki, onceki, 0.0
            if t < bas + 2.5:
                return onceki, hava, _kolay((t - bas) / 2.5)
            onceki = hava
        return onceki, onceki, 0.0

    # ------------------------------------------------------------ eski arayüz
    def arka_plan(self, p, t):
        """Eski çizim motoruyla aynı imza: (dünya görseli, ışık). p kullanılmaz; hava plandan gelir."""
        h1, h2, k = self.hava_agirlik(t)
        img = self.arka(h1)
        if k > 0:
            img = Image.blend(img, self.arka(h2), k)
        img = img.convert("RGBA")
        self._hava = (h1, h2, k)
        return img, None

    def nesneler(self, img, lux, t, insan_durumu):
        """Binalar, ateş, köpek, yolcu ve kurucu; sonra hava efektleri ve kamera."""
        h1, h2, k = getattr(self, "_hava", ("gun", "gun", 0.0))
        hava = h2 if k > 0.5 else h1
        d = ImageDraw.Draw(img)
        gece_mi = {"gece": 1.0, "aksam": 0.4}
        karanlik = gece_mi.get(h1, 0) * (1 - k) + gece_mi.get(h2, 0) * k
        # yıldız pırıltısı (gece)
        if karanlik > 0.7:
            for (x, y, f) in self.yildizlar:
                al = int(200 * (karanlik - 0.7) / 0.3 * max(0, math.sin(t * 2.2 + f)))
                if al > 20:
                    d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 255, 230, al))
        # ateş (izleyiciler yaktırdıysa)
        if "ates" in self.binalar:
            self._ates(img, t, karanlik)
        self._nesneler_koy(img, hava)
        # kurucu: görünürlük (uyanış), poz, nefes
        poz = insan_durumu.get("poz") or "ayakta"
        soru_ani = poz == "dusunuyor" or bool(insan_durumu.get("soru"))
        # köylüler arkada, grup halinde
        if self.koylu_var:
            kp = "toplanti" if (soru_ani or karanlik > 0.6) else ("kutlama" if poz == "sevincli" else "calisiyor")
            f = self.figur("koyluler", kp, hava)
            if f is not None:
                self._koy(img, f, YER["koyluler"], golge=0.6)
        if self.koylu_var:
            self._gecenler(img, t, hava)
        if self.yolcu_var:
            if soru_ani or karanlik > 0.6:
                yp = "anlatiyor"                       # soruyu Kerem'le konuşuyor / ateş başında
            elif self.sonuc_sahne == "yolcu" and t < 3.6 and _bul("yolcu-yurume-1"):
                u = t / 3.6
                yol = 1 - (1 - u) ** 2
                yx_gel = 1.2 - (1.2 - YER["yolcu"][0]) * yol      # sağdan gelir
                adim = (1.2 - yx_gel) * DW / (DH * BOY["yolcu"] * ADIM_BOYU["yolcu-yurume"])
                yp = yurume_karesi("yolcu-yurume", adim)
            elif self.sonuc_sahne == "yolcu":
                yp = "el-sallar"
            elif self.sonuc_sahne in GEZI:
                yp = "harita"
            else:
                yp = "ayakta" if _bul("yolcu-ayakta") else "yuruyor"
            yx, yy = YER["yolcu"]
            if yp.startswith("yurume-"):
                yx = yx_gel
            self._koy(img, self.figur("yolcu", yp, hava), (yx + (0.04 if yp == "anlatiyor" else 0), yy))
        if self.kopek_var:
            kx, ky = YER["kopek"]
            if poz == "uyuyor" or karanlik > 0.7:
                kp = "uyuyor"
            elif self.sonuc_sahne == "kopek" and t < 9:
                kp = "cekingen"
            elif self.sonuc_sahne in KOSARAK_GELIR and t < 3.0 and (_bul("kopek-yurume-1") or _bul("kopek-kosuyor")):
                # soldan tırısla gelir: sabit hız, yavaşlayarak durur; kareler alınan yola göre ilerler
                u = t / 3.0
                yol = 1 - (1 - u) ** 2
                kx = -0.2 + (kx + 0.2) * yol
                if _bul("kopek-yurume-1"):
                    adim = (kx + 0.2) * DW / (DH * BOY["kopek"] * 0.8 * ADIM_BOYU["kopek-yurume"])
                    kp = yurume_karesi("kopek-yurume", adim)
                else:
                    kp = "kosuyor"
            else:
                kp = "oturuyor"
            dx, dy = KOPEK_KAY.get(kp, (0, 0))
            self._koy(img, self.figur("kopek", kp, hava), (kx + dx, ky + dy))
        if poz == "ayakta" and self.asama >= 5 and _bul("kurucu-lider"):
            poz = "lider"                  # şehir ve ülke aşamasında Kerem saygın bir lider
        if poz == "yuruyor" and insan_durumu.get("adim_faz") is not None:
            ad = "kurucu-lider-yurume" if self.asama >= 5 and _bul("kurucu-lider-yurume-1") else "kurucu-yurume"
            poz = yurume_karesi(ad, insan_durumu["adim_faz"]) or poz
        aci = insan_durumu.get("aci", 0)
        x = YER["kurucu"][0] * DW + insan_durumu.get("dx", 0) * 0.6
        y = YER["kurucu"][1] * DH - insan_durumu.get("bob", 0)
        katmanlar = []                       # (figür, saydamlık)
        if aci > 0 and _bul("kurucu-uyanis"):
            a_uy = min(1.0, aci / 45.0)          # 90..45 derece: uyanış pozu, 45..0: ayakta pozuna geçiş
            katmanlar = [(self.figur("kurucu", "uyanis", hava), a_uy), (self.figur("kurucu", poz, hava), 1 - a_uy)]
        else:
            gorunur = 1.0 - aci / 90.0
            y += (1 - gorunur) * 60
            katmanlar = [(self.figur("kurucu", poz, hava), gorunur)]
        ust = None
        for fig, oran in katmanlar:
            if fig is None or oran <= 0.01:
                continue
            nefes = 1 + 0.006 * math.sin(t * 2.4)
            f2 = fig.resize((fig.width, int(fig.height * nefes)), Image.BILINEAR)
            egim = insan_durumu.get("egim", 0)
            if egim:                                   # yürürken adım adım hafif sallanma
                f2 = f2.rotate(egim, resample=Image.BICUBIC, expand=True, center=(f2.width / 2, f2.height))
            hava_payi = POZ_HAVA.get(poz, 0) * f2.height * (0.8 + 0.2 * abs(math.sin(t * 5)))
            if hava_payi:
                self._golge(img, x, y, f2.width, oran * 0.7)
                self._koy(img, self._saydam(f2, oran), (x / DW, (y - hava_payi) / DH), golge=0)
            elif insan_durumu.get("bob"):                 # adımda yükselir, gölge yerde kalır
                self._golge(img, x, y + insan_durumu["bob"], f2.width, oran)
                self._koy(img, self._saydam(f2, oran), (x / DW, y / DH), golge=0)
            else:
                self._koy(img, self._saydam(f2, oran), (x / DW, y / DH), golge=oran)
            if ust is None or oran > ust[1]:
                ust = (f2, oran)
        if ust and insan_durumu.get("soru"):
            f2 = ust[0]
            self._baloncuk(img, int(x + f2.width * 0.30), int(y - f2.height * 1.02), insan_durumu["soru"])
        self._efekt(img, h1, h2, k, t)
        return self._kamera(img, t)

    # ------------------------------------------------------------ yardımcılar
    def _koy(self, img, fig, yer, golge=1.0):
        if fig is None:
            return
        x, y = yer[0] * DW if yer[0] <= 1 else yer[0], yer[1] * DH if yer[1] <= 1 else yer[1]
        g = Image.new("RGBA", (int(fig.width * 0.9), 40), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((0, 0, g.width - 1, 39), fill=(20, 30, 15, int(90 * golge)))
        g = g.filter(ImageFilter.GaussianBlur(8))
        img.alpha_composite(g, (int(x - g.width / 2), int(y - 22)))
        img.alpha_composite(fig, (int(x - fig.width / 2), int(y - fig.height)))

    def _nesneler_koy(self, img, hava):
        """İzleyicilerin kurdurduğu yapılar ve kaynak yığınları: arka sırada, karakterlerin arkasında."""
        liste = [b for b in self.durum.get("binalar", []) if b != "ates" and _bul(f"nesne-{b}")]
        if self.asama <= 2:
            if int(self.durum.get("odun", 0) or 0) > 0 and _bul("nesne-odun"):
                liste.append("odun")
            if int(self.durum.get("yiyecek", 0) or 0) > 2 and _bul("nesne-kurutma"):
                liste.append("kurutma")
        gorulen = []
        for b in reversed(liste):  # aynı yapı birden çok kez kurulduysa en son hâli sayılır
            if b not in gorulen:
                gorulen.insert(0, b)
        for i, b in enumerate(gorulen[-len(NESNE_YUVA):]):
            anahtar = ("yapi", b, hava)
            if anahtar not in self._fig:
                f = _figur(f"nesne-{b}", 2000)
                if f is not None:
                    gen = DW * NESNE_GEN.get(b, 0.24)
                    f = _isikla(f.resize((int(gen), int(f.height * gen / f.width)), Image.LANCZOS), hava)
                self._fig[anahtar] = f
            f = self._fig[anahtar]
            if f is not None:
                self._koy(img, f, NESNE_YUVA[i], golge=0.5)

    def _gecenler(self, img, t, hava):
        """Köy aşamasından itibaren arkadan 1-2 köylü yürüyerek geçer; kim ve yön bölüme göre değişir."""
        adlar = [a for a in KOYLULER if _bul(f"{a}-yurume-1")]
        if not adlar:
            return
        b = int(self.durum.get("bolum", 1) or 1)
        plan = [(adlar[b % len(adlar)], 3.0, b % 2 == 0), (adlar[(b * 3 + 1) % len(adlar)], 15.0, b % 2 == 1)]
        if len(adlar) < 2 or b % 3 == 0:
            plan = plan[:1]
        for ad, bas, saga in plan:
            boy_k, hiz_k = KOYLULER[ad]
            yuk = int(DH * BOY["kurucu"] * 0.8 * boy_k)
            adim_px = yuk * 0.4                                  # arkadakiler gerçek adım boyuyla yürür
            hiz = adim_px * 1.7 * hiz_k                           # px/sn: saniyede ~1.7 adım
            yol = (t - bas) * hiz
            gen = DW * 1.3
            if yol < 0 or yol > gen:
                continue
            x = -0.15 * DW + yol if saga else 1.15 * DW - yol
            poz = yurume_karesi(f"{ad}-yurume", yol / adim_px)
            anahtar = ("gecen", ad, poz, yuk, hava, saga)
            if anahtar not in self._fig:
                f = _figur(f"{ad}-{poz.replace(ad.split('-', 1)[1] + '-', '')}" if poz else "", yuk)
                if f is not None:
                    f = _isikla(f, hava)
                    if not saga:
                        f = ImageOps.mirror(f)
                self._fig[anahtar] = f
            f = self._fig[anahtar]
            if f is None:
                continue
            self._koy(img, f, (x / DW, 0.862), golge=0.7)

    def _golge(self, img, x, y, gen, oran):
        g = Image.new("RGBA", (int(gen * 0.8), 40), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((0, 0, g.width - 1, 39), fill=(20, 30, 15, int(90 * oran)))
        g = g.filter(ImageFilter.GaussianBlur(8))
        img.alpha_composite(g, (int(x - g.width / 2), int(y - 22)))

    def _baloncuk(self, img, bx, by, s):
        d = ImageDraw.Draw(img)
        r = 40 * s
        d.ellipse([bx - r, by - r, bx + r, by + r], fill=(255, 252, 240, int(240 * s)), outline=(60, 50, 40, int(220 * s)), width=3)
        d.polygon([(bx - 18 * s, by + r - 6), (bx - 2, by + r - 2), (bx - 30 * s, by + r + 20 * s)], fill=(255, 252, 240, int(240 * s)))
        if s > 0.5:
            import sehir
            d.text((bx, by + 2), "?", font=sehir.font(52), fill=(60, 45, 35), anchor="mm")

    def _ates(self, img, t, karanlik):
        """Yanan ateş gece ve akşam görünür, gündüz ve fırtınada sönmüş ateşe döner (görselleri varsa)."""
        h1, h2, k = getattr(self, "_hava", ("gun", "gun", 0.0))
        firtina = (1 - k) * (h1 == "firtina") + k * (h2 == "firtina")
        yanik = max(0.0, min(1.0, (karanlik - 0.15) / 0.45)) * (1 - firtina)
        x, y = YER["ates"][0] * DW, YER["ates"][1] * DH
        f = self.figur("nesne", "ates", "gun") if _bul("nesne-ates") else None
        fs = self.figur("nesne", "ates-sonmus", h2 if k > 0.5 else h1) if _bul("nesne-ates-sonmus") else None
        if fs is not None and yanik < 1:
            self._koy(img, self._saydam(fs, 1 - yanik), (x / DW, y / DH), golge=0.5 * (1 - yanik))
        if yanik <= 0.01:
            return
        # sıcak ışık halesi (gece daha belirgin)
        r = int(230 + 18 * math.sin(t * 7))
        pay = r                      # bulanıklık kenarda kesilmesin diye boşluk
        hale = Image.new("RGBA", (2 * (r + pay), 2 * (r + pay)), (255, 150, 60, 0))
        ImageDraw.Draw(hale).ellipse((pay, pay, pay + 2 * r, pay + 2 * r), fill=(255, 150, 60, int((30 + 80 * karanlik) * yanik)))
        hale = hale.filter(ImageFilter.GaussianBlur(r // 2))
        img.alpha_composite(hale, (int(x - r - pay), int(y - r - pay - 40)))
        if f is not None:
            olcek = 1 + 0.035 * math.sin(t * 11) + 0.02 * math.sin(t * 17)
            f2 = f.resize((f.width, int(f.height * olcek)), Image.BILINEAR)
            self._koy(img, self._saydam(f2, yanik), (x / DW, y / DH), golge=0.3)
            self._kivilcim(img, x, y - f.height * 0.55, t, yanik)
            return
        # nesne-ates.png yoksa: alev çizmek yerine sıcak ışık ve yükselen kıvılcımlar
        d = ImageDraw.Draw(img)
        cekirdek = Image.new("RGBA", (220, 220), (255, 200, 90, 0))
        ImageDraw.Draw(cekirdek).ellipse((60, 70, 160, 170), fill=(255, 190, 80, int(150 + 60 * math.sin(t * 9))))
        cekirdek = cekirdek.filter(ImageFilter.GaussianBlur(22))
        img.alpha_composite(cekirdek, (int(x - 110), int(y - 150)))
        for n in range(18):
            faz = (t * (0.35 + (n % 5) * 0.07) + n * 0.137) % 1.0
            kx = x + 40 * math.sin(n * 2.1 + t * 1.3) * (0.4 + faz)
            ky = y - 40 - faz * 320
            al = int(230 * (1 - faz))
            r = 3 if n % 3 else 4
            d.ellipse([kx - r, ky - r, kx + r, ky + r], fill=(255, 190 - int(faz * 80), 80, al))

    @staticmethod
    def _saydam(fig, oran):
        if oran >= 0.999:
            return fig
        a = np.asarray(fig).copy()
        a[..., 3] = (a[..., 3] * max(0.0, oran)).astype(np.uint8)
        return Image.fromarray(a, "RGBA")

    def _kivilcim(self, img, x, y, t, oran):
        d = ImageDraw.Draw(img)
        for n in range(12):
            faz = (t * (0.4 + (n % 4) * 0.08) + n * 0.173) % 1.0
            kx = x + 30 * math.sin(n * 2.3 + t * 1.5) * (0.3 + faz)
            ky = y - faz * 260
            al = int(220 * (1 - faz) * oran)
            d.ellipse([kx - 3, ky - 3, kx + 3, ky + 3], fill=(255, 200 - int(faz * 90), 90, al))

    def _efekt(self, img, h1, h2, k, t):
        firtina = (1 - k) * (h1 == "firtina") + k * (h2 == "firtina")
        if firtina > 0.05:
            if self._yagmur is None:
                r = random.Random(5)
                self._yagmur = [(r.random() * DW, r.random() * DH, 40 + r.random() * 50, 0.6 + r.random() * 0.8)
                                for _ in range(260)]
            kat = Image.new("RGBA", img.size, (0, 0, 0, 0))
            d = ImageDraw.Draw(kat)
            for (x, y, uz, hiz) in self._yagmur:
                yy = (y + t * 1600 * hiz) % DH
                xx = (x - (yy - y) * 0.25) % DW
                d.line([(xx, yy), (xx - uz * 0.25, yy + uz)], fill=(210, 220, 235, int(120 * firtina)), width=2)
            img.alpha_composite(kat)
            # şimşek çakması: birkaç saniyede bir kısa parlama
            faz = (t * 0.37) % 1.0
            if faz < 0.035:
                parlak = (1 - abs(faz - 0.017) / 0.017) * 0.55 * firtina
                img.alpha_composite(Image.new("RGBA", img.size, (235, 235, 255, int(255 * max(0, parlak)))))
        else:
            # gündüz/akşam: havada süzülen ışık zerreleri
            d = ImageDraw.Draw(img)
            for n in range(14):
                x = (n * 173 + t * 22 * (1 + n % 3)) % DW
                y = DH * 0.62 + 140 * math.sin(t * 0.5 + n) + n * 18
                al = int(70 + 60 * math.sin(t * 2 + n))
                d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(255, 245, 200, max(0, al)))

    def _kamera(self, img, t):
        """Yavaş yakınlaşma: dünyanın ortasından ekran boyutunda bir pencere alır."""
        z = 1.0 + 0.055 * _kolay(min(1.0, t / 36.0))
        gw, gh = W / z, H / z
        cx = DW * 0.5 + DW * 0.01 * math.sin(t * 0.15)
        cy = DH * 0.52 - DH * 0.015 * _kolay(min(1.0, t / 36.0))
        kutu = (cx - gw / 2, cy - gh / 2, cx + gw / 2, cy + gh / 2)
        return img.resize((W, H), Image.BILINEAR, box=kutu)
