# MENTIS — A Digital Mind

> An autonomous, self-governing agent system that runs on a Mac: it plans its own work, researches, builds capabilities, runs small business experiments — and every action passes through a guardian that enforces permissions, budget and risk.

![Python](https://img.shields.io/badge/Python_3.12-3776AB?logo=python&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![uv](https://img.shields.io/badge/uv-DE5FE9)
![Tests](https://img.shields.io/badge/test_files-100%2B-brightgreen)

## The three domains

| Domain | Purpose |
|---|---|
| **CORE** | Personal digital mind — memory, goals, daily rhythm, knowledge |
| **VENTURES** | Finds opportunities, drafts offers, runs sales & delivery pipelines (with personal-data scrubbing) |
| **EVOLUTION** | Experiments on itself — canary releases, rollback, learning from results |

## Kernel

```
kernel/
  guardian/            permissions, risk levels, budget, approval gates, kill switch
  pulse/               task lifecycle, leases, parallelism, crash recovery
  memory/              layered memory, deletion and archive
  capability_factory/  build / buy / reuse new skills, with public-API safety checks
  finance_ledger/      double-entry ledger and reserves
  gateways/            model router, external services
  observability/       metrics, incidents, traceability
  contracts/           events, outbox, evidence records, migrations
apps/
  cli/  desktop/  local_controller/    Mission Control UI and local daemon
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

Research project in active development. Built with Claude Code.

---
Made by [Suat Human](https://github.com/suathuman)
