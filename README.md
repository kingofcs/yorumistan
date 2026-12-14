# Yorumistan

Yorumla büyüyen şehir oyunu. Boş bir vadide tek bir insanla başlar; izleyicilerin yorumlarıyla kamp, köy, kasaba, şehir ve ülke olur. İçerik Türkçe; **YouTube Shorts** (yorumistann) ve **Instagram Reels**'te (yorumistan_) aynı saatte yayınlanır. Paylaşımı **Zernio** yapar; iki hesap da aynı Zernio hesabında ve kimlikleri `ayarlar.json`'a yazılı. TikTok hazır ama kapalı.

Program senin GitHub deponda her saat kendi kendine çalışır. Senin işin sadece aşağıdaki bir kerelik kurulum.

## Program her saat ne yapar

1. Planlanmış bölümün yayın saati geldiyse onu "aktif bölüm" yapar.
2. Aktif bölümün YouTube ve Instagram yorumlarını Zernio üzerinden okur; iki platformun yorumları birlikte sayılır.
3. Fikirleri gruplar. Bölüm açık bir soruyla biter ("Sence Kerem şimdi ne yapmalı?"). Her kartın arkasında 2-3 gizli yol var. Yorumlar bu yollara kartlardaki anahtar kelimelerle, `ANTHROPIC_API_KEY` eklenirse Claude'la eşleştirilir. Konu dışı, küfürlü ve reklam yorumları sayılmaz. Kişi başı tek fikir sayılır, son yazdığı geçerlidir. İsim sorularında yazılan isimler sayılır.
4. Yeni yorumlara kısa bir Türkçe cevap yazar ("Fikrin sayıldı: ateş yaksın"), saatte en fazla 25 tane.
5. Yayından 10 dakika sonra soruyu yorum olarak yazar ve sabitlemeyi dener.
6. Eşik dolunca (fikir yazan kişi sayısı) en çok söylenen yolu uygular. Yeni bölümü "Siz bunları dediniz" kartıyla açar, çizer, anlatıcı sesiyle seslendirir, kalite kontrolünden geçirir ve bir sonraki yayın saatine iki platforma planlar. Instagram'a aynı saatte "yeni bölüm yayında" story'si de gider.
7. Eşik 48 saatte dolmazsa 12 saniyelik bir hatırlatma videosu atar. 96 saatte hâlâ dolmazsa önde olan fikir kazanır (hiç fikir yoksa zar atılır) ve sonraki eşik %30 düşer.
8. **Pazar günleri** haftanın bölümlerini tek uzun videoda birleştirir ve saat 17:00'ye planlar. Video bölüm başlıklı ve zaman damgalıdır. Uzun video izlenme saati kazandırır, Shorts'tan daha çok reklam geliri getirir. En az 5 bölüm ve 3 dakikadan uzun olmalıdır, yoksa bölümler gelecek haftaya kalır.
9. Durumu `veri/durum.json` dosyasına kaydeder. Hata olursa GitHub sana e-posta atar, hata `veri/hatalar.log` dosyasına da yazılır.

İlk bölümün eşiği 10 kişidir, sonra izleyici sayısına göre yavaş yavaş büyür (`ayarlar.json > esikler`).

Yayın saatleri (Türkiye saati): pazartesi–perşembe 13:00 ve 20:30, cuma 13:00 ve 21:00, cumartesi 12:00 ve 21:30, pazar 12:00 ve 20:30. Günde en fazla 2 bölüm çıkar.

## Anahtarlar

GitHub'da Settings › Secrets and variables › Actions › **Secrets** bölümüne eklenir. Kimseye gönderme.

| Ad | Gerekli mi | Nereden |
|---|---|---|
| `ZERNIO_API_KEY` | **Evet** | Zernio paneli › API Keys. YouTube kanalının bağlı olduğu hesabın anahtarı. |
| `ELEVENLABS_API_KEY` | İsteğe bağlı | elevenlabs.io › profil › API Keys. Yoksa videolar sesiz, altyazılı çıkar. |
| `ANTHROPIC_API_KEY` | İsteğe bağlı | console.anthropic.com › API Keys (ücretli). Yoksa yorumlar kelimeyle sayılır. |

## Bir kerelik kurulum

Adım adım anlatım ayrı rehberde (Yorumistan GitHub kurulum rehberi). Kısaca:

