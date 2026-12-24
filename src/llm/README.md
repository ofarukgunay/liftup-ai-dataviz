# Türkçe sorgu servisi

Bu arayüz, ortak `AnalysisPlan` ve veri profili henüz tanımlanmadığı için geçicidir. Arayüz ve veri ekipleri ortak şemayı oluşturduğunda bu katman bir adaptörle eşleştirilmelidir; diğer ekiplerin modülleri değiştirilmemiştir.

`suggest_plan(query, columns, current_plan, client=None)` mevcut planı değiştirmeden `PlanResult` döndürür:

- `confirmation`: `plan` mevcut plandır; `proposed_plan` doğrulanmış, birleştirilmiş **öneridir** ve henüz uygulanmamıştır. Arayüz tüm değişiklikleri kullanıcıya gösterip açık onay istemelidir.
- `clarification`: `question` ve en az iki `options` bulunur; `plan` korunur. Kullanıcı yanıtı ile yeni bir sorgu oluşturmak ve gerekirse önceki sorunun bağlamını eklemek arayüzün sorumluluğudur.
- `unavailable` veya `error`: `message` gösterilmeli, plan ve mevcut grafik korunmalıdır.

Kullanıcı öneriyi inceledikten sonra `confirm_plan(result, columns, current_plan, approved=True)` çağrılır. `approved=True` yalnızca kullanıcının açık onay eyleminden sonra verilmelidir; servis bu eylemi kendisi doğrulayamaz. Yalnız bu çağrı `updated` ve uygulanabilecek `plan` döndürür. `approved=False` için `cancelled` ve değişmemiş güncel plan döner. Çağrı mevcut planı değiştirmez ve tekrar model çağırmaz. `result.plan`, `result.proposed_plan`, güncel plan veya modele gönderilen izinli profil alanları öneriden sonra değişmişse onay `error` döndürür ve güncel planı korur; arayüz yeni öneri istemelidir.

Arayüz `confirmation` durumunda `plan` ve `proposed_plan` arasındaki **tüm** eklenen, değişen ve silinen seçimleri kullanıcıya göstermeli; öneriyi otomatik uygulamamalıdır. Açık onay verilmedikçe mevcut plan/grafik korunmalıdır. Arayüz yanıtı tüketirken veya kullanıcı reddettiğinde bekleyen öneriyi silmelidir. Servis oturum yönetmez; öneri nesnesinin tekrar kullanımını kendisi engellemez.

Plan/profil eşitliği aynı içerikli yeni bir veri sürümünü veya planın değişip eski haline dönmesini tespit edemez. Arayüz, istek ve onay arasında veri kaynağı sürümü ile plan/oturum revizyonunu ayrıca izlemeli; herhangi biri değiştiyse eski öneriyi atmalıdır. Doğrulama ile uygulama arasındaki eşzamanlı değişiklikleri de arayüz engellemelidir.

Profil bir sütun listesi, her sütun `name` ve `type` (`date`, `category`, `number`, `boolean`, `text`) alanlarını içerir. İsteğe bağlı `role` ve `unit` metinlerdir. Modele yalnızca bu dört alan, kullanıcının sorgusu ve planın aşağıdaki izinli alanları gönderilir; profilin örnek değerleri veya diğer alanları gönderilmez. Ancak sorgu, birim, rol ve filtre değerleri de hassas bilgi içerebilir: kullanıcı bunların gönderilmesine izin vermedikçe servisi etkinleştirmeyin.

Geçici plan alanları: `chart_type` (`pie`, `bar`, `line`), `group_by` (tek sütun), `measure` (sayısal sütun), `aggregation` (`sum`, `mean`, `count`, `min`, `max`) ve sütun adına göre `filters` nesnesidir. Alanlar eksik olabilir; tam bir grafiğin çizilebilirliğini ve veriye bağlı uygunluğu analiz katmanı doğrulamalıdır. `source_id` gibi diğer plan alanları korunur, modele iletilmez. Tarih filtresi `{"kind":"date","start":"2025-01-01","end":"2025-01-31"}` biçimindedir ve iki sınır da dahildir. Filtre güncellemesi yalnızca belirtilen sütunlara uygulanır; bir sütun için `null` o filtreyi kaldırır. Diğer filtre türleri ve biçimleri `SYSTEM_PROMPT` içinde tanımlıdır. `scatter`, çoklu gruplama ve hesaplanmış ölçüler bu geçici sözleşmenin kapsamı dışındadır.

Model belirsizlik ve çelişkiler için netleştirme yapmaya yönlendirilir; ancak modelin Türkçe yorumu deterministik olarak garanti edilemez. Model belirsizliği fark etmeyip tahmin edebilir: genel onay adımı bunu otomatik tespit etmez ve kullanıcı yanlış öneriyi onaylayabilir. Doğrulama yalnızca yanıtın yapısını, izinli sütunları ve temel türlerini denetler; hesaplama ve grafik uygunluğunun yerine geçmez. Netleştirme, onay bekleme veya hata durumlarında tüketici eski grafiği korumalıdır.

## Netleştirme devam sözleşmesi

