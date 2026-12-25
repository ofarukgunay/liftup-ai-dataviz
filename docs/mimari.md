# İlk sürümün genel mimarisi

Dosya ve tablo seçiminin ardından Türkçe sorgu alanı ile manuel grafik ayarları aynı ekranda sunulur. Kullanıcı bu iki yöntemi tek başına veya birlikte kullanabilir. Her ikisi de hangi satırların seçileceğini, neyin hesaplanacağını ve sonucun nasıl çizileceğini tanımlayan ortak bir analiz planını günceller.

Bu belge ilk sürüm için hedeflenen davranışı tanımlar. Türkçe açıklamalar ve birden çok grafiğin aynı panelde gösterilmesi [üretim pilotunun kapsamındadır](proje-analizi.md).

## 1. Dosya yüklendiğinde

1. Uygulama CSV içeriğini veya Excel’deki sayfa ve tablo adaylarını gösterir. Tek tablo varsa onu seçer. Birden fazla aday varsa kullanıcı önizlemeden seçim yapar.
2. Seçilen tablonun sütun adları, türleri, birimleri, boş değerleri ve olası rolleri belirlenir. Kullanıcı yanlış algılanan başlığı veya türü düzeltebilir.
3. Uygulama bu profilden filtreleri ve grafiklerde kullanılabilecek alanları üretir. Başlangıçta tüm satırlar kapsamdadır. Otomatik oluşturulan bir filtre, kullanıcı seçim yapmadan satır elemez.
4. Kaynak tablo, etkin filtreler ve seçili satır sayısı görünür. Kullanıcı yalnızca grafik türünü seçip diğer alanları Türkçe sorguyla tamamlayabilir.

### Örnek ekran düzeni

| Bölge | İçerik |
|---|---|
| Üst bölüm | Dosya, sayfa, tablo, önizleme ve alan türlerini düzeltme |
| Sol bölüm | Seçili tablodan üretilen filtreler, eşleşen satır sayısı ve **Filtreleri temizle** |
| Ana bölüm | Grafik türü seçimi ve her zaman görünür, isteğe bağlı Türkçe sorgu alanı |
| Grafik ayarları | Grafik türüne uygun alanlar, işlem ve başlık. Türkçe sorudan gelen seçimler de burada düzenlenir. |
| Sonuç | Etkileşimli grafik, hesaplanan değerler, kullanılan filtreler ve varsa uyarılar |

## 2. Grafik oluşturma ve düzenleme

### Türkçe sorgu

Kullanıcı “Ocak 2025’te ürünlerin toplam satış adedi içindeki payını pasta grafikte göster” yazar. Model izinli sütun bilgilerini ve soruyu kullanarak bir plan önerir. Uygulama alanları doğrular, ürün ve adet seçimlerini grafik ayarlarına, ocak aralığını tarih filtresine yansıtır. “Satış payı” gibi adedin mi cironun mu kastedildiği belirsiz bir ifadede önce ölçü seçimi istenir.

### Manuel grafik oluşturma

Kullanıcı **Pasta** seçtiğinde ayarlar **Dilimler**, **Değer** ve **İşlem** olarak görünür. Dilimler için kategori, değer için toplama uygun sayısal sütunlar önerilir. **Kayıt sayısı** seçilirse değer sütunu gerekmez. Birden fazla geçerli ölçü varsa seçim kullanıcıya bırakılır. Kullanıcı filtrelerini seçip **Grafiği oluştur** düğmesine basar. Plan doğrudan bu seçimlerden üretilir. Bu yol dil modeli kapalıyken de kullanılabilir.

| Grafik | Kullanıcının seçeceği alanlar | Uygunluk kuralı |
|---|---|---|
| Pasta | Dilimler, değer ve işlem | Aynı bütüne ait paylar gerekir. Negatif dilim veya sıfır toplam varsa yüzde çizilmez. |
| Çubuk | Kategori, ölçü, işlem ve isteğe bağlı renk grubu | Renk bir kırılım ise hesaplama kategori ve renk birlikte gruplanarak yapılır. |
| Çizgi | Zaman veya sıralı alan, ölçü, isteğe bağlı seri | Zaman sıralanır. Aynı dönemde birden fazla kayıt varsa birleştirme işlemi belirlenir. |
| Dağılım | İki sayısal alan, isteğe bağlı renk grubu | Her nokta aynı gözleme ait iki değeri kullanır. |

Bu tablo ilk tasarım için örnektir. Uygun alan bulunmadığında eksik bilgi ve mümkün olan seçenek gösterilir. Örneğin yalnızca kategori varsa pasta grafikte kategori başına kayıt sayısı önerilebilir.

