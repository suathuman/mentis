> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-053: İşçi işletim sistemi sandbox'ında çalışır; veri sınıfı görevin okuduğundan türetilir

**Durum:** KARAR (Faz 2) — kullanıcının "devam et" talimatıyla yürütülen [Faz 2 uygulama planı](../faz-2-uygulama-plani.md) adım 0

## Bağlam
G42 "geçit dışı ağ bağlantısı 0" ister; yöntem [DOĞRULANACAK] idi (`O-36`). Faz 1'de işçi veritabanını açmıyordu ama açabilirdi (`O-46`). Bağımsız inceleme, veri sınıfını ajanın beyan ettiğini buldu (`O-48`).

## Karar
- İşçi her zaman macOS `sandbox-exec` profiliyle başlatılır: tüm ağ kapalı, yalnızca kontrol soketi açık; MENTIS ev dizini okunamaz ve yazılamaz; kullanıcı dizinlerine ve harici disklere yazılamaz; anahtar zinciri aracı çalıştırılamaz. `mentis worker` bunu kendisi yapar.
- Aday yetenek değerlendirmesi daha dar bir profille koşar: yalnızca geçici çalışma dizinine yazılabilir.
- Kontrol süreci, işçiye verdiği her içeriğin veri sınıfını görev kaydına işler (bulaşma sınıfı). O görevden çıkan her model, fetch ve eylem isteğinin sınıfı en az bu kadardır; ajanın beyanı yalnızca yükseltir. Alt görev üst görevin sınıfını devralır.

## Bu Mac'te doğrulananlar (11.11.2026, macOS 26.6.2)
Sandbox'taki süreçte TCP, UDP, DNS, dinleme, `curl`, kontrol veritabanını okuma/yazma, anahtar dosyasını okuma, `security` aracı ve kullanıcı dizinine yazma engellendi; kontrol soketi çalıştı. Tüm Faz 1 senaryoları (çökme matrisi dahil) işçi sandbox'tayken geçiyor.

## Bilinen sınırlar
- `sandbox-exec` Apple tarafından "kullanımdan kalkmış" işaretlidir; gelecekteki bir macOS sürümünde kalkabilir. Faz 4'ten önce kalıcı yöntem (App Sandbox, ayrı kullanıcı, sanal makine) yeniden değerlendirilmeli.
- Sandbox işçiyi kısıtlar; kontrol sürecini ve aynı kullanıcıdaki başka süreçleri kısıtlamaz (`O-46` daraldı, kapanmadı).
- İşçi depo dosyalarını ve kullanıcı dizinlerini **okuyabilir**; okuduğunu yalnızca geçitlerden dışarı çıkarabilir.

## Kapanma kanıtı
`tests/test_G42_sandbox.py`.
