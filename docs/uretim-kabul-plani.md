# Üretim pilotu için kabul planı

Bu belge [üretim pilotu](proje-analizi.md) için önerilen 20 Türkçe soruyu ve sentetik verilerden hesaplanan referans sonuçları içerir. Uygulama geliştirme tamamlandığında bu sonuçlar grafik ve yorum doğruluğunu değerlendirmek için kullanılacaktır.

## Örnek veri

Her kayıt bir hattın belirli tarihteki tek vardiya kaydıdır. Süreler aynı hat içinde çakışmıyor. `adet` üretilen parça sayısı, `saat` fiilî çalışma süresidir. Sıfır süreli kayıtta üretim de sıfır. İki ayda toplam üretim aynı, toplam çalışma süresi farklı seçildi.

```csv
tarih,hat,vardiya,adet,saat
2026-01-05,A,Gündüz,100,1
2026-01-20,A,Gece,180,3
2026-01-05,B,Gündüz,90,2
2026-01-20,B,Gece,150,2
2026-01-05,C,Gündüz,0,0
2026-02-05,A,Gündüz,120,1
2026-02-20,A,Gece,200,3
2026-02-05,B,Gündüz,80,2
2026-02-20,B,Gece,120,2
2026-02-05,C,Gündüz,0,2
```

| Dönem | A hattı | B hattı | C hattı | Tüm hatlar |
|---|---|---|---|---|
| Ocak | 280 / 4 = 70 | 240 / 4 = 60 | 0 / 0 hesaplanamaz | 520 / 8 = 65 |
| Şubat | 320 / 4 = 80 | 200 / 4 = 50 | 0 / 2 = 0 | 520 / 10 = 52 |
| İki ay | 600 / 8 = 75 | 440 / 8 = 55 | 0 / 2 = 0 | 1.040 / 18 ≈ 57,78 |

“Tüm hatlar” için birim parça/hat-saat olarak tanımlandı. Aynı anda çalışan hatların süreleri toplanıyor. Takvimde geçen bir saat başına fabrika üretimi ayrı bir iş sorusudur.

## Sorular

Tarihler 2026 yılına ait. Her soruda yeni bir oturum veya temiz filtre durumu kullanılmalı. Yorum sütunu beklenen anlamı verir. Aynı anlamı koruyan başka Türkçe cümleler kabul edilebilir. Belirli bir grafik istenmişse türü de kontrol edilir.

| No | Kullanıcı sorusu | Beklenen işlem ve grafik değerleri | Yorumda aranacak bulgu |
|---|---|---|---|
| 01 | Ocakta hatların saatlik üretimini karşılaştır. | Ocak, hat bazında toplam adet / toplam saat, çubuk. A 70, B 60, C tanımsız | A, B’den 10 parça/saat yüksek. C için süre sıfır. |
| 02 | İlk ay hangi hat çalıştığı saat başına en fazla parçayı çıkardı? Tüm hatları sırala. | Verideki ilk ay, aynı oran, azalan sıra. A 70, B 60. C sıralanamaz | A ilk sırada. C için hız hesaplanamıyor. |
| 03 | Ocakta A hattının kayıt bazındaki saatlik hızlarını ve bunların basit ortalamasını göster. | A ve Ocak, satır bazında adet / saat. Tarih sırasıyla 100 ve 60, ortalama referans çizgisi 80 | Kayıt hızlarının aritmetik ortalaması 80 parça/saat. |
| 04 | Şubat ayında her hat saatte kaç parça üretti? | Şubat, hat bazında toplamların oranı. A 80, B 50, C 0 | C iki saat çalışmış ve üretim sıfır. |
| 05 | Tüm dönem boyunca hatların toplam üretimini çubuk grafikle göster. | Hat bazında adet toplamı. A 600, B 440, C 0 | A, B’den 160 parça fazla. |
| 06 | Ocak ve şubatın toplam parça sayılarını karşılaştır. | Aylık adet toplamı. Ocak 520, şubat 520 | Miktar değişmedi. |
| 07 | Aylık toplam çalışma saatlerini göster. | Ay bazında saat toplamı. Ocak 8, şubat 10 | Toplam süre 2 hat-saat arttı. |
| 08 | Ay bazında tüm üretimi toplam hat saatine bölüp çizgi grafikle göster. | Ay bazında toplamların oranı, çizgi. Ocak 65, şubat 52 | Hat-saat başına üretim 13 parça azaldı. |
| 09 | A hattının saatlik üretimi ocaktan şubata yüzde kaç değişti? İki ayı da çiz. | A filtresi, aylık oranlar 70 ve 80. Değişim 10 / 70 | Yaklaşık %14,29 artış. |
| 10 | B hattının saatlik üretimini iki ay için göster, değişim oranını yaz. | B filtresi, aylık oranlar 60 ve 50. Değişim −10 / 60 | Yaklaşık %16,67 azalış. |
| 11 | Ocakta hat başına üretilen toplam parça sayısını göster. | Ocak, hat bazında adet toplamı. A 280, B 240, C 0 | A, B’den 40 parça fazla. |
| 12 | Şubat ayındaki toplam üretimi vardiya bazında kıyasla. | Şubat, vardiya bazında adet toplamı. Gündüz 200, gece 320 | Gece 120 parça fazla. |
| 13 | İki ayda gece vardiyasında A ve B hatları toplam kaç parça üretti? Hatları ayrı göster. | Gece ve A/B filtresi, hat bazında toplam. A 380, B 270 | Gece üretiminde A, B’den 110 parça fazla. |
| 14 | Ocakta A ve B’nin üretimini vardiyalara ayırıp yan yana çubuklarla göster. | Ocak, hat ve vardiya, adet toplamı. A gündüz 100, gece 180. B gündüz 90, gece 150 | İki hatta da gece miktarı daha fazla. |
| 15 | 20 Ocak ile 5 Şubat dahil hat bazında toplam kaç parça üretildi? | İki sınır dahil tarih filtresi. A 300, B 230, C 0 | Aralık toplamı 530 parça. |
| 16 | A hattının günlük toplam üretimini tarih sırasıyla çizgi grafikle göster. | A, gün bazında adet toplamı. 5 Ocak 100, 20 Ocak 180, 5 Şubat 120, 20 Şubat 200 | En yüksek kayıt 20 Şubat günü 200 parça. Aradaki günler bilinmiyor. |
| 17 | İki ayın tamamında her hattın saat başına üretimini kıyasla. | Hat bazında toplamların oranı. A 75, B 55, C 0 | A, B’den 20 parça/saat fazla. |
| 18 | Vardiya bazında iki aylık toplam üretimi ve toplam içindeki paylarını göster. | Vardiya adet toplamı / 1.040. Gündüz 390 ve %37,5, gece 650 ve %62,5 | Gece payı 25 yüzde puan yüksek. |
| 19 | Şubatta üretim adedine göre ilk iki hattı büyükten küçüğe göster. | Şubat, hat bazında toplam, azalan sıra, ilk iki. A 320, B 200 | A 320 parçayla birinci. |
| 20 | C hattının ocak ve şubat aylarındaki saatlik üretimini yan yana göster. | C, aylık toplamların oranı. Ocak hesaplanamaz, şubat 0. Ocak için uyarı ve boş değer | Ocakta süre sıfır. Şubatta üretim sıfır. İki ay arasında yüzde değişim hesaplanamaz. |

