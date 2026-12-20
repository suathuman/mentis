> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-044: Kabul kapıları dört türe ayrılır; eşikler ölçümden önce kaydedilir

**Durum:** ÖNERİ [TASARIM] — kullanıcı onayı bekliyor (O-32)

## Bağlam
v1.0'daki 40 kapının hiçbirinde ölçülebilir geçme ölçütü yoktu; dört kapı hiçbir faza, on beşi hiçbir değişmeze bağlı değildi.

## Karar
Her kapı SIFIR-İHLAL, EŞİK, KULLANICI-KABULÜ veya GERÇEK-DÜNYA türündedir. Güvenlik kapıları ikili ve sıfır toleranslıdır. EŞİK kapılarında sayı uydurulmaz: önce ölçüm, sonra kayıtlı eşik, sonra karşılaştırma. Kapı tablosu faz ve değişmez eşlemesinin tek kaynağıdır.

## Değerlendirilen alternatifler
- Şimdiden sayısal eşik yazmak: v1.0'ın 'eşik uydurulmaz' ilkesiyle çelişir.

## Sonuçlar
- Eşiği kaydedilmemiş kapı 'geçti' raporlanamaz (O-35).

## Kapanma kanıtı
tools/check_spec.py kapı–faz–değişmez tutarlılığını doğrular.
