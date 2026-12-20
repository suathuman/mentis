# MENTIS — A Digital Mind

> A research project on a self-governing agent system for a Mac: it is designed to plan its own work, research, build new capabilities and run small, controlled experiments — with every action passing through a guardian that enforces permissions, budget and risk.

![Python](https://img.shields.io/badge/Python_3.12-3776AB?logo=python&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![uv](https://img.shields.io/badge/uv-DE5FE9)
![Tests](https://img.shields.io/badge/test_files-100%2B-brightgreen)

## The three domains

| Domain | Purpose |
|---|---|
| **CORE** | Personal digital mind — focus, ideas, playbooks, retrieval, self-review |
| **VENTURES** | Demand research, product ideas and offer pipeline, with personal-data scrubbing |
| **EVOLUTION** | Controlled self-improvement — sandboxed code patches, benchmarks, A/B tests, weekly review |

## Kernel

```
kernel/
  guardian/            permissions, risk levels, budget, approval gates, kill switch
  pulse/               task lifecycle, leases, parallelism, crash recovery
  memory/              memory store, deletion and archive
  capability_factory/  build / buy / reuse new skills, with public-API safety checks
  finance_ledger/      append-only expense ledger (one entry per budget reservation)
  gateways/            model router, external services
  observability/       metrics and traceability
  contracts/           events, outbox, evidence records, migrations
apps/
  cli/  desktop/  local_controller/    command line, local web UI and local daemon
```

## Design principles

- **Nothing is "done" without evidence** — every module has an evidence level (designed → verified → live).
- **Guardian is the final authority** — no code path can act outside its permission and budget limits.
- **Architecture Decision Records** — 110+ ADRs in `docs/adr/` document every major decision.
- **Test gates** — 45 acceptance gates (G01–G45) and 100+ test files.

## Getting started

```bash
uv sync
make check     # lint + tests
```

Full specification (Turkish): [`README.tr.md`](README.tr.md) and `docs/`.

## Status

Research project in active development — a specification plus a working kernel with tests, not a finished product. Documentation is written in Turkish.

---
Made by [Suat Human](https://github.com/suathuman)

<sub>Developed with the support of Claude Code.</sub>
