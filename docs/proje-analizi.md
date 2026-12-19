# Projenin amacı ve kapsamı

## İhtiyaç

Üretim hatlarını karşılaştıran bir kullanıcı, her dönem için kayıtları filtreler, ölçü birimlerini kontrol eder, göstergeleri hesaplar ve grafikleri hazırlar. Aynı işin farklı birimlerde tekrarlanması zaman alır. Aynı göstergeye farklı hesaplama yöntemleri uygulanması da karşılaştırmaları güçleştirir.

LIFT UP AI DataViz ile kullanıcıların bu işlemleri Türkçe sorgularla, manuel seçimlerle veya ikisini birlikte kullanarak yapabilmesi hedeflenmektedir. Kullanıcı, grafikte hangi kayıtların yer aldığını ve her değerin nasıl hesaplandığını inceleyebilmelidir.

## Tasarım ilkeleri

- **Farklı tablolara uyarlanabilirlik.** Sütun adları, kategoriler ve tarih aralıkları yüklenen tablodan belirlenir. Birimlere özgü gösterge tanımları ortak hesaplama kurallarından ayrı tutulur.
- **Tutarlı sonuçlar.** Kullanıcı grafik türünü manuel seçip diğer ayarları Türkçe sorguyla tamamlayabilmelidir. Aynı analiz planına hangi sırayla ulaşılırsa ulaşılsın grafik değerleri, birimler ve uyarılar aynı olmalıdır.
- **İzlenebilirlik.** Kaynak tablo, etkin filtreler, hesaplama yöntemi ve ölçü birimleri sonuçla birlikte gösterilir.
- **Kullanıcı denetimi.** Birden fazla tablo veya ölçü olasıysa kullanıcı seçimini doğrulayabilir. Eksik veri ve hesaplanamayan değerler açıkça belirtilir.
- **Veri gizliliği.** Manuel kullanım için dil modeli gerekmez. Türkçe sorgu yolunda modelin kullanabileceği bilgiler kurumun izin verdiği kapsamla sınırlandırılır.

## İlk doğrulama alanı

Üretim pilotu, aynı veriden farklı anlamlara gelen göstergelerin elde edilebildiği durumlara odaklanır. Örneğin bir hattın iki üretim kaydı aşağıdaki gibi olsun.

| Kayıt | Üretim miktarı | Çalışma süresi | Saatlik üretim |
|---|---:|---:|---:|
| 1 | 100 parça | 1 saat | 100 parça/saat |
| 2 | 180 parça | 3 saat | 60 parça/saat |

Dönem boyunca üretilen 280 parça, toplam 4 saatlik çalışma süresine bölündüğünde saatlik üretim **70 parça/saat** olur. İki kayıt hızının aritmetik ortalaması ise **80 parça/saat** değerini verir. Uygulama, kullanıcının istediği göstergeye göre bu iki hesabı ayırt etmelidir.

Toplam çalışma süresi sıfırsa saatlik üretim hesaplanamaz. Pozitif sürede hiç parça üretilmemişse saatlik üretim sıfırdır. Grafik ve sonuç tablosu bu iki durumu ayırt etmelidir.

## Aşamalar ve değerlendirme

| Aşama | Kapsam | Değerlendirme ölçütü |
|---|---|---|
| İlk sürüm | Dosya yükleme, tablo seçimi, otomatik filtreler, Türkçe sorgu ve manuel grafik oluşturma | Eşdeğer seçimlerde aynı değerlerin gösterilmesi ve tablo değiştiğinde filtrelerin yenilenmesi |
| Üretim pilotu | Hat ve dönem karşılaştırmaları, hesaplanan bulguların Türkçe açıklanması, birden fazla grafiğin aynı panelde görüntülenmesi | 20 Türkçe üretim sorusunun en az 16’sında hem grafik değerlerinin hem Türkçe yorumun referansla uyumlu olması ve en az iki grafiğin birlikte incelenebilmesi |
| Sonraki çalışmalar | Üretim hatlarındaki duruş sürelerinin incelenmesine yönelik pilot tasarımı | Gerekli veri alanlarının, örnek soruların ve doğrulama yönteminin tanımlanması |

Pilot değerlendirmesinde sorgu yorumlama, hesaplama, grafik uygunluğu, Türkçe açıklama ve yanıt süresi ayrı kaydedilecektir. Manuel kullanım ve manuel seçimlerin Türkçe sorguyla tamamlandığı senaryolar ayrıca değerlendirilecektir.

## Netleştirilecek konular

- Kurumsal verilerin işlenebileceği ortamlar ve modelle paylaşılabilecek alanlar
- Üretim göstergelerinde kullanılacak süre tanımları ve ölçü birimleri
- Desteklenecek rapor düzenleri, dosya boyutları ve beklenen yanıt süreleri

[Sistem mimarisi](mimari.md) ve [üretim kabul planı](uretim-kabul-plani.md) bu kapsamın ayrıntılarını içerir.
