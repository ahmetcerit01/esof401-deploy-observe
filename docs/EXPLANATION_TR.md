# ESOF401 projeyi anlatma notları

Ahmet Cerit / 20222022434 / Software Engineering

## Proje ne yapıyor?

Dört uç noktalı Flask uygulaması sıcaklık ve mesafe dönüştürüyor. Asıl ödev konusu büyük bir uygulama yazmak değil; küçük uygulamayı paketlemek, pipeline ile dağıtmak ve gerçek isteklerin etkisini gözlemlemek.

- `/`: form, ad ve öğrenci numarası.
- `/health`: uygulama ayakta mı? JSON yanıt verir.
- `/api/convert`: dönüşüm; yanlış girdi 400 verir. Demo modu açıkken `simulate_error=1` kontrollü 503 üretir. `delay_ms=350` yavaş bir isteği gösterir.
- `/metrics`: Prometheus'un okuyacağı sayaç ve histogram.

## Araçlar ve aşamalar

Docker paketleme, GitHub Actions dağıtım, Prometheus/Grafana birlikte izleme aşamasını karşılar. Loki dördüncü, bonus log aşamasıdır; Alloy dosyadaki logları Loki'ye taşıyan toplayıcıdır. Toplam beş konteyner vardır: app, prometheus, grafana, loki, alloy. Tracing seçilmedi.

## Docker neden böyle?

`Dockerfile` Python imajından başlar. Önce bağımlılıkları kopyalamak, yalnızca uygulama değişince bağımlılık katmanını yeniden kullanır. Uygulama UID 10001 ile çalışır. `/data` bu kullanıcıya aittir. Healthcheck HTTP üzerinden `/health` çağırır. Tek Gunicorn worker kullanılır çünkü Prometheus sayaçları bu örnekte süreç belleğindedir; çok worker için ek yapılandırma gerekir.

Compose servisleri aynı ağda isimleriyle birbirine ulaşır. Prometheus içinden `localhost:8000` uygulama değildir; doğru adres `app:8000` olur. Host portları sadece 127.0.0.1'e açılır. Named volume'lar normal `down` işleminde kalır. `down -v` verileri siler. Grafana parolası `.env` dosyasındadır; Git'e dahil edilmez.

## Pipeline nasıl ilerliyor?

`build -> test -> package -> deploy-observe` bağımlı işlerdir. Build Python sözdizimini kontrol eder; test 18 pytest vakasını çalıştırır. Package Docker imajını üretir, artifact olarak kaydeder ve push/manual çalıştırmada commit SHA etiketiyle GHCR'ye gönderir. Deployment aynı imajı yükler, `--no-build` ile Compose başlatır, gerçek istekler gönderir, Prometheus/Loki yanıtlarını doğrular ve ekran görüntüsü alır. Sonunda geçici runner ortamını kapatır. Kalıcı, internete açık uygulama barındırıldığı iddia edilmez.

## Metrikler nasıl okunuyor?

`http_requests_total` tamamlanan istek sayacıdır. route, method ve status etiketleri vardır. `/metrics` isteği ölçülmez; aksi halde her scrape uygulama trafiğini şişirirdi. Rastgele URL'ler `unmatched` altında toplanır. Request ID'yi etiket yapmak sınırsız seri üretebilir; bu yüzden yalnızca log içeriğinde tutulur.

Histogram gecikmeleri kovalara dağıtır. `rate(..._bucket[1m])` son bir dakikadaki kova hızlarını çıkarır; `sum by(le)` kova sınırını korur; `histogram_quantile(0.95, ...)` yaklaşık p95 hesaplar. Dashboard'daki hata oranı toplam 5xx / toplam dönüşümdür; kayan pencere oranı değildir. Prometheus beş saniyede bir scrape yapar.

`ConverterErrorsDetected` son bir dakikada hata artışı varsa ve koşul on saniye sürerse firing olur. `ConverterDown`, target 30 saniye boyunca UP=0 olursa firing olur. Alertmanager olmadığı için e-posta/bildirim gönderilmez.

## Loglar nasıl taşınıyor?

Uygulama aynı JSON kaydını stdout'a ve `/data/app.jsonl` dosyasına yazar. Alloy bu dosyayı ortak volume üzerinden salt okunur görür. JSON'dan level ve student_id etiketlerini çıkarır, Loki'ye push eder. Grafana iki sorguyu gösterir:

```logql
{job="converter"}
{job="converter",level="ERROR"}
```

INFO başarılı istek, WARNING 4xx, ERROR 5xx için üretilir. Kaynak JSON dosyasına uzun süreli kullanım için log rotasyonu eklenmelidir.

## Kanıtı tekrar üretmek

README'deki başlatma, parola ve ortam değişkeni adımlarını izle. `scripts/verify_stack.py` önce üç warm-up isteği, sonra 40 istek gönderir: 30 başarılı, 6 yanlış girdi, 4 kontrollü sunucu hatası. Yeni ortamın dönüşüm sayaçları bu yüzden 31 / 7 / 5 olur. Script UP=1, pozitif p95, firing alarmı ve Loki'de öğrenci numaralı ERROR/WARNING kayıtlarını doğrular. Tekrar çalıştırınca sayaçlar artar.

## Gerçekten ne sorun çıktı?

İlk pipeline'da uygulama ve canlı gözlem doğrulaması geçti; ancak ubuntu-latest yeni Ubuntu 26.04 ortamını seçtiği için sabitlenmiş Playwright sürümü tarayıcı kuramadı. Runner `ubuntu-24.04` olarak sabitlendi. Daha sonra Grafana arayüzü açılışı için Playwright dili `en-US`, saat dilimi `UTC` olarak açıkça belirtildi; API’den gelen kanonik dashboard adresleri kullanıldı ve tarayıcı hata kaydı eklendi. Mac'teki Colima disk imajı ise boş alan yetersizliğinden açılamadı; yalnızca yeni indirilen geçici imaj kaldırıldı. Tam sistem GitHub runner üzerinde çalıştırıldı.

## AI kullanımı

Uygulama, ayarlar, testler, otomasyon ve rapor OpenAI Codex yardımıyla üretildi ve çalıştırıldı. Raporda bu açıkça belirtildi. Dosyaları okuyup bu akışı anlayarak sun; çalışmayı yardımsız yaptığını söyleme.
