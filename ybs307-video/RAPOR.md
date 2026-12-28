# YBS 307 ders videoları: rapor

İstek 11 parçaydı. Sonradan iki videoya indirildi: kod çıktısı soruları ayrı, konu anlatımı ayrı.

| Video | İçerik | Süre |
|---|---|---|
| `01_kod_ciktilari` | Bölüm 4, Soru 1-139 | <!--01_kod_ciktilari-->86 dk 54 sn<!--/--> |
| `02_konu_anlatimi` | Bölüm 1 (1.1-1.6), Bölüm 2, Bölüm 3 (Uygulama 1-23) | <!--02_konu_anlatimi-->59 dk 13 sn<!--/--> |

Süreler, video Mac'te üretilince gerçek değerle kendiliğinden değişir. Her videonun yanında `.srt` altyazı ve `_bolumler.txt` (hangi soru ya da başlık kaçıncı dakikada) vardır.

## Kapsam

- 139 sorunun ve 23 uygulamanın hepsi var, atlanan yok.
- PDF s. 2-28'deki her başlık, madde, tablo, kod ve şema 2. videoda. Betik atlanan madde bulursa üretimi durdurur.
- Bölüm 4'e yönlendirilen kodlar 2. videoda tekrar anlatılmadı, "birinci videoda Soru X" dendi.

## Denetimler

- Çalıştırılabilen 157 kodun hepsi Java 21'de `sorular.json` ile aynı sonucu verdi (134 soru, 23 uygulama). Kalan 5 soru yorum sorusu.
- Değişken tablosundaki değerler kod satır satır çalıştırılarak alındı.
- Ekrandaki kod, çıktı ve derleyici mesajı `sorular.json` ile karşılaştırılıyor, fark varsa üretim duruyor.
- 6 turdan uzun döngülerde ilk 3 tur ve son tur anlatıldı. Sonucu değiştiren ara turlar ayrıca söylendi.

## Elle verilen değerler

- **Soru 66:** Döngü tek satırda olduğu için izleyici turları ayıramadı. Ara toplamlar (20, 22, 52, 97, 122) aynı döngü ayrı çalıştırılarak alındı.
- **Soru 75:** `x`'in 10, 20 ve 30 olduğu anlar izde görünmüyor, elle yazıldı.

## Notta şüpheli bulunan yerler (düzeltilmedi)

- **PDF s. 3:** `Data_type variable_name1 = value1, variable_name1 = value1` satırında aynı ad iki kez yazılmış. İkincisi `variable_name2` olmalı gibi duruyor.
- **PDF s. 5:** "Örnek: x = a + b +c" yazıyor, altındaki şekilde ise `x = a + b * c` var.
- **PDF s. 8:** "(if-elif)" Python yazımı. Java'da `else if` yazılır, videoda söylendi.
- **PDF s. 14:** "Dizinin is 'S'" ifadesi "Dizinin ismi S" olmalı, öyle okundu.
- **PDF s. 18:** UML'de alanlar `kenear1`, `kenear2` diye yazılmış.
- **PDF s. 25:** `try (...)` zaten kapattığı hâlde kodda ayrıca `con.close()` var. Hata vermez, gereksizdir.
- **PDF s. 26:** `selectSearch` bağlantıyı ve sorguyu hiç kapatmıyor. Slayttaki "iş bitince kapatılmalıdır" maddesiyle çelişiyor.
- Bölüm 2'deki 11 slayt hatası ve 3 site hatası 2. videoda ayrıca anlatıldı.

## Okunuş

İngilizce kelimelerin okunuşu `okunus.json` dosyasında. Yanlış okunan kelimeyi orada düzeltip aynı komutu çalıştırınca yalnızca o cümleler yeniden seslendirilir.
