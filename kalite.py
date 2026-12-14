"""Otomatik kalite kontrolü: bozuk video yayına çıkmasın."""
import json
import subprocess

import numpy as np


def kontrol(yol, en_az_sn=8, en_cok_sn=60):
    """Sorun listesi döndürür; boş liste = yayına uygun."""
    sorunlar = []
    try:
        bilgi = json.loads(subprocess.run(
            ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(yol)],
            capture_output=True, text=True, check=True).stdout)
    except Exception as e:  # noqa: BLE001
        return [f"ffprobe okuyamadı: {e}"]
    video = [s for s in bilgi["streams"] if s["codec_type"] == "video"]
    ses = [s for s in bilgi["streams"] if s["codec_type"] == "audio"]
    sure = float(bilgi["format"].get("duration", 0))
    if not video:
        sorunlar.append("video akışı yok")
    elif (video[0]["width"], video[0]["height"]) != (1080, 1920):
        sorunlar.append(f"boyut yanlış: {video[0]['width']}x{video[0]['height']}")
    if not ses:
        sorunlar.append("ses yok")
    if not (en_az_sn <= sure <= en_cok_sn):
        sorunlar.append(f"süre uygun değil: {sure:.1f} sn")
    if int(bilgi["format"].get("size", 0)) < 300_000:
        sorunlar.append("dosya çok küçük")
    # birkaç kareyi aç: tamamen siyah ya da tek renk olmasın
    for sn in (sure * 0.3, sure * 0.6, sure * 0.9):
        ham = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{sn:.2f}", "-i", str(yol), "-frames:v", "1",
                              "-s", "108x192", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
        if len(ham) < 108 * 192:
            sorunlar.append(f"{sn:.0f}. saniyede kare okunamadı")
            continue
        kare = np.frombuffer(ham[:108 * 192], np.uint8)
        if kare.mean() < 12 or kare.std() < 6:
            sorunlar.append(f"{sn:.0f}. saniyede kare boş görünüyor")
    return sorunlar