### Manuel seçim ve Türkçe sorgunun birlikte kullanımı

- Kullanıcı grafik türünü seçtikten hemen sonra, diğer alanları doldurmadan sorgu yazabilir. Örneğin **Pasta** seçiliyken “Satılan toplam adedi ürünlere göre dağıt” sorgusu dilimleri, ölçüyü ve işlemi belirler.
- İlk çizimden sonra da aynı sorgu alanı kullanılabilir. “Yalnızca ocak ayını göster” komutu tarih filtresini günceller. Grafik türü, ürün gruplaması ve adet toplamı korunur. Değişiklikler manuel ayarlara da yansır.
- Her yeni sorgu, son manuel düzenlemeler dahil güncel seçimleri dikkate alır. Kullanıcının açıkça değiştirdiği ayarlar güncellenir. Örneğin “Çubuk grafiğe çevir” komutu grafik türünü değiştirir ve uyumlu filtreleri korur.
- Yeni istek mevcut seçimlerle çelişiyorsa ve hangi ayarın değişeceği belirsizse uygulama ilgili seçimi kullanıcıya sorar. Yanıt gelene kadar mevcut plan korunur.
- Grafik türü değiştiğinde uyumlu seçimler korunur. Eksik veya uyumsuz alanlar açıkça gösterilir. Başlık veya renk paleti değişikliği yeniden model çağrısı ya da hesaplama gerektirmez.

## 3. Veri setine göre otomatik filtreler

Filtrelerin kaynağı seçili tablonun tamamıdır. Önizlemedeki ilk satırlar veya modelin tahmini seçenek listesini sınırlamaz. İki ayrı karar vardır. Sütunun anlamı hangi kontrolün sunulacağını, diğer filtrelerle eşleşen satırlar ise o kontrolde hangi değerlerin seçilebileceğini belirler.

| Sütun türü veya rolü | Kontrol | Seçeneklerin kaynağı |
|---|---|---|
| Tarih veya saat | Başlangıç ve bitiş | Geçerli en erken ve en geç zaman. Tarih seçildiğinde bitiş günü dahildir. |
| Kategori | Aramalı çoklu seçim | Tekrarsız değerler ve eşleşen kayıt sayısı |
| Sayısal ölçü | Alt ve üst sınır | Geçerli en küçük ve en büyük değer, varsa ölçü birimi |
| Evet/hayır | Tümü, evet, hayır | Sütundaki doğrulanmış mantıksal değerler |
| Kod, kimlik veya çok sayıda farklı değer | Arama veya tam eşleşme | Arama ile bulunan değerler. Başında sıfır olan kodlar korunur. |
| Serbest metin | Metin içerir | Kullanıcının yazdığı ifade |
| Boş değer bulunan alan | Boşları göster veya dışla | Seçili sütunun boşluk bilgisi |

Tamamen boş alanlar ölçü olarak sunulmaz. Tek değerli alanlar gereksiz seçim yaptırmadan özetlenir. Tür belirsizse kullanıcı düzeltene kadar riskli sayısal işlemler önerilmez.

### Filtrelerin birbirini güncellemesi

- Bir alanda birden fazla değer seçilirse bunlardan herhangi biri yeterlidir. Farklı alanlardaki koşullar birlikte sağlanır.
- Her filtrenin seçenekleri hesaplanırken diğer alanların filtreleri uygulanır. Filtrenin kendi seçimi bu listeyi daraltmaz. Böylece Ankara seçildikten sonra İstanbul da eklenebilir.
- Bir seçim artık hiçbir satırla eşleşmiyorsa görünür biçimde işaretlenir. Kullanıcı seçimi kaldırabilir veya filtreleri temizleyebilir. Uygulama kapsamı sessizce genişletmez.
- Filtre değiştiğinde seçenekler ve satır sayısı güncellenir. Geçerli bir grafik varsa aynı plan yeniden hesaplanır. Eşleşme yoksa eski sonuç kaldırılır ve hangi filtrelerin etkin olduğu gösterilir.
- Dosya yeniden yüklendiğinde, aynı isimde olsa bile yeni veri sürümü kullanılır. Sayfa veya tablo değiştiğinde de önceki filtreler, alan eşleşmeleri, soru ve sonuç temizlenir. Yeni tablodan profil ve seçenekler yeniden üretilir.
- Kullanıcı bir sütun türünü düzeltirse o sütunun kontrolü ve grafik uygunluğu yeniden belirlenir. Etkilenmeyen seçimler korunur. Geçersizleşen seçimler kullanıcıya gösterilir.

