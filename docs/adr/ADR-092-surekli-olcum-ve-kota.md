> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-092: Sürekli ölçüm (önceden kayıtlı, hedefli deney) ve kota farkındalığı

**Durum:** KARAR — 12 Kasım 2026. Dayanak: sistemin akıl hocasına sorusu ("ilkelerin etkisini gösteremiyorum; tek bir ilke grubunu hedefleyen, örneklemi önceden belirlenmiş bir değerlendirme tasarlamama yardım eder misin?") ve kullanıcı talimatı ("bunları ben demeden MENTIS kendisi yapabilmeli").

## 1. Sürekli ölçüm
Sistem "öğrendiğim ilkeler işimi iyileştiriyor mu" sorusunu artık kendi öğrenme ritminde ölçer; elle tetikleme gerekmez.

- **Set:** `ops/olcum/arastirma-v2.yaml` — 30 soru, hepsi fiyat ve sayı ağırlıklı (hedef ilke grubu: fiyat ve sayı doğrulama), hiçbiri müfredatta yok.
- **Kurgu:** her soru iki kez araştırılır: ilkeli ve ilkesiz. Tek fark ilke bloğudur; talimat ve model aynıdır.
- **Ölçüt:** doğruluk denetimi puanı (iddialar kodla seçilir, denetçi bağlantıları açar; ADR-082). v1'deki biçim ölçütü tavana takıldığı için kullanılmaz.
- **Karar kuralı (koşudan önce yazılı, sonradan değişmez):** en az 12 kullanılabilir çift; ortalama fark en az ±5 puan **ve** %90 güven aralığı sıfırı dışarıda bırakmalı. Tek bir uç değer hüküm doğuramaz.
- **Akış:** her öğrenme koşusunda sıradaki bir soru çifti başlar ve biten ölçüm raporları denetlenir. Bütün kollar kesinleşince hüküm bir kez yazılır ve ölçüm durur.
- **Kirlenme önlemi:** ölçüm raporlarından ilke damıtılmaz, öğrenme raporu yazılmaz; ölçüm denetimi ilke düşürmez.
- **Maliyet:** yeni izin ya da tavan yok. Ölçüm çifti koşudaki iki öğrenme sorusunun yerini alır. Bugünkü ortalamalarla (araştırma ~8, denetim ~2 rappen) setin tamamı yaklaşık CHF 6 [tahmin].

**Güç sınırı (dürüst not):** v1'in üç çiftindeki farklar (+5, +30, −8,3) yaklaşık 19 puanlık sapma gösteriyor. Beklenen ~15 kullanılabilir çiftle ancak ~+9 puan ve üstü bir etki ayırt edilebilir. "Gösterilemedi" sonucu, etkinin olmadığını kanıtlamaz. Denetçi de bir modeldir; iki denetçinin uyuşması ölçülmedi.

## 2. Kota farkındalığı
**Gözlem:** araştırma izni günde 80 çağrıyla sınırlı; saatlik öğrenme koşusu günde 140'tan fazla çağrı isteyebiliyor. Sınır dolunca üretilen görev reddedilir ve o öğrenme sorusu bir daha sorulmaz (görev kimliği soruya bağlı).

**Karar:** öğrenme üreteci görev üretmeden önce iznin bugün kalan çağrısını hesaplar (sınır − son 24 saatteki kullanım − sırada bekleyen araştırma görevleri) ve yalnız o kadar görev üretir. Öncelik: ölçüm denetimi, ölçüm çifti, öğrenme soruları, öğrenme denetimi. Ölçüm çifti yarım başlatılmaz. Sınır kaydı bulunamazsa üreteç karışmaz; karar yine Guardian'ındır. Bu hesap yetki vermez, yalnız boşa görev üretmeyi önler.

**Testler:** `tests/test_surekli_olcum.py`.
