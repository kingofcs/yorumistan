"""Zernio API v2 istemcisi (YouTube, TikTok ve Instagram).
Yollar Zernio'nun v1->v2 geçiş belgesinden alındı (13 Aralık 2026). İlk canlı denemede
`python kod/calistir.py --kontrol` bunları okuma işlemleriyle sınar."""
import os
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
    def planla(self, metin, video_url, zaman_iso, hesaplar, story_url=None, anahtar=None, youtube=None):
        """hesaplar: {"youtube": id, "tiktok": id, "instagram": id} (boş olanlar atlanır).
        youtube: {"baslik", "kategori", "etiketler", "kapak_url"}. Instagram'a story de aynı saatte eklenir."""
        platformlar = []
        for p, hid in hesaplar.items():
            if not hid:
                continue
            giris = {"platform": p, "accountId": hid}
            if p == "youtube":
                yt = youtube or {}
                giris["platformSpecificData"] = {"title": (yt.get("baslik") or metin.splitlines()[0])[:100],
                                                 "visibility": "public",
                                                 "categoryId": str(yt.get("kategori", "20")),
                                                 "madeForKids": False}
            platformlar.append(giris)
        if story_url and hesaplar.get("instagram"):
            platformlar.append({"platform": "instagram", "accountId": hesaplar["instagram"],
                                "customMedia": [{"type": "image", "url": story_url}],
                                "platformSpecificData": {"contentType": "story"}})
        medya = {"type": "video", "url": video_url}
        if youtube and youtube.get("kapak_url"):
            medya["thumbnail"] = youtube["kapak_url"]
        govde = {"content": metin, "mediaItems": [medya],
                 "platforms": platformlar, "scheduledFor": zaman_iso, "timezone": "Europe/Istanbul"}
        if youtube and youtube.get("etiketler"):
            govde["tags"] = youtube["etiketler"]
        return self._istek("POST", "/posts", True, json=govde, anahtar=anahtar)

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
            v = self._istek("GET", "/comments", params=params)
            sonuc += v.get("data") or v.get("comments") or []
            sayfa = v.get("pagination") or {}
            if not sayfa.get("hasMore"):
                return sonuc
            imlec = sayfa.get("nextCursor")

    def cevapla(self, yorum_id, metin):
        return self._istek("POST", f"/comments/{requests.utils.quote(yorum_id, safe='')}/replies", True,
                           json={"message": metin})

    def begen(self, yorum_id):
        return self._istek("PATCH", f"/comments/{requests.utils.quote(yorum_id, safe='')}", json={"liked": True})

    def yorum_yaz(self, gonderi_id, hesap_id, metin, sabitle=False):
        y = self._istek("POST", "/comments", True, json={"postId": gonderi_id, "accountId": hesap_id, "message": metin})
        if sabitle and y.get("id"):
            try:
                self._istek("PATCH", f"/comments/{requests.utils.quote(y['id'], safe='')}", json={"pinned": True})
            except RuntimeError:
                pass
        return y


def yorum_sadele(ham, platform):
    """Zernio yorumunu ortak biçime çevirir."""
    yazar = ham.get("author") or ham.get("from") or {}
    if isinstance(yazar, dict):
        yazar = yazar.get("username") or yazar.get("name") or yazar.get("id")
    return {"platform": platform, "id": ham.get("id"), "yazar": yazar or ham.get("username"),
            "metin": ham.get("text") or ham.get("message") or ham.get("content") or "",
            "zaman": ham.get("createdAt") or ham.get("timestamp") or "",
            "begenildi": bool(ham.get("liked") or ham.get("likedByMe")),
            "cevaplandi": bool(ham.get("repliedByMe") or ham.get("hasOwnerReply"))}
