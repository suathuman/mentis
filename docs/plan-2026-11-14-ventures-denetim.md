# VENTURES ve keşif denetimi + geliştirme planı (14.11.2026)

Kaynak: kullanıcının 13.11 gecesi gönderdiği denetim mesajı. Bütün sayılar canlı
`control.db`'den (13.11 ~23:00) okundu; tahmin değildir. Ödeme, dış iletişim, yeni ücretli
hizmet ve yetki değişikliği bu planın hiçbir adımında **kendiliğinden** yapılmaz.

## 1. Kanıtla cevaplar (8 soru)

**S1 — Teklifler neden basit ve kullanıcının projelerine yakın?**
- Girişim değerlendirmesinin kanıt paketi (`_strategy_bundle`, `apps/local_controller/daemon.py`)
  yalnızca kullanıcının profili, talep haritası, teslimat kanıtları ve deney derslerinden oluşuyor.
- 7 girişim kaydındaki 53 kanıt atfının **46'sı (%87) profil/strateji K-atfı**, 7'si pazarlama
  notu. Öğrenilmiş ilke (ILK) ya da yöntem (YNT) atfı **0**. Pazar radarı atfı **0** (radar boş).
- Sonuç: model "kullanıcı neyi teslim edebilir"den başlıyor, "pazar neye para ödüyor"dan değil.

**S2 — Keşif neden geniş pazara ulaşmıyor?**
- Fırsat kaynakları yalnızca üç tane ve hepsi iş ilanı ya da ihale: SRC-HN 62, SRC-UK-CF 17,
  SRC-REMOTIVE 7.
- Jev elemesi 62 adaydan 55'ini "iş ilanı", yalnızca 7'sini "hizmet talebi" buldu.
- Satın alma sinyali kaynağı (radar) kayıtlı ama izin betiği (`tools/radar_izni.sh`)
  çalıştırılmadığı için kayıt sayısı 0.

**S3 — Değerlendirme yüksek potansiyeli nerede kaçırıyor?**
- Ön sıralama, profile ve teslimat kanıtına eşlenemeyen adayı değeri ölçülmeden atıyor:
  10 aday "konusu profile ve teslimat kanıtına eşlenemiyor" gerekçesiyle elendi, 2'si süresi
  geçtiği için.
- "Kanıt yok" ile "olumsuz kanıt" ayrılmıyor; ret nedeni sınıflanmıyor.
- Tahmin varsayımları kötümser ve dayanaksız: HUMAN-KURTARMA'da ilk satış günü 260, aylık
  sabit gider 10; GLADSHEIM'da ilk satış günü 360, aylık müşteri 0, sabit gider 60. −70'in
  kaynağı bu iki sabit giderin toplamı: 90. günde gelir yok, gider var.

**S4 — Yüzlerce fırsat ve binlerce görev neden ticari hazırlığa dönüşmedi?**
- Son 48 saatte en çok üretilen görevler: CAKISMA 1826, TEKRAR 1392, ONELEME 1117, CALISMA 406.
  - Jev görevleri tek seferlik bir geriye dönük doldurmaydı (1497 ilke + 329 yöntem = 1826,
    her öğe bir kez) ve toplam nakit maliyeti ≈ CHF 1.78.
  - Bunlar bilgi temizliğiydi, ticari hazırlık değil.
- Teklif taslağı sıfır değil: `TASK-TEKLIF-TASLAK-001` tamamlandı, SSD'de
  `dokumente/teklif-taslaklari/2026-11-11-teklif-taslaklari.md` var. Ama girişim kaydına
  bağlanmadığı için panel "0" gösteriyor.

**S5 — Odak kararları neden kuyruğa yansımıyor?**
- MENTIS iki odak kaydında da kendisi söyledi:
  - 13.11 03:30: "Öğrenme hacmini artırmak bırakılacak".
  - 13.11 19:02: "Genel öğrenme hacmi bırakılacak… 1148 ilkeden yalnız 25'i işte anıldı".
- Ama odak kaydı yalnızca bir kayıt; üreticiler (`gen_ogrenme_gunluk`) onu okumuyor.
  Kuyruk aynı hızla öğrenme üretmeye devam etti.

**S6 — Claude ve Codex nasıl daha verimli kullanılır?**
- Başarı tablosu (`mentis model basari`):
  - web araştırması %80, doğruluk denetimi %86. Başarısızlıkların çoğu limit kaynaklı.
  - strateji %50, girişim değerlendirmesi %100.
- Darboğaz web erişimli kota. Codex kafeste çalıştığı için web erişimi yok.
- Bu yüzden keşif şöyle akmalı:
  1. Fetch Gateway kodu (ücretsiz),
  2. Jev etiketi (kuruş),
  3. Codex, çekilmiş PUBLIC metinden problem kartı yazar,
  4. Claude yalnız en iyi birkaç kartı doğrular ve CONFIDENTIAL adımları yürütür.
- Kullanıcının doğrudan komutları şu an MENTIS'in kendi günlük Claude payına takılıyor.

**S7 — Hangi modüller geliştirilmeli, hangi yeni bileşenler gerekli?** Bölüm 2.

**S8 — Hangi sırayla?** Bölüm 3.

## 2. Finans kayıtları (CHF 53.81'in gerçek dökümü)

| Sınıf | Tutar | Anlamı |
|---|---|---|
| Abonelik muhasebesi (Claude, liste fiyatı) | 30.14 | Nakit çıkışı değil; aboneliğin kullanım payı |
| İşlenmemiş çağrı (limit, yeniden başlatma, disk) | 21.89 | Yanıt gelmedi; "gerçekleşmiş sayıldı" kuralıyla yazıldı (ADR-098) |
| Jev (gerçek nakit) | 1.78 | Rappen yuvarlaması (ADR-100) öncesi şişik |

