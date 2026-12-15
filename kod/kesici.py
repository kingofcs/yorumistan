"""Beyaz zeminli çizimlerden (karakter kartı, poz, nesne) şeffaf arka planlı figür keser.

Gemini görselleri düz beyaz zeminde üretiliyor. Kesim tam çözünürlükte yapılır:
  1. Zemin adayı: beyaz ya da renksiz açık gri (figür altına çizilen gölge lekesi dahil).
  2. Kenara bağlı zemin adayları silinir.
  3. Figürün içinde kalan kapalı boşluklar (bacak arası, kol ile gövde arası) da silinir,
     ama yalnız düz kâğıt beyazıysa: köpeğin beyaz göğsü gibi çizgili/gölgeli beyazlar kalır.
  4. Küçük kopuk parçalar (etiket yazısı, leke) atılır; büyük parçalar (çalı çırpı) kalır.
  5. Kenar: beyaza dönen kenar pikselleri saydamlaştırılır, beyaz çerçeve kalmaz.
"""
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

ESIK = 226          # bundan açık ve renksiz pikseller zemin adayı
GRI_ESIK = 178      # gölge lekesi: bundan açık ve neredeyse renksiz
RENKSIZ = 24        # en büyük ile en küçük kanal farkı bundan azsa renksiz


def kes(img, kutu=None, delik=True, en_az_parca=0.04, kapat=3, golge=True, golge_renk=52, kagit_esik=236, kagit_oran=0.6):
    """img: PIL görsel. kutu: (x0, y0, x1, y1) varsa önce kırpılır.
    delik: kapalı beyaz boşlukları da sil. Döner: kırpılmış RGBA."""
    img = img.convert("RGB")
    if kutu:
        img = img.crop(kutu)
    a = np.asarray(img).astype(np.int16)
    en_az, en_cok = a.min(axis=2), a.max(axis=2)
    renk = en_cok - en_az
    aday = (en_az > ESIK) | ((en_az > GRI_ESIK) & (renk < RENKSIZ))

    # çizgideki küçük açıklıkları geçici kapat (tüy, saç uçları), sonra kenara bağlı zemini bul
    kapali = ndimage.binary_dilation(~aday, iterations=kapat)
    etiket0, _ = ndimage.label(~kapali)
    kenar0 = np.unique(np.concatenate([etiket0[0], etiket0[-1], etiket0[:, 0], etiket0[:, -1]]))
    zemin = ndimage.binary_dilation(np.isin(etiket0, kenar0[kenar0 > 0]), iterations=kapat + 1) & aday

    if delik:
        # kapalı boşluklar: zemin olmayan, yeterince büyük, çoğu düz kâğıt beyazı parçalar
        kalan = aday & ~zemin
        etiket, n = ndimage.label(kalan)
        if n:
            toplam = aday.size
            idx = np.arange(1, n + 1)
            boy = ndimage.sum(kalan, etiket, index=idx)
            kagit = ndimage.sum(en_az > kagit_esik, etiket, index=idx)
            delikler = [i + 1 for i in range(n) if boy[i] > toplam * 0.00015 and kagit[i] / boy[i] > kagit_oran]
            if delikler:
                zemin |= np.isin(etiket, delikler)

    if golge:
        # sulu boya gölge lekesi (bej/gri, mürekkepsiz): zeminden başlayıp yalnız figürün alt kısmına yayıl.
        # Mürekkep çizgisi yayılmayı durdurur, böylece beyaz pati ve tüyler kalır.
        leke = (en_az > 150) & (en_az < 233) & (renk < golge_renk) & ~zemin
        satirlar = np.where((~zemin).any(axis=1))[0]
        if len(satirlar):
            alt = satirlar[0] + int((satirlar[-1] - satirlar[0]) * 0.62)
            leke[:alt] = False
            leke &= ~ndimage.binary_dilation(en_cok < 125, iterations=3)   # mürekkep çizgisi duvar olsun
            e2, _ = ndimage.label(leke | zemin)
            bagli = np.unique(e2[zemin])
            zemin |= np.isin(e2, bagli[bagli > 0]) & leke

    figur = ~zemin
    # küçük kopuk parçaları at
    fe, fn = ndimage.label(figur)
    if fn > 1:
        boy = ndimage.sum(figur, fe, index=np.arange(1, fn + 1))
        tut = [i + 1 for i, b in enumerate(boy) if b >= boy.max() * en_az_parca]
        figur = np.isin(fe, tut)

    # kenar: figür sınırındaki açık pikselleri beyazlığına göre saydamlaştır
    ic = ndimage.binary_erosion(figur, iterations=2)
    bant = figur & ~ic
    beyazlik = np.clip((en_az - 170) / 60.0, 0, 1) * np.clip((30 - renk) / 20.0, 0, 1)
    alfa = figur.astype(np.float32)
    alfa[bant] = 1.0 - beyazlik[bant]
    alfa = np.asarray(Image.fromarray((alfa * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))).astype(np.uint8)

    sonuc = Image.fromarray(np.dstack([np.asarray(img), alfa]), "RGBA")
    bb = Image.fromarray(alfa).point(lambda v: 255 if v > 24 else 0).getbbox()
    return sonuc.crop(bb) if bb else sonuc
