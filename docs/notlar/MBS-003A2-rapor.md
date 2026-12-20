# MBS-003A.2 — Karardan yürütmeye: rapor (17.11.2026)

**Durum:** `BUILT + FUNCTIONAL` (yalıtılmış, sentetik). `RELIABLE` değil. `VALUE_VERIFIED` değil.
**Canlı gerçek ticari araştırma:** `BLOCKED`.

## 1. MENTIS'in kendi başına yaptıkları (sentetik, ayrı süreçli uçtan uca test)
- **Öneri kuyruğu.** Kuyruğun dolduğunu kodla tespit etti. Sırayla: karar → görev → model → kod doğrulaması → kuyruk 12→8 → sonuç, ders, sonraki karar.
- **Ticari doğrulama.** Odak işlerini kodla A/B/C'ye ayırdı ve en değerli ticari belirsizliği seçti. Sırayla:
  - karar;
  - VENTURES araştırma görevi (pulse, izin, pay, Gateway, PUBLIC);
  - kaynaklı fiyat ölçütü;
  - DEVAM (geçici);
  - sonraki iş, kodla yeniden sınıflandı.
- Bunların hiçbirinde insan görev açmadı.

## 2. Canlı kopya (salt-okuma; model çağrısı yok)
- **Son 3 gerçek odak kaydından 5 iş:**
  - A: VEN-SUREKLI-TEST, VEN-GLADSHEIM-SMM;
  - B: GEL-IZIN-ONUCUS, GEL-RITIM-ONAR (her biri tek kayıt; kök neden, çözüm ve kabul ölçütü öneriden alındı);
  - C: "Kullanıcıdan 3 varlığını alıp 'neden bizden' alanını doldurmak".
- **Seçilen:** VEN-SUREKLI-TEST (3 odakta, ilk sırada). Karar ve araştırma görevi oluştu.
- İkinci koşu hiçbir iş eklemedi.

## 3. Manuel noktalar ve engeller
- **Canlı alma:** dört ritmin imzası gerekir (`RTM-OTONOMI`, `-ISLE`, `-TICARI`, `-TICARI-ISLE`). Ardından merge ve servis yeniden başlatma; bu da 25 GB koşuluna bağlı (boş disk 15 GB).
- **Gerçek yalıtılmış araştırma:** ADR-139 olmadan çağrı canlı defter dışında kalırdı → BLOCKED.
  - Canlıda çağrı payı denetiminden geçer.
  - Claude payı son ölçümde doluydu (~2,18M / 2M).
  - ADR-137 ölçümü: bir web araştırması yaklaşık 100–215 bin kayıtlı giriş belirteci.
- **Girişim özetleri** PUBLIC araştırma sorusuna giriyor. Köken MODEL; özel terim ve kişisel veri denetiminden geçti. Kullanıcı fikirlerinden türemiş olabilir: ticari ritmin imzası bu onayı da içerir.
- **`check_spec`:** bu dalda ADR-137 birleşmeden "tanımsız ADR-137" verir. ADR-137 eklenmiş kopyada "Tutarlı". Birleştirme sırası 137 → 138 → 139/140. ADR-138 ağacı da `kernel/pulse/__init__.py`'yi değiştiriyor; çakışma çözümü gerekecek.

## 4. Sınırlar (dürüst)
- **Bağlantılar:** fiyat bağlantılarının raporda geçtiği denetleniyor, ama bağlantılar açılıp doğrulanmıyor. DEVAM bu yüzden "geçici". Mevcut doğruluk denetimi yolu (`_verify_task`) sonraki dilim.
- **Şablon farkı:** odak işi "önceden yazılmış eşikle masa başı sınama" istiyordu; şablon fiyat ve ödeme araştırması yaptı.
- **Kapsam:**
  - yalnızca odak işleri ve işaretlenen öneriler sınıflanıyor;
  - kayıtlı 22 açık karar sınıflanmadı → PARTIAL;
  - model sınıf ipucu üretmiyor (destekleniyor, istemde yok).
- **Görünürlük:** B ve C işleri kayıtlı ve kapatılabilir (`close_item`), ama panelde gösterilmiyor.
- **Seçim eşitliği:** SUREKLI-TEST ve GLADSHEIM eşit puanda; ilk anılan seçildi.

## 5. Testler
- `tests/test_otonomi.py`: 17 test geçti; bunlardan 2'si `serve` ile ayrı süreçlerde uçtan uca.
- İlgili 142 test geçti. ruff temiz.
