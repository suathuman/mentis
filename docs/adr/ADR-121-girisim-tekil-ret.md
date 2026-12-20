> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-121: Kanonik girişim kaydı ve sınıflı ret nedeni

**Durum:** KARAR — 14 Kasım 2026.

## Karar
1. Mükerrer girişim silinmez. `venture_links` tablosuyla kanonik kayda bağlanır; aynı kimlikle gelen yeni öneri kanonik kayda yazılır.
2. Her durdurma `venture_rejections` içinde sınıflı nedenle kayıtlıdır: `kanit_yok`, `olumsuz_kanit`, `mukerrer`, `kullanici_citasi`, `teslim_edilemez`, `kapsam_disi`, `kullanici_reddi`, `belirtilmedi`.
3. `kanit_yok` (olumlu kanıt bulunamadı) ile `olumsuz_kanit` (aleyhte kanıt var) ayrıdır. Birincisi yeni kanıtla yeniden açılabilir.
4. Eski kayıtlar `mentis ventures tekil` ile sınıflanır ve bağlanır; iki kez koşmak zararsızdır.

**Göç:** 0042. **Test:** `tests/test_girisim_tekil.py`.
