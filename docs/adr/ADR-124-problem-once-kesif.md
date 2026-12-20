> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-124: Problem önce keşif — profilden bağımsız

**Durum:** KARAR — 14 Kasım 2026. Kullanıcı talimatı (13.11 denetimi): "Keşif mevcut projelerimden bağımsız ve küresel olmalı."

## Bağlam
7 girişim kaydındaki 53 kanıt atfının 46'sı kullanıcının profil/strateji satırıydı; öğrenilmiş ilke ve yöntem atfı 0. Ön sıralama, profile eşlenemeyen 10 adayı değeri ölçülmeden attı.

## Karar
1. **Kâşif:** günde bir VENTURES araştırma görevi (`TASK-KASIF-<gün>`) Codex'te koşar; Claude kotası harcanmaz.
   - Yalnız herkese açık bilgiyi görür: para/piyasa ilkeleri, yöntemler, rapor kuralları, pazar radarı ve hizmet talebi etiketli ilanların kendi metni.
   - Profili, mevcut girişimleri ve portföy sorgusunu görmez.
   - En çok 8 problem kartı yazar: kim öder, bugünkü çözüm, ödeme kanıtı, kanıt düzeyi, pazar.
   - Her kartın doğrulama sorusu müfredata girer (en çok 3).
2. **Kurucu** ilk veri bloğu olarak problem kartlarını alır ve önerilerini önce onlardan türetir. Profil yalnızca uyum ve yetenek açığı içindir. Değerli ama bugün teslim edilemeyen problem atılmaz: FIKIR aşamasında "yetenek açığı: …" engeliyle yazılır.
3. **Ön sıralama** profile eşlenemeyen adayı artık atmaz; "yetenek açığı" sayar ve teklif kısa listesine almaz. Eski kuralla atılan adaylar yeniden aday yapılır.
4. **I-27 değişmedi:** kesin vaatli teklif hâlâ teslim kanıtı ister.
5. Codex izni yalnız VENTURES araştırmasını kapsadığı için kâşif ayrı görevdir. Yetki genişletilmedi.

## Ölçüt
- Bir hafta içinde yeni önerilerin en az yarısının ana kanıtı bir PRB kartı olmalı.
- Profil K-atfı payı (%87) düşmeli.

**Test:** `tests/test_kesif.py`, `tests/test_ideas.py`.