## Puanlama ve hata analizi

1. Veriyi, izinli gösterge tanımlarını, soru listesini, beklenen sonuçları, model sürümünü ve ayarları değerlendirme öncesinde sabitleyin. Referans cevapları modelin girdisine koymayın. Geliştirme örnekleriyle nihai değerlendirme sorularını ayırın. Bu sorularla ayar yapıldıysa son ölçüm için bağımsız eşdeğer sorular hazırlayın.
2. Her soru için planı ayrı işaretleyin. Kaynak tablo, alanlar, zaman aralığı, gruplamalar, hesaplama ve varsa sıralama doğru olmalı. JSON metinlerinin birebir aynı olması gerekmez.
3. Grafiğin veri serilerinde grup etiketlerini, değerleri, birimleri, tarih sırasını ve eksik grupları karşılaştırın. Hesabı tam hassasiyetle yürütün. Karşılaştırmayı önceden belirlenmiş gösterim hassasiyetinde yapın. Burada tam adet ve en fazla iki ondalık basamak kullanıldı.
4. Yorumda geçen sayıları, grupları, birimleri ve değişim yönünü karşılaştırın. Yanlış bir sayı, kanıtsız bir sebep ya da hesaplanamayan değerin sıfır gibi anlatılması başarısızlık sayılmalı.
5. Birleşik başarı, **aynı soruda grafik değerleri ve yorum doğruysa** 1 puan. Hedef en az 16/20. Örneğin grafik 18, yorum 17 soruda doğruysa ve beş hata farklı sorulara dağılmışsa birleşik sonuç 15/20 olur. Hedef karşılanmaz.
6. İstekten tam sonuca kadar geçen süreyi, grafik türü uygunluğunu ve hatanın ilk görüldüğü aşamayı ayrıca kaydedin. Ortanca yanıt süresini ve en uzun yanıt süresini raporlayın.

## 20 sorunun dışındaki sınamalar

| Durum | Beklenen davranış |
|---|---|
| Başka dosyada `hat` yerine `istasyon`, süre dakika cinsinden | Anlam ve birim doğrulandıktan sonra eşdeğer sonuç |
| Üretim miktarı mevcut, süre sütunu eksik | Alan eşleşmesi iste. Saatlik hız uydurma |
| Tarih filtresi hiçbir kayıt bulmuyor | Boş sonuç uyarısı göster. Dönemi kendiliğinden değiştirme |
| Pozitif üretim, sıfır veya eksik süre | Veri kalitesi uyarısı ver. Sorunlu kaydı gizleyerek dönem hızını şişirme |
| Raporun ara toplamı ve detayları birlikte geliyor | Aynı miktarı iki kez sayma. Kullanılan düzeyi göster |
| Kullanıcı başlığı veya dönemi değiştiriyor | Başlıkta yeniden hesaplama yok. Dönemde grafik ve açıklama birlikte güncellenir |
| İki grafik sabitlenip yeni dosya yükleniyor | Her grafiğin kaynağı görünür. Eski plan yeni dosyada kendiliğinden çalışmaz |
| Model geçersiz alan veya kod döndürüyor | Doğrulama işlemi durdurur ve anlaşılır bir hata gösterir |
| Satış CSV’sine geçiliyor | Şehir toplamları Ankara 36, İstanbul 36, İzmir 17. Birincilik eşitliği korunur |
