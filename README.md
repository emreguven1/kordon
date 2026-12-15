# kordon

Küçük bir veri ekibi için izleme paneli. Veri akışları, kalite kontrolleri, yedekler, sunucular ve siteler tek ekranda; alarmlar Telegram'a düşer.

*In English: Kordon is a monitoring panel for a small data team. It keeps scheduled pipelines, data-quality checks, backups, servers and websites on one screen and sends alerts to Telegram. The server side is plain Python with no third-party packages, no database and no build step. The interface is in Turkish; `python demo.py` runs it with invented data.*

![Genel bakış](docs/genel.png)

İşimiz veri. Her gün onlarca kaynaktan veri çeken, temizleyen, eşleştiren ve dışarı açan zamanlanmış işler çalışıyor, çoğu da gece. Asıl dert bir işin çökmesi değil; "başarılı" bitip eksik ya da yanlış veri bırakması. Kordon iki soruyu yan yana soruyor: iş çalıştı mı, ürettiği veri doğru mu?

## Ne izliyor

- Veri akışları: her zamanlayıcının son başarısı, sıradaki çalışması, çıkış kodu. Bir iş önemli, yedek ya da bilinen hata olarak işaretlenebilir. "Çıkış 3 = kaynak henüz hazır değil, sonra dene" gibi bekleme kodları hata sayılmaz, yalnız çok uzarsa uyarır.
- Veri kalitesi: kontroller verinin yanında çalışır, panele yalnız sonuç gelir. Ham katmanla ambarın 41 günlük eşleşme takvimi, satır sayısı, tazelik, şema değişikliği, boş alan, yinelenen kayıt... Her kontrol onu üreten işe bağlı, sorun çıkınca hangi işe bakılacağı belli.
- Yedekler: ayrı bir sekmede. Geri yükleme ayrıca denenmeli, panel bunu da söylüyor.
- Diskler: saatlik boş alan ve dolma tahmini. Her saat bir gün önceki aynı saatle kıyaslandığı için gece dolup sabah boşalan geçici dosyalar eğilim gibi görünmüyor.
- Sunucular, konteynerler, siteler ve repolar: yük, bellek, hatalı systemd birimleri, duran ya da sağlıksız Docker konteynerleri, Uptime Kuma ölçümleri, sertifika süresi, GitHub'da son push, açık PR ve CI sonucu.

## Alarmlar

Üç seviye var. Kritik hemen gider ve düzelene kadar altı saatte bir tekrarlanır. Önemli, gece 23.00 ile 08.00 arasında açılırsa sabahı bekler. Bilgi hiç mesaj atmaz, panelde durur. Her sabah 09.00'da kısa bir özet gelir.

Gürültünün çoğu kendiliğinden düzelen şeylerden çıkıyor: yeniden deneyen bir iş, yedek sırasında kısa süre dolan disk, bir kez zaman aşımına düşen kaynak. Bu yüzden bir koşul birkaç dakika sürmeden alarma dönmüyor. İş hâlâ çalışıyorsa ya da sunucu rapor göndermiyorsa açık alarm "düzeldi" sayılmıyor. Her açılış ve kapanış kayda geçiyor; "Ne değişti" ekranı ve indirilebilen haftalık rapor buradan çıkıyor.

## Ekran

Solda beş bölüm var, her birinin içinde sekmeler: genel bakış, alarmlar, veri, siteler, teknik. Bölüm adının yanındaki sayı nereye bakılacağını söylüyor; kırmızı sorun, sarı dikkat, gri bilgi. Telefonda menü alta iniyor.

Genel bakıştaki çizim bir ip dizisi. Her alan bir ip, her kayıt bir düğüm, düğümün rengi de durumu. Kalite ipinin ortasındaki kırmızı düğüm odanın öbür ucundan görünüyor.

![Veri kalitesi](docs/kalite.png)

![Telefon](docs/mobil.png)

## Denemek için

```
python demo.py
```

Ardından http://127.0.0.1:8080 adresini açın (Python 3.11 ve üstü). Demo üç sunuculu uydurma bir veri ekibi kuruyor: kaynaklardan veri çeken bir toplama sunucusu, bir ambar, bir haftalık alarm geçmişi ve kalite takvimi. Kurallar gerçek, ağa çıkılmıyor.

## Kurulum

- `app.py`: toplayıcı, kurallar, Telegram gönderimi, panel ve API
- `rapor.py`: her sunucuda cron ile beş dakikada bir çalışan ajan; raporu sunucuya özel jetonla yollar
- `seyir.py`: alarm geçmişi, 24 saatlik ölçümler, disk tahmini
- `kalite.py`: kalite sonuçlarını doğrular ve özetler
- `kurallar.ornek.json`: önemli işler, yedekler, eşikler, sessiz saatler; her turda yeniden okunur
- `compose.ornek.yml`: salt okunur, yetkisiz, root olmayan konteyner
- `repo_sync.py`: isteğe bağlı, GitHub özetini yerel `gh` üzerinden alır

Portu yalnız özel ağ adresine (VPN, tailnet) bağlayın; panelde oturum açma yok. Panel ve API salt okunur, tek yazma ucu kimlik doğrulamalı rapor ucu. Ajan yalnız sayı ve birim adı gönderir, dosya içeriği ya da log göndermez. Sayfa sıkı bir CSP ile çalışır; satır içi kod ve dışarıdan yazı tipi yok. `/api/metin/<komut>` bir sohbet botu için hazır metin döndürür, bot bu depoda değil.

## Test

```
python -m unittest
python demo.py & python ui_smoke.py
```

`ui_smoke.py` Playwright ile 15 sekmeyi dört ekran genişliğinde açar, rehber turunu gezer, arama yapar, haftalık raporu indirir ve bağlantı kopmasını dener.

## Lisans

Kaynak okunmak için açık. Kullanım lisansı verilmemiştir, tüm hakları saklıdır.