Servis oturum veya konuşma geçmişi tutmaz. Aşağıdaki sözleşme, henüz uygulanmamış arayüz ile servis arasındaki geçici entegrasyon kuralıdır:

1. Arayüz bir `clarification` aldığında ilk sorguyu, dönen `question` ve `options` değerlerini, o andaki veri kaynağı/sürümünü ve planın sürümünü veya değişmez bir kopyasını aynı bekleyen istek olarak saklar. Planı ve grafiği değiştirmez.
2. Soru ve seçenekleri kullanıcıya gösterir; kullanıcının açık seçimini veya kendi açıklamasını bekler. Seçenekleri kullanıcı adına seçmez.
3. Kaynak, profil veya plan arada değişmişse bekleyen netleştirmeyi geçersiz sayar. Yanıtı eski bağlamla uygulamaz; yeni durum için sorguyu yeniden başlatır. Asenkron yanıtlarda da uygulamadan önce aynı kontrol yapılır.
4. Yanıt geldiğinde ilk sorgu, soru, seçenekler ve yanıtı birlikte yeni `query` metninde göndererek `suggest_plan` çağrısını tekrar yapar. Örneğin `json.dumps({"ilk_sorgu": ilk_sorgu, "soru": result.question, "secenekler": list(result.options), "yanit": yanit}, ensure_ascii=False)` kullanılabilir. Aynı profil ve güncel, değişmemiş plan ayrıca gönderilir. Bu metin ve filtre değerleri de modele iletileceğinden aynı veri paylaşımı izni geçerlidir.
5. Yeni sonuç `clarification` ise yeni soruyla beklemeye devam edilir; `error` veya `unavailable` ise eski plan/grafik korunur ve mesaj gösterilir. `confirmation` ise yukarıdaki önizleme ve açık onay akışı uygulanır. Onaydan sonra veri/plan sürümü tekrar kontrol edilir; analiz katmanı planı doğruladıktan sonra arayüz sonucu uygular. Kullanıcı vazgeçerse bekleyen istek silinir, plan değiştirilmez.

Bu sözleşme yanıtın önceki soruyla ilişkilendirilmesini tarif eder; serviste otomatik geçmiş veya anlamsal doğrulama uygulamaz. Model, kullanıcı yanıtını veya bağlamı yine yanlış yorumlayabilir.

## Sağlayıcı ayarları

Varsayılan istemci kapalıdır. Proje kökündeki `.env` dosyasında `LLM_ENABLED=true` ve `LLM_PROVIDER` ayarlanır. `.env.example` tüm ayarları gösterir; mevcut `.env` dosyası otomatik değiştirilmez. `.env` Git tarafından yok sayılır; anahtarı koda, örnek dosyaya veya sohbet mesajına yazmayın. Aynı isimli işletim sistemi ortam değişkenleri `.env` değerlerinden önceliklidir.

| `LLM_PROVIDER` | Gerekli ayarlar | Varsayılan uç nokta |
|---|---|---|
| `deepseek` | `DEEPSEEK_API_KEY`; isteğe bağlı `DEEPSEEK_MODEL` (varsayılan `deepseek-flash`) | `https://api.deepseek.com/chat/completions` |
| `openai` | `OPENAI_API_KEY`, `OPENAI_MODEL` | `https://api.openai.com/v1/chat/completions` |
| `claude` veya `anthropic` | `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | `https://api.anthropic.com/v1/messages` |
| `local` | `LOCAL_LLM_MODEL` | `http://127.0.0.1:11434/v1/chat/completions` |

`LLM_PROVIDER` yoksa eski yapılandırmalarla uyumluluk için `openai` seçilir. Başka sağlayıcının anahtarı kullanılmaz. DeepSeek, OpenAI uyumlu JSON modu; Claude ise kendi Messages API biçimini kullanır. DeepSeek'te düşünme modu kapalıdır. Claude JSON döndürmeye yönlendirilir; geçersiz JSON planı değiştirmeden hata verir. Sağlayıcıların model erişimi, kotaları ve destekledikleri parametreler farklı olabilir.

Yerel seçenek, JSON modunu destekleyen OpenAI uyumlu bir sunucu ve önceden yüklenmiş bir model gerektirir; örneğin Ollama kullanılabilir. İsteğe bağlı `LOCAL_LLM_URL` tam chat-completions adresidir. Yerel adres yalnızca `localhost` veya loopback IP olabilir ve API anahtarı gönderilmez. Sunucunun veya seçilen modelin gerçekten yerel çalıştığını kullanıcı doğrulamalıdır; bazı yerel sunucular bulut modellerine de yönlendirebilir.

Uzak sağlayıcı uç noktaları gerektiğinde sırasıyla `DEEPSEEK_CHAT_COMPLETIONS_URL`, `OPENAI_CHAT_COMPLETIONS_URL` ve `ANTHROPIC_MESSAGES_URL` ile değiştirilebilir; HTTPS zorunludur. Bu adresler ilgili anahtarı ve sorguyu alacağından yalnızca güvenilir uç noktalar kullanılmalıdır. Ağ çağrısı yalnızca servis çağrıldığında yapılır. Otomatik testlerde `complete(system_prompt, payload)` metodu JSON metni döndüren bir sahte istemci verilebilir.