## 4. Bileşenler ve veri akışı

[Çalışma alanı](../app/workspace.py), seçili tablonun profilini, etkin planı ve bekleyen sorgu önerisini yönetir. Manuel seçimler ve kullanıcı tarafından onaylanan öneriler aynı hesaplama ve çizim akışını kullanır. [Kabul testleri](../tests/README.md) bu akışı Streamlit ekranında doğrular.

| Bilgi | Üreten | İçerik ve kullanım |
|---|---|---|
| Tablo profili | `src/data/` | Veri sürümü, tablo kimliği, sütun kimlikleri, görünen adlar, türler, roller ve birimler |
| Filtre tanımları | `src/data/` | Alanlara uygun işlemler, geçerli değerler ve sınırlar |
| Etkin seçimler | `app/` | Veri sürümüne ve tabloya bağlı filtreler, tamamlanmış veya kısmen seçilmiş grafik ayarları |
| Analiz planı | `app/` | Manuel seçimler ve `src/llm/` tarafından önerilen değişikliklerle güncellenen tablo kimliği, filtreler, gruplama, ölçü, işlem ve grafik ayarları |
| Hesaplanmış sonuç | `src/analytics/` | Filtrelenmiş kayıt sayısı, gruplanmış değerler, birimler ve uyarılar |
| Grafik | `src/viz/` | Hesaplanmış sonuç ve geçerli grafik ayarlarıyla oluşturulan figür |

Arayüz kullanıcı seçimlerini yönetir. Hesaplama katmanı her iki giriş yolunda da aynı doğrulama, filtreleme, gruplama ve hesaplama sırasını izler. Çizim katmanı hesaplanan değerleri doğrudan kullanır. Türkçe sorgudan üretilen tüm alan ve işlem önerileri seçili tabloya göre doğrulanır.

Sentetik örnekler `data/sample/` altında, doğrulama senaryoları için ayrılan dizin ise `tests/` altında yer alır. Özgün veriler için ayrılan `data/raw/` dizinindeki dosyalar sürüm kontrolü dışında tutulur.

## 5. Örnek üzerinden kabul ölçütleri

[Satış CSV’sinde](../data/sample/satislar.csv) altı kayıt var. Tarih alanı tarih aralığına, şehir ve ürün çoklu seçime, adet ve birim fiyat sayısal aralığa dönüşmeli. Aşağıdaki senaryolar tasarımı sınamak için kullanılır.

| Deneme | Beklenen sonuç |
|---|---|
| Model kapalıyken pasta, ürün, adet ve toplam seçilir. | Soru yazmadan Kalem 54, Defter 20, Ajanda 15 adet görünür. Toplam 89 adettir. |
| Tarih ocak ayıyla sınırlandırılır. | Üç kayıt kalır. Kalem 30 (%60), Defter 20 (%40). Ürün seçenekleri Kalem ve Defter olur. |
| Aynı istek temiz oturumda Türkçe yazılır. | Aynı iki dilim, aynı toplam ve görünür ocak filtresi oluşur. |
| Yeni oturumda yalnızca pasta seçilip “Satılan toplam adedi ürünlere göre dağıt” yazılır. | Pasta seçimi korunur. Dilimler ürün, değer adet, işlem toplam olarak görünür. Toplam 89 adettir. |
| Aynı ekranda “Yalnızca Ocak 2025’i göster” yazılır. | Pasta grafiği ve alanlar korunur. Tarih filtresi ocak olarak güncellenir. Kalem 30, Defter 20 adet görünür. |
| Tarih manuel olarak şubata alınır. | Kalem 24 ve Ajanda 15 görünür. Toplam 39 olur. Defter seçeneği kalkar. |
| Şubatta şehir olarak Ankara seçilir. | Ürün seçeneklerinde yalnızca Ajanda kalır. Şehir listesi diğer şehirleri de seçmeye izin verir. |
| Tüm filtreler temizlenir. | Altı satır ve 89 adet geri gelir. Grafik ayarları korunur. |
| [Üretim verisine](uretim-kabul-plani.md) geçilir. | Şehir, ürün ve birim fiyat kontrolleri kaybolur. Hat, vardiya, tarih, adet ve saat için yeni kontroller oluşur. Önceki satış grafiği görünmez. |

Bu kontroller iki giriş yolunun uyumu ve filtre davranışı içindir. Üretim pilotundaki 20 Türkçe sorunun başarı ölçümü ayrıca yürütülür.
