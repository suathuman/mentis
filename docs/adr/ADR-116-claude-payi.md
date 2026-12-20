> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-116: MENTIS'in Claude payı — görev alınırken uygulanan günlük tavan

**Durum:** KARAR — 13 Kasım 2026. **Kullanıcıya bildirilecek ve değeri onun kararıdır.**

## Olay
13 Kasım sabahından 19:00'a kadar kullanıcının Claude aboneliği **haftalık limitte** kaldı; kullanıcı kendi işi için de kullanamadı. Neden: MENTIS ve akıl hocası oturumu aynı aboneliği paylaşıyor. MENTIS 12–13 Kasım'da yaklaşık 12 milyon giriş belirteci kullandı (çalışma notları, öğrenme, ölçüm); akıl hocası oturumu da büyük bağlamla sürekli çalıştı. Ayrıca:
- Önceki tavanlar yalnız görev **üretilirken** uygulanıyordu; limit beklemesi sürerken ritim her saat yeni Claude işi üretti ve 233 görev birikti. Limit açılınca hepsi kotayı yeniden tüketecekti; akıl hocası 19:14'te MENTIS'i küresel durdurmaya aldı.
- ADR-111 (günlük çağrı sayımının düzeltilmesi) 02:16'da 214 çağrılık yer açtı; bu çağrılar limitten önceki yoğunluğun parçasıdır. **ADR-111'in kalması ya da geri alınması kullanıcının kararıdır.**
- KRR-D396CA64 ("12 görev limiti doldurmaz") varsayımı yanlış çıktı.

## Karar
1. **Günlük pay:** MENTIS kayan 24 saatte en çok belirli sayıda Claude giriş belirteci kullanır. Varsayılan **1 milyon** (olaydan önceki hızın yaklaşık altıda biri). Değer `meta.claude_budget` kaydındadır ve kullanıcı belirler.
2. **Görev alınırken uygulanır:** pay doluyken ya da hesap limiti beklemesindeyken Claude'a giden görev alınmaz; sırada bekler, düşmez. Karar modeli (Jev) ve modelsiz işler sürer.
3. **Üretim durur:** pay doluyken, limit beklemesindeyken ya da bekleyen Claude işi 8'i aşmışken ritim yeni Claude işi üretmez. Bekleyen iş sayısı artık bütün türleri (notlar, beceri, rapor sonrası) sayar.
4. Çalışma hattı koşu başına 6 göreve indirildi.

## Sınır
Akıl hocası oturumunun kullanımı bu payın dışındadır ve aynı aboneliği tüketir. Kalıcı çözüm seçenekleri kullanıcıya sunulur: MENTIS'e ayrı API anahtarı (ücretli, kota paylaşımı biter) ya da daha küçük pay.

**Testler:** `tests/test_limit.py`.
