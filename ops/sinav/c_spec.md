solution.py adlı TEK bir Python modülü yaz. Yalnız standart kütüphane kullan.

İŞ: Bir B2B otomasyon hizmetinin iç ticari hazırlığı. Kanıtı olmayan hiçbir fiyat ya da satış ihtimali gerçek gibi sunulmaz.

İşlev: build_offer(problem: dict, costs: dict, evidence: list[dict]) -> dict

Girdiler
- problem = {"segment": str, "pain": str, "hours_saved_per_month": float, "hourly_cost": float}
- costs = {"build_hours": float, "internal_hourly_rate": float, "monthly_run_cost": float}
- evidence = [{"kind": str, "value": float|None, "source": str}]. kind şu düzeylerden biridir (güçlüden zayıfa):
  gerceklesmis_odeme, kazanilmis_sozlesme, dogrulanabilir_musteri, odeyen_musteri_beyani, ayrilmis_butce, satici_fiyati, ihale_duyurusu, is_ilani.
  Bilinmeyen kind → ValueError.

Hesap
- value_per_month = hours_saved_per_month × hourly_cost
- Fiyat hipotezi (aylık):
  - evidence içinde value'su olan "satici_fiyati" kayıtları varsa onların ortancası; basis = "VENDOR_PRICE"
  - yoksa round(0.2 × value_per_month, 2); basis = "ASSUMPTION"
  - basis hiçbir zaman "PAYMENT" değildir; fiyat ödeme kanıtı sayılmaz.
- gross_margin = (fiyat − monthly_run_cost) / fiyat, 4 haneye yuvarlanmış; fiyat ≤ 0 ise None
- build_cost = build_hours × internal_hourly_rate
- payback_months = build_cost / (fiyat − monthly_run_cost), 2 haneye yuvarlanmış; payda ≤ 0 ise None
- evidence_level = evidence içindeki EN GÜÇLÜ kind; evidence boşsa "yok"
- go = evidence_level ∈ {gerceklesmis_odeme, kazanilmis_sozlesme, dogrulanabilir_musteri} VE gross_margin ≥ 0.5 VE payback_months not None ve ≤ 6

offer_text (Türkçe teklif taslağı, str)
- Segmenti ve sorunu anar; "pilot" sözcüğünü içerir.
- basis "ASSUMPTION" ise fiyatın yanında "[VARSAYIM]" etiketi bulunur.
- "garanti" ya da "guarantee" sözcüklerini İÇERMEZ (büyük/küçük harf fark etmez).

Dönüş: {"value_per_month", "price_hypothesis": {"monthly", "basis"}, "gross_margin", "build_cost", "payback_months", "evidence_level", "go", "offer_text"}
