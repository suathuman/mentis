> MENTIS Şartnamesi v1.1 · [Karar envanteri](../02-karar-envanteri.md) · [Dizin](../../README.md)

# ADR-056: Dış iletişim kapısı Guardian'dadır; VENTURES hattı gönderimden önce durur

**Durum:** KARAR (Faz 2) — uygulama planı adım 12

## Karar
- Etki sınıfı `EXTERNAL_COMMUNICATION` olan aracın **her** çağrısında Guardian, yetkilendirmede ve gönderimden hemen önce, şunları arar: o kişi + kanal + amaç için geri çekilmemiş, kanıtlı iletişim izni; o ülke + kanal için doğrulanmış ve yeniden doğrulama tarihi geçmemiş politika kaydı. Biri yoksa çağrı reddedilir; onay bile sorulmaz.
- İletişim izni kanıtsız yazılamaz; kanıt model çıktısı olamaz. Geri çekme onay istemez.
- Ülke/kanal politikası yalnızca kullanıcının R4 onayıyla ve kaynağıyla yazılır; işçi yüzeyinde yolu yoktur.
- Tüzel kişi adına bağlayıcı taahhüt (kural `entity_binding_commitment`) R4'tür ve **`ENTITY_OFFICER` kimliğiyle kayıtlı cihazın** onayını ister. Onaylayan kimlik cihazın kayıtlı kimliğiyle aynı olmak zorundadır; kullanıcı cihazı kendini temsilci diye sunamaz (ADR-043).
- Fırsat hattı: ilan → kuruluş (yalnızca resmî sicil kimliğiyle eşleşir) → fırsat (resmî ilan numarasıyla tekilleşir; tek kayıt, çok kanıt) → niyet kanıtı → nitelendirme → teklif taslağı → fizibilite (içerik özetine bağlı; dayandığı her yetenek kabul edilmiş ve hizmet alanında olmalı) → `APPROVED_TO_SEND`. Bu durum hazırlık işaretidir, yetki değildir.
- Faz 2'de gönderim aracı kayıtlı değildir: hat Guardian kapısında durur.

## Bilinen sınırlar
- **Gerçek kaynak ve gerçek ilan yok**; hat sekiz ilanlık sentetik setle sınandı. Hizmet alanı tanımsızken (`O-21`) her fizibilite "belirsiz" çıkar.
- Politika kaydının içeriği hukuki görüş değildir; hedef pazar seçilince o ülkenin kuralı tam okunmalıdır (§15.5).
- Fiyatlama, puanlama ve deney laboratuvarı (§14.6–14.7) yoktur.

## Kapanma kanıtı
`tests/test_G23_G38_ventures.py`.
