"""Kurulu bir MENTIS ortamı (test): gerçek kurulum yolu + yazılım anahtarlı onay cihazı.

Üretim kodunda test arka kapısı yoktur: izinler ve araçlar burada da imzalı R4 onayıyla yazılır.
"""
from __future__ import annotations

import base64
import os
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from kernel import bootstrap, content
from kernel import contracts as C
from kernel.capability_factory import tools
from kernel.gateways.action import ActionGateway
from kernel.gateways.fetch import FetchGateway
from kernel.gateways.model import ModelGateway
from kernel.guardian import approval, control
from kernel.guardian.keys import FileKeyStore, Keys
from kernel.memory import Memory
from kernel.pulse import Pulse
from kernel.storage import connect
from tests.fake_provider import adapters as fake
from tests.helpers import task_record


class SoftwareSigner:
    """Sahte kimlik sağlayıcı: P-256 yazılım anahtarı. presence_bound, cihaz kaydındaki beyanıdır."""

    def __init__(self, device_id="test-mac", presence_bound=True, kind="LOCAL_SOFTWARE"):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.device_id, self.presence_bound, self.kind = device_id, presence_bound, kind

    def device(self) -> dict:
        pem = self.key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        return {"device_id": self.device_id, "kind": self.kind, "public_key_pem": pem, "presence_bound": self.presence_bound}

    def sign(self, template: dict) -> dict:
        sig = self.key.sign(approval.signing_bytes(template), ec.ECDSA(hashes.SHA256()))
        return {**template, "signature": base64.b64encode(sig).decode()}


