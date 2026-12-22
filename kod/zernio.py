"""Zernio API v2 istemcisi (YouTube, TikTok ve Instagram).
Yollar ve alanlar Zernio API v2 tanımından (openapi-v2.yaml) alındı (15 Aralık 2026). İlk canlı denemede
`python kod/calistir.py --kontrol` bunları okuma işlemleriyle sınar."""
import os
import re
import time
import uuid
from pathlib import Path

import requests

TABAN = os.environ.get("ZERNIO_TABAN", "https://api.zernio.com/v2")


class Zernio:
    def __init__(self, anahtar=None):
        self.anahtar = anahtar or os.environ["ZERNIO_API_KEY"]
        self.s = requests.Session()
        self.s.headers["Authorization"] = f"Bearer {self.anahtar}"

    def _istek(self, yontem, yol, tekrar_anahtari=False, **kw):
        basliklar = kw.pop("headers", {})
        if tekrar_anahtari:
            basliklar["Idempotency-Key"] = kw.pop("anahtar", None) or str(uuid.uuid4())
        for deneme in range(4):
            r = self.s.request(yontem, TABAN + yol, headers=basliklar, timeout=60, **kw)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 ** deneme * 3)
                continue
            if r.status_code >= 400:
                raise RuntimeError(f"Zernio {yontem} {yol} -> {r.status_code}: {r.text[:300]}")
            veri = r.json() if r.content else {}
            if r.status_code == 202 and veri.get("jobId"):
                return self.is_bekle(veri["jobId"])
            return veri
        raise RuntimeError(f"Zernio {yol} tekrar denemeye rağmen başarısız")

    def is_bekle(self, is_id, sure=300):
        bitis = time.time() + sure
        while time.time() < bitis:
            j = self._istek("GET", f"/jobs/{is_id}")
            durum = j.get("status")
            if durum in ("succeeded", "completed"):
                return j.get("result", j)
            if durum in ("failed", "error"):
                raise RuntimeError(f"Zernio işi başarısız: {j}")
            time.sleep(5)
        raise RuntimeError("Zernio işi zaman aşımına uğradı")

    # ---- hesaplar
    def hesaplar(self):
        return self._istek("GET", "/accounts")

    # ---- medya
    def yukle(self, yol, tur="video/mp4"):
        """Dosyayı Zernio deposuna yükler, herkese açık url döndürür."""
        yol = Path(yol)
        y = self._istek("POST", "/media/uploads", True, json={"filename": yol.name, "contentType": tur})
        requests.put(y["uploadUrl"], data=yol.read_bytes(), headers={"Content-Type": tur}, timeout=600).raise_for_status()
        for _ in range(12):
            try:
                tamam = self._istek("POST", f"/media/uploads/{y['id']}/complete")
                return tamam.get("url") or y["url"]
            except RuntimeError as e:
                if "404" not in str(e):
                    raise
                time.sleep(5)
        return y["url"]

    # ---- paylaşım
    def planla(self, metin, video_url, zaman_iso, hesaplar, anahtar=None, youtube=None,
               ilk_yorum=None, kapak_url=None):
        """hesaplar: {"youtube": id, "tiktok": id, "instagram": id} (boş olanlar atlanır).
        youtube: {"baslik", "kategori", "etiketler"}. ilk_yorum: yayın anında yazılacak ilk yorum.
        Alan adları Zernio API v2 tanımından (openapi-v2.yaml, 15 Aralık 2026)."""
        platformlar = []
        for p, hid in hesaplar.items():
            if not hid:
                continue
            giris = {"platform": p, "accountId": hid}
            secenek = {}
            if p == "youtube":
                yt = youtube or {}
                secenek = {"title": (yt.get("baslik") or metin.splitlines()[0])[:100],
                           "visibility": "public",
                           "categoryId": str(yt.get("kategori", "20")),
                           "madeForKids": False}
                if yt.get("etiketler"):
                    secenek["tags"] = yt["etiketler"]
            if kapak_url and p in ("youtube", "instagram"):
                secenek["thumbnailUrl"] = kapak_url
            if ilk_yorum and p in ("youtube", "instagram"):
                secenek["firstComment"] = ilk_yorum
            if secenek:
                giris["platformOptions"] = secenek
            platformlar.append(giris)
        govde = {"content": metin, "mediaItems": [{"type": "video", "url": video_url}],
                 "platforms": platformlar, "scheduledFor": zaman_iso, "timezone": "Europe/Istanbul"}
        return self._istek("POST", "/posts", True, json=govde, anahtar=anahtar)

    def hikaye(self, gorsel_url, zaman_iso, hesap_id, anahtar=None):
        """Instagram story'si, ayrı bir gönderi olarak (asıl bölümü etkilemesin diye)."""
        govde = {"mediaItems": [{"type": "image", "url": gorsel_url}],
                 "platforms": [{"platform": "instagram", "accountId": hesap_id,
                                "platformOptions": {"contentType": "story"}}],
                 "scheduledFor": zaman_iso, "timezone": "Europe/Istanbul"}
        return self._istek("POST", "/posts", True, json=govde, anahtar=anahtar)

    # ---- istatistik (Zernio v1 uçları; v2'de karşılığı yok)
    def v1(self, yol, **params):
        taban = TABAN.rsplit("/v2", 1)[0] + "/v1"
        for deneme in range(4):
            r = self.s.get(taban + yol, params=params, timeout=60)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 ** deneme * 3)
                continue
            if r.status_code == 202:
                return {}
            if r.status_code >= 400:
                raise RuntimeError(f"Zernio GET /v1{yol} -> {r.status_code}: {r.text[:300]}")
            return r.json() if r.content else {}
        raise RuntimeError(f"Zernio /v1{yol} tekrar denemeye rağmen başarısız")

    def gonderi_istatistik(self, gonderi_id):
        """Platform başına beğeni, yorum, paylaşım, kaydetme, izlenme."""
        return self.v1("/analytics", postId=gonderi_id)

    def takipciler(self, hesap_idler):
        """{hesap_id: takipçi sayısı}."""
        v = self.v1("/accounts/follower-stats", accountIds=",".join(hesap_idler))
        return {a["_id"]: int(a.get("currentFollowers") or 0) for a in v.get("accounts", [])}

    def gonderi(self, gonderi_id):
        return self._istek("GET", f"/posts/{gonderi_id}")

    # ---- yorumlar
    def yorumlar(self, gonderi_id, hesap_id):
        """Bir gönderinin bütün yorumları (sayfa sayfa)."""
        sonuc, imlec = [], None
        while True:
            params = {"postId": gonderi_id, "accountId": hesap_id, "limit": 100}
            if imlec:
                params["cursor"] = imlec
            try:
                v = self._istek("GET", "/comments", params=params)
            except RuntimeError as e:
                # Gönderi henüz yayına girmediyse ya da platform hâlâ işliyorsa yorum yok sayılır, hata değil
                if "no platform post ID" in str(e) or "status: scheduled" in str(e) or "status: publishing" in str(e):
                    print(f"Zernio: {gonderi_id} henüz yayında değil, yorum okunmadı.", flush=True)
                    return sonuc
                raise
            sonuc += v.get("data") or v.get("comments") or []
            sayfa = v.get("pagination") or {}
            if not sayfa.get("hasMore"):
                return sonuc
            imlec = sayfa.get("nextCursor")

    def cevapla(self, yorum_id, metin):
        return self._istek("POST", f"/comments/{requests.utils.quote(yorum_id, safe='')}/replies", True,
                           json={"text": metin})

    def begen(self, yorum_id):
        return self._istek("PATCH", f"/comments/{requests.utils.quote(yorum_id, safe='')}", json={"liked": True})

    def yorum_yaz(self, gonderi_id, hesap_id, metin, sabitle=False):
        y = self._istek("POST", "/comments", True, json={"postId": gonderi_id, "accountId": hesap_id, "text": metin})
        if sabitle and y.get("id"):
            try:
                self._istek("PATCH", f"/comments/{requests.utils.quote(y['id'], safe='')}", json={"pinned": True})
            except RuntimeError:
                pass
        return y


