# ADR-153: Günlük çalışma disk eşikleri ve salt okuma koruması

**Durum:** KARAR (kullanıcı, 21.11.2026; canlıya alma ayrı onayla)

## Bağlam
- Dosya silinmeyecek, Mac yeniden başlatılamıyor; iç diskte boş alan 2–14 GiB arasında dalgalanıyor. Neden MENTIS değil: macOS güncelleme hazırlığı ve takas.
- Eski eşikler (BASKI 20, KRITIK 15, bekçi 3 GiB) geçiş eşiğine göre seçilmişti. Bu yüzden MENTIS günlerce KRITIK'te kaldı; KASIF ve talep kartları bekledi.
- Ayrıca tam disk riskine karşı yazmayı durduran bir koruma yoktu.

## Ölçüm (21.11.2026, geçiş hariç, yedek dahil)
| Kalem | Değer |
|---|---|
| `control.db` büyümesi | ~0,03 GiB/gün (608 → 637 MB, 20–21.11) |
| `patchwork/` | ~0,005 GiB/gün |
| Codex oturum kayıtları (`~/.codex`) | ≤0,02 GiB/gün (kullanıcının kendi kullanımı dahil olabilir) |
| Günlük dosyaları | <1 MB |
| **Kalıcı büyüme toplamı** | **~0,06 GiB/gün** |
| Yedek geçici şifresiz kopyası (iç disk, yedek bitince silinir) | ~0,6 GiB |
| Yedek bellek payı (düz metin + şifreli blob + doğrulama; takas aynı diskte) | ~1,2 GiB (en kötü durum) |
| **Tepe (geçici)** | **~1,9 GiB** |

Model CLI'lerinin geçici dizinleri ölçülmedi; boş çalışma dizini kullanıyorlar ve sonra temizleniyorlar.

## Karar
| Eşik | Önce | Şimdi |
|---|---|---|
| BASKI | 20 GiB | **10 GiB** |
| KRITIK | 15 GiB | **6 GiB** |
| Disk bekçisi (yeni iş yok) | 3 GiB | **2,5 GiB** |
| Salt okuma: giriş | — | **< 1,5 GiB** |
| Salt okuma: çıkış | — | **> 3 GiB** |
| Kendiliğinden yedek ön koşulu | — | boş ≥ 3 × veritabanı + 1,5 GiB |
| Geçiş (dağıtım) betikleri | 15 GiB | **15 GiB (değişmedi)** |

- **Sıra zorunlu:** taban < bekçi ≤ dönüş < KRITIK < BASKI. `kaynak-esikleri.json` sırayı bozarsa disk eşikleri varsayılana döner.
- **Tek ölçüm işlevi:** `kernel/disk.free_bytes` (statvfs f_bavail × f_frsize).

## Salt okuma kipi
- **Döngü:** çekirdek hiçbir şey yazmaz; süpürme, ritim ve yedek de durur.
- **RPC:** her çağrı `salt_okuma` yanıtını alır. İstemci (`kernel/rpc.py`) bunu geçici erişilemezlik (`Unreachable`) sayar. İşçi görevi düşürmez; kontrol süreci yokmuş gibi bekler.
- **Görevler:** lease kendiliğinden dolar. Dönüşteki ilk süpürmede görev sıraya döner; boşta kurtarma sayacına en çok 1 eklenir (sınır 5).
- **Kayıt:** giriş ve çıkış birer kez kaydedilir (`audit_log` kind `disk.readonly`, `meta.disk_readonly`). Giriş kaydı yazılamasa da koruma devreye girer.
- **Açılış:** boş alan tabanın altındaysa kurtarma yazılarından önce, yazmadan bekler; > 3 GiB olunca sürer.
- **Yürüyen çağrılar:** daha önce başlamış bir çağrının yanıtı (ör. model maliyeti) yazılmaya devam eder, böylece tüketim sıfır sayılmaz. Disk yine de dolarsa mevcut kurtarma çağrıyı UNKNOWN yapar ve tahmini maliyeti gerçekleşmiş sayar.

## Kapsam dışı
- Kullanıcının veritabanını doğrudan açan CLI komutları engellenmez; kullanıcı emri bekletilmez.
- Panel sunucusu ve günlük dosyaları da kapsam dışında.
- Şema değişmez (43).