class Env:
    def __init__(self, home: Path, clock, *, with_fakes=True, profile="STRICT"):
        self.home, self.clock = Path(home), clock
        self.signer = SoftwareSigner(presence_bound=profile == "STRICT")       # özerk kipte cihaz anahtarı kimlik doğrulamasızdır
        self.store = FileKeyStore(self.home / "root.key")
        self.recovery_key = bootstrap.init(self.home, self.store, clock, device=self.signer.device(), profile=profile)
        self.db = self.home / "control.db"
        self.conn = connect(self.db)
        self.keys = Keys(self.conn, clock, self.store)
        self.pulse = Pulse(self.conn, clock, lease_ttl_ms=60_000)
        self.gw = ActionGateway(self.conn, clock, self.keys, self.pulse, self.home)
        self.model = ModelGateway(self.conn, clock, self.keys, self.pulse, self.home)
        self.fetch = FetchGateway(self.conn, clock, self.keys, self.pulse, self.home)
        self.memory = Memory(self.conn, clock, self.keys, self.home)
        self.fp_dir = self.home / "fake_provider"
        os.environ["MENTIS_FAKE_PROVIDER_DIR"] = str(self.fp_dir)
        from tests.helpers import DEMO_GOALS, demo_goal
        for dom, gid in DEMO_GOALS.items():                    # test ortamının hedefleri; gerçek kurulumda hedefi kullanıcı kaydeder
            self.control("goal.register", {"record": demo_goal(gid, dom)})
        if with_fakes:
            for a in fake.ADAPTERS:
                tools.ADAPTERS[a.tool_id] = a
            for m in fake.MANIFESTS:
                self.control("tool.register", {"record": m})

    def proc_env(self) -> dict:
        pem = self.home / "test-signer.pem"
        if not pem.exists():
            pem.write_bytes(self.signer.key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                          serialization.NoEncryption()))
        return {"MENTIS_KEYSTORE_FILE": str(self.store.path), "MENTIS_FAKE_PROVIDER_DIR": str(self.fp_dir),
                "MENTIS_EXTRA_ADAPTERS": "tests.fake_provider.adapters", "MENTIS_TEST_SIGNER_KEY": str(pem),
                "MENTIS_TEST_DEVICE_ID": self.signer.device_id,
                **{k: os.environ[k] for k in ("MENTIS_MIN_FREE_BYTES", "MENTIS_READONLY_BELOW_BYTES", "MENTIS_KAYNAK_OLCUM") if k in os.environ}}
                # alt süreç de makinenin gerçek boş alanından/takasından bağımsız (21.11: disk 3,9 GiB iken KRITIK yüzünden iki test zaman aşımına düştü)

    # ---- kullanıcı işlemleri (imzalı) ----
    def control(self, kind: str, payload: dict, signer=None) -> str:
        ch = control.request(self.conn, self.clock, kind, payload, requested_by="user")
        s = signer or self.signer
        control.apply(self.conn, self.clock, ch["change_id"], s.sign(control.template(self.conn, self.clock, ch["change_id"], s.device_id)))
        return ch["change_id"]

    def permission(self, pid="PERM-TEST", **over) -> dict:
        rec = C.load_yaml(C.CONTRACTS / "examples/permission.yaml")
        rec.update(permission_id=pid, subject={"domain": "CORE", "roles": ["sample_agent"], "goal_ids": ["GOAL-CORE-DEMO"]},
                   resource={"provider": "fake_provider", "account_ref": "acct-1", "resource_types": ["contact", "payee", "note", "company"],
                             "targets": ["contact:*", "payee:*", "note:*", "company:*"]},
                   actions_allowed=["send_message", "transfer_money", "write_note", "read"], actions_denied=[],
                   data={"maximum_sensitivity": "CONFIDENTIAL", "purpose": "test", "external_transfer": True},
                   limits={"calls_per_day": 1000, "total_cost_chf": 100, "concurrency": 50, "auto_risk_ceiling": "R2"},
                   validity={"from": self.clock.iso(self.clock.now_ms() - 1000), "until": self.clock.iso(self.clock.now_ms() + 30 * 86_400_000),
                             "revocable": True, "require_recheck": True})
        for k, v in over.items():
            if isinstance(v, dict) and isinstance(rec.get(k), dict):
                rec[k] = {**rec[k], **v}
            else:
                rec[k] = v
        return rec

    def grant(self, pid="PERM-TEST", **over) -> dict:
        rec = self.permission(pid, **over)
        self.control("permission.grant", {"record": rec})
        return rec

    # ---- içerik / model ----
    def item(self, text, cls="INTERNAL", *, domain="CORE", project="PRJ-DEMO", origin="USER", trusted=True, ref="test") -> str:
        return content.put(self.conn, self.clock, self.keys, text, data_class=cls, domain=domain, project_id=project, origin=origin,
                           trusted=trusted, source_ref=ref)

    def model_setup(self, *provider_records, grant=True):
        from tests import fake_model
        recs = provider_records or (fake_model.provider_record(),)
        fakes = fake_model.install(*[r["provider_id"] for r in recs])
        for r in recs:
            self.control("model_provider.register", {"record": r})
            if grant:
                self.grant(f"PERM-MODEL-{r['provider_id'].upper().replace('_', '-')}",
                           resource={"provider": r["provider_id"], "account_ref": r["account_ref"], "resource_types": ["model"], "targets": ["model:*"]},
                           actions_allowed=["model_call"])
        return fakes

    def remember(self, text, subject="konu", *, cls="INTERNAL", domain="CORE", project="PRJ-DEMO", claim="OBSERVATION", kind="FACT",
                 actor="user", origin="USER", src_text=None, **kw) -> dict:
        src = kw.pop("source_item_id", None) or self.item(src_text or f"kaynak: {text}", cls, domain=domain, project=project, origin=origin,
                                                         trusted=origin == "USER")
        return self.memory.remember(domain=domain, project_id=project, data_class=cls, claim_type=claim, kind=kind, subject_key=subject,
                                    text=text, source_item_id=src, actor=actor, **kw)

    def source(self, host, source_id="SRC-TEST", **over) -> dict:
        rec = C.load_yaml(C.CONTRACTS / "examples/source.yaml")
        rec.update(source_id=source_id, scheme="http", allowed_hosts=[host], path_prefixes=["/v1/"], usage_terms_ref="test-terms",
                   personal_data_basis="NO_PERSONAL_DATA", rate_limit_per_minute=60, cost_model={"unit": "per_request", "estimate_chf": 0},
                   retention_allowed=True, redistribution_allowed=False, reliability="HIGH", owner_scope={"domain": "CORE", "project_id": None},
                   last_verified_at=self.clock.iso(self.clock.now_ms() - 1000), next_review_at=self.clock.iso(self.clock.now_ms() + 30 * 86_400_000),
                   status="APPROVED_FOR_SCOPE")
        rec.update(over)
        return rec

    def source_setup(self, host, source_id="SRC-TEST", grant=True, **over) -> dict:
        rec = self.source(host, source_id, **over)
        self.control("source.register", {"record": rec})
        if grant:
            self.grant(f"PERM-FETCH-{source_id[4:]}", resource={"provider": source_id, "account_ref": "public", "resource_types": ["web_source"],
                                                               "targets": ["web:*"]}, actions_allowed=["fetch"])
        return rec

    def get(self, tid, tok, url, *, key="f1", worker="w1", source_id="SRC-TEST"):
        return self.fetch.get(task_id=tid, worker_id=worker, token=tok, logical_key=key, source_id=source_id, url=url)

    def ask(self, tid, tok, *items, key="m1", worker="w1", instruction="Özetle.", **kw):
        return self.model.request(task_id=tid, worker_id=worker, token=tok, logical_key=key, purpose="test", instruction=instruction,
                                  item_ids=list(items), **kw)

    # ---- görev / eylem ----
    def running_task(self, worker="w1", **over) -> tuple[str, int]:
        over.setdefault("requested_effects", ["send_message", "transfer_money", "write_note", "read", "write_project_file", "model_call", "fetch"])
        over.setdefault("evidence_required", ["action_receipt"])
        over.setdefault("success_criteria", {"evaluator": "action_receipt_evaluator", "rule": "eylem makbuzu doğrulanır"})
        agent = over.pop("agent_id", "sample_agent")
        rec = self.pulse.create_task(task_record(**over), agent_id=agent, actor="user")
        tid = rec["task_id"]
        self.pulse.transition(tid, "PLANNED", actor="orchestrator", system=True)
        self.pulse.transition(tid, "READY", actor="orchestrator", system=True)
        tok = self.pulse.acquire_lease(tid, worker)
        self.pulse.transition(tid, "RUNNING", actor=f"worker:{worker}", worker_id=worker, token=tok)
        return tid, tok

    def propose(self, tid, tok, tool="fake.send", *, target="contact:alice", target_type="contact", key="k1", worker="w1",
                account="acct-1", hint=None, data_class="INTERNAL", **payload):
        consent = payload.pop("consent", True)
        p = {"target": target, "target_type": target_type, "data_class": data_class, **payload}
        if target is None:
            p.pop("target"), p.pop("target_type")
        if tool.startswith("fake.send"):                     # dışa iletişim: izin kanıtı + ülke/kanal politikası gerekir (I-22)
            p = {"channel": "email", "purpose": "test", "country": "CH", **p}
            if consent:
                self.consent(*(p.get("recipients") or [target]), channel=p["channel"], purpose=p["purpose"], country=p["country"])
        return self.gw.propose(task_id=tid, worker_id=worker, token=tok, tool=tool, payload=p, logical_key=key,
                               target_ref=target, external_account_ref=account, risk_hint=hint)

    def consent(self, *contacts, channel="email", purpose="test", country="CH"):
        from kernel.guardian import outreach
        if not self.conn.execute("SELECT 1 FROM compliance_policies WHERE country=? AND channel=?", (country, channel)).fetchone():
            self.control("compliance.record", {"country": country, "channel": channel, "allowed": True, "rule_summary": "test politikası",
                                               "source_ref": "test-kaynak", "review_after_days": 365})
        for c in contacts:
            if c and not self.conn.execute("SELECT 1 FROM contact_permissions WHERE contact_ref=? AND channel=? AND purpose=? AND withdrawn_ms IS NULL",
                                           (c, channel, purpose)).fetchone():
                outreach.record_contact_permission(self.conn, self.clock, contact_ref=c, channel=channel, purpose=purpose, basis="OPT_IN",
                                                   evidence_item_id=self.item(f"izin kanıtı: {c}", "INTERNAL", project=None), actor="user")

    def approve(self, action_id, signer=None, mutate=None):
        s = signer or self.signer
        t = self.gw.approval_template(action_id, s.device_id)
        if mutate:
            mutate(t)
        return self.gw.approve(action_id, s.sign(t))

    def reclaim(self, tid, worker="w1") -> int:
        """Onaydan sonra görev READY'dir: işçi yeniden alır."""
        c = self.pulse.claim_next(worker)
        assert c and c["task_id"] == tid, c
        return c["token"]