def yorum_sadele(ham, platform):
    """Zernio v2 yorumunu ortak biçime çevirir (Comment şeması: id, message, createdTime, from, replies)."""
    yazar = ham.get("from") or ham.get("author") or {}
    sahip = bool(isinstance(yazar, dict) and yazar.get("isOwner"))
    if isinstance(yazar, dict):
        yazar = yazar.get("username") or yazar.get("name") or yazar.get("id")
    cevaplar = ham.get("replies") or []
    return {"platform": platform, "id": ham.get("id"), "yazar": yazar or ham.get("username"),
            "metin": ham.get("message") or ham.get("text") or ham.get("content") or "",
            "zaman": ham.get("createdTime") or ham.get("createdAt") or "",
            "sahip": sahip,
            "begeni": ham.get("likeCount") or ham.get("likesCount") or 0,
            "begenildi": bool(ham.get("liked") or ham.get("likedByMe")),
            "cevaplandi": any(isinstance(c.get("from"), dict) and c["from"].get("isOwner") for c in cevaplar)}


def yorum_ve_cevaplari(ham, platform):
    """Yorumu ve altına başkalarının yazdığı cevapları ayrı yorumlar olarak verir.
    Bot'un cevabının altına yazılan isim ("@yorumistan_ Ayhan?") da böylece okunur."""
    ana = yorum_sadele(ham, platform)
    liste = [ana]
    on_ek = ana["id"].rsplit(":", 1)[0] + ":" if ana.get("id") and ":" in ana["id"] else ""
    for c in ham.get("replies") or []:
        y = yorum_sadele(c, platform)
        if y["sahip"] or not y.get("id"):
            continue
        if on_ek and ":" not in y["id"]:
            y["id"] = on_ek + y["id"]
        y["metin"] = re.sub(r"^(@[\w.]+\s*)+", "", y["metin"]).strip()   # "@yorumistan_ Ayhan?" -> "Ayhan?"
        y["cevaplandi"] = False
        liste.append(y)
    return liste
