> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-035: Kontrol düzlemi aşamalı: Mac-tek, sonra kontrol düğümü

**Durum:** ÖNERİ [TASARIM] — kullanıcı onayı bekliyor (O-32)

## Bağlam
Guardian Registry, Action Ledger ve Pulse kaydının fiziksel yeri açıktı (O-09, O-12) ama Faz 1 bunları inşa ediyordu. Karar şemayı belirler.

## Karar
Aşama A (Faz 1–3): tüm kontrol kaydı Mac'in dahili diskinde, bulut worker yok, Mac kapalıyken iş koşmaz. Aşama B (Faz 4+): tek bulut kontrol düğümü kanonik olur; her görev authority_location (MAC|CLOUD) taşır; CONFIDENTIAL/RESTRICTED görevler her zaman MAC'te kalır.

## Değerlendirilen alternatifler
- Baştan bulut kontrol düğümü: Faz 1'de maliyet ve karmaşıklık, ADR-032'yi zorlar.
- Kalıcı Mac-tek: Mac kapalıyken süreklilik (ADR-004, ADR-010) sağlanamaz.
- Mac ve bulutta iki eş otorite: split-brain riski, I-04 ile çelişir.

## Sonuçlar
- İlk üç fazın maliyeti sıfıra yakın.
- A→B geçişi bir şema göçüdür (G36) ve G05, G08, G43 geçmeden yapılmaz.
- B'nin maliyeti sınıra sığmazsa sistem Mac-tek kalır.
- Hibrit çalışma ve bulut devri kararlarını (ADR-004, ADR-010) iptal etmez; gerçekleşmelerini Faz 4'e sıralar. Kullanıcı Mac kapalıyken çalışmayı daha erken isterse Aşama B öne alınır ve maliyeti ile karmaşıklığı Faz 1'e girer.

## Kapanma kanıtı
G08 ağ bölünmesi ve kurtarma testi; O-34 maliyet ölçümü.
