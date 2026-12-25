# Testler

Bağımlılığı yükledikten sonra proje kökünde `python -m pytest -q` çalıştırın:

```powershell
python -m pip install -r tests\requirements.txt
python -m pytest -q
```

`test_llm.py` yalnızca sahte istemci ve geçici ortam dosyaları kullanır. `test_llm_integration.py` varsayılan olarak atlanır; gerçek API testi için kökteki `.env` dosyasında `LLM_ENABLED=true`, `LLM_PROVIDER` ve seçilen sağlayıcının anahtar/model ayarları yapılmalı ve test komutu çalıştırılırken ayrıca `RUN_LLM_INTEGRATION=1` ortam değişkeni verilmelidir. Sağlayıcı ayarları için [LLM belgelerine](../src/llm/README.md) bakın. PowerShell'de yalnızca entegrasyon testini çalıştırmak için:

```powershell
$env:RUN_LLM_INTEGRATION = "1"
python -m pytest -q tests\test_llm_integration.py
Remove-Item Env:\RUN_LLM_INTEGRATION
```

Bu test sentetik sütun adlarını ve örnek sorguyu yapılandırılmış dış uç noktaya gönderir; yalnızca buna açıkça izin veriliyorsa çalıştırın. Model çıktıları değişebileceğinden test deterministik değildir.

Gerçek API testleri ilk sorgunun yanı sıra mevcut grafik seçimini, tarih/grafik takip sorgularını ve belirsiz satış payını sınar. Her çalıştırmada birden fazla istek gönderilebilir; sağlayıcı ücretleri ve veri paylaşımı dikkate alınmalıdır.

`test_llm_confirmation.py` plan önerilerinin onaydan önce uygulanmadığını, reddi ve değişmiş plan/profil/önizleme durumlarını sınar. Önizleme genel bir güvenlik önlemidir; modelin belirsizliği doğru tespit ettiğini kanıtlamaz. `test_llm.py` içindeki bir `xfail`, model belirsizliği fark etmeyip tahmin ettiğinde özel bir ölçü netleştirmesinin henüz garanti edilmediğini gösterir. `xfail` başarı değildir. Eksikliği görmek için `python -m pytest -q tests\test_llm.py --runxfail` kullanılabilir; komutun bu testte başarısız olması beklenir.

## Dokuz uygulama kabul senaryosu

[Kabul adaptörü](acceptance_adapter.py), Streamlit AppTest ile gerçek uygulamayı açar ve `test_scenarios.py` içindeki dokuz senaryoyu ekran kontrolleri üzerinden çalıştırır. Yalnızca model yanıtı test istemcisinden gelir. Dosya okuma, sorgu ayrıştırma, onay, filtreleme, hesaplama ve çizim uygulamadaki modülleri kullanır.

Uçtan uca kabul kararı için genel test komutunu değil, ayrıca şu kontrolü çalıştırın:

```powershell
python -m pytest -q tests\test_scenarios.py --require-acceptance
```

Komut dokuz senaryonun tamamı çalışıp başarılı olduğunda geçer. Adaptör eksikse, bir senaryo atlanırsa veya yalnızca bazı senaryolar seçilirse başarısız olur. Bu kontrol canlı modelin Türkçe yorumlama doğruluğunu ölçmez.

Adaptörün `create_app(llm_enabled: bool)` fonksiyonu gerçek uygulamayı kullanan bir nesne döndürür. Bu nesnenin yöntemleri:

- `load_sales()` örnek satış dosyasını; `load_production()` üretim kabul planındaki sentetik on satırı yükler.
- `select_chart`, `select_group`, `select_measure`, `select_aggregation` manuel seçimleri uygular.
- `set_date(column, start, end)`, `set_category(column, values)` ve `clear_filters()` gerçek filtreleri değiştirir.
- `apply_query(text, planner, client)` verilen `planner` ve sahte istemciyi gerçek plan akışına bağlar; öneriyi uygulatmadan onay için bekletir. `confirm_query()` kullanıcının açık onayını temsil ederek gerçek arayüz akışını devam ettirir.
- `plan()` geçici LLM sözleşmesindeki alanları, `values()` gerçek hesaplanan kategori/değer eşlemesini, `shares()` pasta dilimlerinin 0–1 aralığındaki paylarını, `row_count()` gerçek satır sayısını döndürür.
- `filter_options(column)`, `controls()` ve `has_graph()` gerçek arayüz/uygulama durumunu yansıtır.

Ortak şema farklılaşırsa eşleme adaptörde yapılabilir. Dokuz senaryo çalıştırılmadan uygulamanın uçtan uca kabulü doğrulanmış sayılmamalıdır.
