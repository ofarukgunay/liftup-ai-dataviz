# LIFT UP AI DataViz

Yapay Zekâ Destekli Veri Görselleştirme Uygulaması, Türk Havacılık ve Uzay Sanayii A.Ş. (TUSAŞ) LIFT UP programı kapsamında yürütülen bir projedir. Projenin amacı, kullanıcıların Excel ve CSV dosyalarındaki verileri kod yazmadan inceleyebilmesini ve sonuçları etkileşimli grafiklerle karşılaştırabilmesini sağlamaktır.

Streamlit prototipi tablo seçimini, dinamik filtreleri, Türkçe sorgu hizmetini, hesaplama motorunu ve Plotly grafiklerini aynı çalışma alanında birleştirir.

## Prototipi çalıştırma

Proje kökünde bir Python sanal ortamını etkinleştirdikten sonra aşağıdaki komutları çalıştırın.

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app/streamlit_app.py
```

Manuel kullanım için model bağlantısı gerekmez. [Örnek satış dosyasında](data/sample/satislar.csv) pasta grafiği için dilim olarak `urun`, hesaplama olarak toplam ve değer olarak `adet` seçin. Şubat 2025 ve Ankara filtreleri uygulandığında tek kayıt kalır. Bu kayıtta 6 adet Ajanda satılmıştır.

Türkçe sorgu için [model ayarlarını](src/llm/README.md) kullanın. Modelin önerdiği değişiklikler onaydan sonra uygulanır. [Kabul testleri](tests/README.md) gerçek bir model bağlantısı gerektirmez.

## İlk sürümün kapsamı

Kullanıcı, dosyayı yükledikten sonra analiz edeceği tabloyu önizler. Sistem sütunları ve veri türlerini inceleyerek tabloya uygun filtreleri oluşturur. Kullanıcı aynı ekranda Türkçe sorgu ve manuel seçimleri ayrı ayrı veya birlikte kullanabilir.

- **Türkçe sorgu** ile kullanıcı görmek istediği sonucu yazar. Sistem ilgili sütunları, filtreleri, hesaplama yöntemini ve grafik türünü önerir. Kullanıcı bu seçimleri düzenleyebilir.
- **Manuel seçim** ile kullanıcı grafik türünü, veri alanlarını ve hesaplama yöntemini doğrudan belirler. Bu yöntem metin girişi veya dil modeli bağlantısı gerektirmez.

Grafik türü manuel seçildiğinde Türkçe sorgu alanı açık kalır. Örneğin kullanıcı **Pasta** seçip “Ocak ayında üretilen parçaları hatlara göre dağıt” yazabilir. Sistem pasta seçimini korur, dilimleri üretim hatlarına göre oluşturur ve her hattın ocak ayındaki toplam parça adedini hesaplar. Kullanıcı daha sonra “Yalnızca gece vardiyasını göster” yazarak veya vardiya filtresini değiştirerek grafiği güncelleyebilir.

Filtreler seçili tablonun içeriğine göre değişir. Üretim verisinde hat ve vardiya, satış verisinde şehir ve ürün seçenekleri sunulabilir. Bir filtre değiştiğinde diğer seçenekler eşleşen kayıtlara göre güncellenir. Yeni bir tablo seçildiğinde filtreler yeniden oluşturulur.

## Sistem mimarisi

Manuel seçimler ve Türkçe sorgular aynı analiz planını günceller. Bu plan veri kaynağını, filtreleri, gruplamayı, hesaplamayı ve grafik ayarlarını tanımlar. Uygulama, planı seçili tabloya göre doğrular ve hesaplamaları kaynak veriler üzerinde gerçekleştirir.

| Bileşen | Sorumluluk |
|---|---|
| Kullanıcı arayüzü | Dosya ve tablo seçimi, Türkçe sorgu, manuel grafik ayarları ve sonuçların sunumu |
| Veri hazırlama | Tabloların belirlenmesi, sütun türlerinin incelenmesi ve filtre seçeneklerinin oluşturulması |
| Doğal dil işleme | Türkçe sorgunun analiz planına dönüştürülmesi ve belirsiz seçimlerin belirlenmesi |
| Doğrulama ve hesaplama | Alanların ve birimlerin kontrolü, filtreleme, gruplama ve gösterge hesapları |
| Görselleştirme | Hesaplanan değerlerin uygun grafik türü, etiket ve ölçü birimleriyle gösterilmesi |

## Doğrulama ve veri gizliliği

İlk değerlendirme üretim verileri üzerinden yapılacaktır. Grafiklerdeki değerler önceden hesaplanan referans sonuçlarla karşılaştırılacaktır. Farklı tablo yapıları da aynı mimarinin başka birimlere uyarlanabilirliğini sınamak için kullanılacaktır.

Depoda yalnızca sentetik örnek veriler paylaşılacaktır. Kurumsal verilerin işleneceği ortam ve dil modeline iletilebilecek bilgiler, kurumun veri gizliliği gereksinimleri doğrultusunda belirlenecektir.

## Proje belgeleri

- [Projenin amacı, kapsamı ve değerlendirme yöntemi](docs/proje-analizi.md)
- [Sistem mimarisi ve filtrelerin çalışma kuralları](docs/mimari.md)
- [Üretim pilotu için örnek sorular ve referans sonuçlar](docs/uretim-kabul-plani.md)