1. Özel (private) bir `yorumistan` deposu aç.
2. Variables'a `YORUMISTAN_DURDUR = 1` ekle (kurulum bitene kadar oyun duraklı kalır).
3. Settings › Actions › General › Workflow permissions: **Read and write**.
4. Bu klasörün **içindekileri** depoya yükle (`.github` klasörü dahil).
5. `ZERNIO_API_KEY` secret'ını ekle (isteğe bağlı olarak `ELEVENLABS_API_KEY` da).
6. Actions › **Yorumistan kontrol** › Run workflow. Anahtarı sınar; hesap kimlikleri zaten `ayarlar.json`'da yazılı.
7. `YORUMISTAN_DURDUR`'u `0` yap. Oyun başlar.

## Durdurmak

`YORUMISTAN_DURDUR` değişkenini `1` yap. Ya da Actions › Yorumistan saatlik › ··· › Disable workflow. Tekrar açınca kaldığı yerden devam eder.

## Başka platform açmak

`ayarlar.json > platformlar` içinde `tiktok` için `"acik": true` yap. Hesabı aynı Zernio anahtarına bağla ve "Yorumistan kontrol"ün yazdığı kimliği oraya yaz. Bütün açık platformlardaki yorumlar birlikte sayılır.

## Yapay zekâ (isteğe bağlı)

- `ANTHROPIC_API_KEY` yoksa yorumlar `veri/kartlar.json`'daki anahtar kelimelerle sayılır. Başlangıç için yeterli.
- Anahtar eklenirse yorumları Claude okur ve dolaylı yazılmış fikirleri de doğru gruba koyar. Ayda en çok 15 $ harcar (`ayarlar.json > yapay_zeka`).
- Denemek için: `python kod/fikir_deneme.py`.

## Ses

Anlatıcı ElevenLabs'teki Kaan sesi. Bölüm başına yaklaşık 230–280 harf harcar, ayda en çok 15.000 harf. Hesapta 5.000 krediden az kalırsa seslendirmez (`ayarlar.json > seslendirme`). Sınır dolarsa ya da anahtar yoksa bölüm altyazıyla çıkar.

## Maliyet

- GitHub Actions: özel depoda ayda 2.000 dakika ücretsiz. Günde 2 bölümle ayda yaklaşık 1.300 dakika gider. Pazar derlemesi bunun üstüne 5–10 dakika ekler.
- Zernio: mevcut planın.
- ElevenLabs: mevcut paketin içinden.
- Anthropic: kullanmazsan 0 $.

## Bilmen gerekenler

- **Zernio v2 alan adları** Zernio'nun belgelerinden alındı, canlıda henüz denenmedi. İlk çalışmada bir alan farklı çıkarsa program durur ve GitHub e-posta atar. Hatayı bir Claude sohbetine yapıştır, düzeltilir.
- **Instagram'da** hesap kendi videosuna yorum yazamaz; soru orada açıklamada durur.
- **Derleme** sadece YouTube'a gider; bölüm videolarını Zernio'ya yüklenirken alınan adresten indirir. Adres süresi dolmuşsa o bölüm atlanır.
- **Kart havuzu:** `veri/kartlar.json` şu an Aşama 1'in ilk 10 sorusunu içeriyor. Havuz bitmeden yeni sorular eklenmeli.

## Dosyalar

| Dosya | Ne işe yarar |
|---|---|
| `kod/calistir.py` | Saatlik akış |
| `kod/derleme.py` | Pazar günü haftalık uzun video |
| `kod/motor.py` | Durum, soru seçimi, kazananı uygulama, eşik, yayın saati |
| `kod/oylar.py` | Yorum süzme, kişi başı tek fikir, kelime eşleştirmesi |
| `kod/fikirler.py` | Yorumları Claude ile gruplama (anahtar varsa) |
| `kod/fikir_deneme.py` | Gruplamayı örnek yorumlarla dener |
| `kod/sehir.py` | Vadi, yazılar, müzik ve video çizimi |
| `kod/karakterler.py` | Karakter çizimleri ve karakter kartı |
| `kod/seslendirme.py` | Anlatıcı sesi (ElevenLabs) ve kredi sınırları |
| `kod/kalite.py` | Bozuk videoyu yayından önce yakalar |
| `kod/zernio.py` | YouTube, TikTok ve Instagram (Zernio API v2) |
| `veri/durum.json` | Oyunun bütün hâli |
| `veri/kartlar.json` | Soru havuzu |
| `veri/karakterler.json` | Karakterler ve anlatıcı sesi |
| `ayarlar.json` | Yayın saatleri, eşikler, platformlar, derleme, ses ve yapay zekâ ayarları |
| `ornek/` | Örnek bölüm videoları, kapaklar, karakter kartı |
| `kanal/` | Kanal profil resmi ve banner seçenekleri |

Bilgisayarda denemek için: `pip install -r requirements.txt`, sonra `python kod/calistir.py` (deneme modu, hiçbir şey paylaşmaz). ffmpeg kurulu olmalı.