- Gerçek cepten çıkan para ≈ CHF 1.78. Defter **değiştirilmez** (append-only).
- Ayrım yalnızca raporlamada yapılır.
- **Kullanıcı kararı:** CHF 300 tavanına hangi sınıf sayılır? Bugün üçü birden sayılıyor.
  Bu bir dokunulmazın yorumu olduğu için değiştirmiyorum ve soruyorum.

## 3. Plan (sıra, kabul ölçütü, risk)

| # | İş | Kabul ölçütü | Risk / maliyet |
|---|---|---|---|
| 1 | Kullanıcı komutları (`mentis yap`, emir) MENTIS'in kendi günlük Claude payından muaf; gerçek hesap duraklaması yine geçerli | Pay doluyken kullanıcı komutu claim edilir (test) | Düşük; Claude kullanımı artabilir |
| 2 | Odak → kuyruk: odak kaydının evresi sabit dağıtım profillerinden birini seçer (öğrenme notu/saat, otomatik dalga açma). Tavanları ve izinleri **yükseltemez** | Evre "sına/uygula" iken yeni dalga açılmaz, not hacmi düşer; tavan üstü istek yok sayılır (test) | Orta; öğrenme yavaşlar (kullanıcının son mesajı ve MENTIS'in odağı bunu istiyor) |
| 3 | Finans ayrımı: Kazanç İstasyonu ve özet; nakit / abonelik muhasebesi / işlenmemiş ayrı; tahmin, gerçek, güven ve varsayım ayrı | 53.81 = 30.14 + 21.89 + 1.78 panelde görünür | Düşük |
| 4 | Girişim kayıtları: kanonik kayıt + takma ad (silme yok); ret nedeni sınıfı (`kanit_yok` ≠ `olumsuz_kanit`, `kapsam_disi`, `teslim_edilemez`, `kullanici_reddi`); teklif taslağının girişime bağlanması | Mükerrer girişim 0; her DURDURULDU kaydının sınıflı nedeni var | Düşük; tek göç (disk ~450 MB anlık görüntü → hemen SSD'ye) |
| 5 | Problem-önce keşif: 1. aşama yalnız PUBLIC girdilerle (radar, raporlar, yöntemler; profil yok) fırsat üretir; 2. aşama profil uyumu + yetenek açığı listesi çıkarır. Ön sıralamadaki "profile eşlenemiyor → at" kuralı teklif aşamasına taşınır. I-27'ye dokunulmaz: kesin vaat teklifi hâlâ teslim kanıtı ister | Yeni önerilerin ≥%50'sinin ana kanıtı profil dışı; elenen aday "değeri ölçülmeden" atılmaz | Orta; Codex'le yapılırsa Claude maliyeti düşük |
| 6 | Codex kafesi sertleştirme: süreç başlatma (exec) açıkça yasak (bugün yalnız iç sandbox hatasıyla engelleniyor); Keychain ve TMPDIR erişim denemesi; işaret dosyası denemesi her servis başlangıcında kanarya olarak koşar, sızıntıda sağlayıcı kapanır | Kanarya testleri geçer; sızıntı simülasyonunda sağlayıcı devre dışı | Düşük |
| 7 | Yedekten geri yükleme tatbikatı: son yedek SSD'de geçici bir ev dizinine açılır, tablo sayıları canlıyla karşılaştırılır | Sayılar tutar; gerçek ev dizinine dokunulmaz | Düşük; disk SSD'de |
| 8 | Değerli fırsatlar için iç hazırlık paketi (gönderilmez): teklif taslağı, birim ekonomisi, rakip/fiyat karşılaştırması, sentetik demo | En iyi 3 fırsatta paket var; dış gönderim 0 | Düşük; Codex |
| 9 | Kullanıcı onayı gerekenler: radar izni (`tools/radar_izni.sh`), ek kodla-çekilen kaynaklar (TED, HN Algolia "Ask HN: who wants", Reddit RSS), CHF 300 tavan yorumu, dış iletişim kanalı/ülke | — | Kullanıcı |

**Bilinçli daraltma.** Kalan %70 kanal videosu otomatik paketlenmez.
- Açılmış ilk dalgalar bitirilir.
- Codex kapasitesi keşif sentezine, beceri sınamalarına ve hazırlık paketlerine yönelir.
- Bu, notlar için "Codex sürekli" kararını daraltır. Gerekçe: kullanıcının son mesajı ve
  MENTIS'in kendi iki odak kaydı.
- Geri almak tek komut: `mentis calis dalga`.

**Ölçütler (haftalık):**
- iş ilanı dışı kaynaktan gelen aday payı;
- iki bağımsız kaynakta ödeme kanıtı olan problem kartı sayısı;
- hazırlık paketi olan fırsat sayısı;
- mükerrer girişim sayısı (hedef 0);
- kullanıcı komutunun bekleme süresi;
- geri yükleme tatbikatı (geçti/kaldı);
- gerçek nakit ile abonelik payının ayrı izlenmesi.

**MENTIS'e danışma.** Bu plan MENTIS'in kendi odak kayıtlarındaki tespitlerle uyumlu (öğrenme
hacmini kes, tek girişime odaklan). Plan hakkında MENTIS'e ayrıca soru sorulmadı, çünkü Claude
payı dolu. Madde 1 bitince tek bir `mentis yap` çağrısıyla görüşü alınacak.
