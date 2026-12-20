-- Güncellik (plan 13.11.2026 adım 7; ADR-112): yöntemin dayandığı videonun yayın tarihi. Eski yöntem işe 'güncelliğini doğrula' notuyla gider.
ALTER TABLE playbooks ADD COLUMN published TEXT;
