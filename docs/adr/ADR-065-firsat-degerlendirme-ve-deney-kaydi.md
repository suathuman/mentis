> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-065: Fırsat değerlendirmesi boyut boyut yapılır; deney ölçütleri başlamadan sabitlenir

**Durum:** KARAR — 11 Kasım 2026

## Bağlam
§14.6 tek bir skorun hüküm vermesini yasaklar ve her ölçütün kanıtını görünür ister. §14.7 deneyin ölçütünün test öncesi sabitlenmesini ve sınırsız deney olmamasını ister.

## Karar
1. **Değerlendirme.** Her fırsat adayı on iki boyutta değerlendirilir. Kanıtı olan boyut bir skor, gerekçe ve dayandığı kayıt taşır; kanıtı olmayan boyut açıkça "kanıt yok" yazar ve sayı taşımaz. Toplam skor üretilmez. Listeleme için bir sıralama anahtarı vardır; karar değildir.
2. **Yetenek uyumu** kullanıcının kaynaklı profilinden hesaplanır: bir beceri alanı, yalnızca yetenek/deneyim/proje türünde bir profil maddesi onu destekliyorsa sayılır. Hedef ve tercih maddeleri beceri kanıtı değildir.
3. **Ön koşullar.** Teslim edilebilirlik kanıtı ve uyum denetimi olmayan fırsatta sonuç "KARAR YOK"tur; teklif hazırlanmaz (`I-27`).
4. **Talep haritası.** Beceri alanı başına ilan sayısı, ücret anan ilan sayısı ve profildeki kanıt sayısı. Hizmet alanı seçiminin (`O-21`) ham verisidir.
5. **Deney kaydı.** Hipotez, segment, teklif, kanal, bütçe, süre, ölçüt, devam ve dur ölçütü, zarar sınırı zorunludur. Bütçe ve zarar sınırı aylık CHF 300 tavanını aşamaz; süre en çok 90 gündür. Ölçütlerin özeti kayıt anında alınır; ölçüt sonradan değişirse deney başlatılamaz ve kapatılamaz. Ölçüm olmadan deney "tamamlandı" kapatılamaz; "kanıt yetersiz" ayrı bir sonuçtur.

## Bilinen sınırlar
- Beceri eşleşmesi anahtar sözcük tabanlıdır; hem ilanda hem profilde fazla ya da eksik eşleşebilir.
- Skor bantları (ör. iş ilanı için niyet 20) kalibre edilmemiştir; gerçek müşteri sonucu geldikçe ayarlanmalıdır.

## Kapanma kanıtı
`tests/test_scoring.py`; gerçek kurulumda 34 fırsat adayının değerlendirmesi ve ilk deney kaydı: [değerlendirme](../hedef-degerlendirme.md).
