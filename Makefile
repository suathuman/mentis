# Yerel CI (ADR-047). Uzak CI yok: "GitHub'a push yok" kuralı.
PY := .venv/bin/python
.PHONY: check spec lint test hooks
check: spec lint test
spec:
	$(PY) tools/check_spec.py
lint:
	.venv/bin/ruff check .
test:
	$(PY) -m pytest
hooks:
	cp tools/pre-commit.sh .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit

ilerleme:   ## ilerleme ekranını başlat ve tarayıcıda aç (http://127.0.0.1:8765/)
	(nohup $(PY) -m apps.ilerleme.server >/dev/null 2>&1 &) ; sleep 1 ; open http://127.0.0.1:8765/
