"""Beyaz zeminli çizimlerden (karakter kartı, poz, nesne) şeffaf arka planlı figür keser.
Gemini görselleri düz beyaz zeminde üretiliyor; zemin kenarlardan taşkın doldurmayla silinir,
figürün içindeki beyaz yerler (köpeğin göğsü, gözler) korunur. Etiket yazıları gibi ayrı
parçalar atılır: sadece en büyük parça kalır."""
from collections import deque

import numpy as np
from PIL import Image, ImageFilter

ESIK = 232      # bundan açık pikseller "beyaz zemin" sayılır
KUCULT = 4      # taşkın doldurma bu oranda küçültülmüş maskede yapılır (hız için)


def _tasma(beyaz):
    """Kenarlara bağlı beyaz bölge (True = zemin)."""
    h, w = beyaz.shape
    zemin = np.zeros_like(beyaz)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if beyaz[y, x] and not zemin[y, x]:
                zemin[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if beyaz[y, x] and not zemin[y, x]:
                zemin[y, x] = True
                q.append((y, x))
    while q:
        y, x = q.popleft()
        for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= ny < h and 0 <= nx < w and beyaz[ny, nx] and not zemin[ny, nx]:
                zemin[ny, nx] = True
                q.append((ny, nx))
    return zemin


def _en_buyuk_parca(dolu):
    h, w = dolu.shape
    etiket = np.zeros((h, w), np.int32)
    boyut, no = {}, 0
    for y0 in range(h):
        for x0 in range(w):
            if dolu[y0, x0] and not etiket[y0, x0]:
                no += 1
                etiket[y0, x0] = no
                q, n = deque([(y0, x0)]), 0
                while q:
                    y, x = q.popleft()
                    n += 1
                    for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                        if 0 <= ny < h and 0 <= nx < w and dolu[ny, nx] and not etiket[ny, nx]:
                            etiket[ny, nx] = no
                            q.append((ny, nx))
                boyut[no] = n
    if not boyut:
        return dolu
    return etiket == max(boyut, key=boyut.get)


def kes(img, kutu=None, tek_parca=True):
    """img: PIL görsel. kutu: (x0, y0, x1, y1) varsa önce kırpılır. Döner: kırpılmış RGBA."""
    img = img.convert("RGB")
    if kutu:
        img = img.crop(kutu)
    w, h = img.size
    kucuk = img.resize((max(1, w // KUCULT), max(1, h // KUCULT)), Image.BILINEAR)
    a = np.asarray(kucuk).astype(np.int16)
    beyaz = a.min(axis=2) > ESIK - 6
    zemin = _tasma(beyaz)
    figur = ~zemin
    if tek_parca:
        figur = _en_buyuk_parca(figur)
    # maskeyi büyüt, kenarları tam çözünürlükte inceltip yumuşat
    maske = Image.fromarray((figur * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)
    maske = maske.filter(ImageFilter.MaxFilter(5))
    m = np.asarray(maske).astype(np.float32) / 255
    tam = np.asarray(img).astype(np.int16)
    beyazlik = np.clip((tam.min(axis=2) - (ESIK - 20)) / 20.0, 0, 1)   # 1 = beyaz
    kenar = (m > 0.02) & (m < 0.98) | (m >= 0.98)
    alfa = np.where(kenar, m * (1 - beyazlik * (m < 0.999)), 0)
    alfa = np.clip(alfa, 0, 1)
    # beyaz hâleyi azaltmak için kenarı 1 piksel içeri çek
    alfa = np.asarray(Image.fromarray((alfa * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))).astype(np.float32) / 255
    rgba = np.dstack([np.asarray(img), (alfa * 255).astype(np.uint8)])
    sonuc = Image.fromarray(rgba, "RGBA").filter(ImageFilter.SMOOTH)
    sonuc.putalpha(Image.fromarray((alfa * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8)))
    bb = sonuc.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
    return sonuc.crop(bb) if bb else sonuc
