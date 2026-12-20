"""Yama önerisi hattı (MBS-005 §4): MENTIS'in kendi deposu için yama ÖNERMESİ — uygulaması değil.

Mevcut teslimat hattının (kernel/delivery.py, ADR-066/089) depo kipidir
yeni bir mimari değildir:
1. Anlık kopya: yalnız Git'te izlenen dosyalar `git archive` ile salt-okunur bir kopyaya çıkarılır. Çözüm ya da teşhis içerebilecek
   notlar (docs/notlar/, ilerleme/, plan belgeleri) kopyaya girmez
   sır taraması bulgu verirse kopya hiç kullanılmaz.
2. Bağlam: model önce dosya dizininden (yol + üst düzey tanım adları) ilgili dosyaları seçer
seçilen dosyaların içeriği deterministik
   kodla, bütçe sınırında veriye konur. Model dosya sistemine, canlı veritabanına, anahtarlara ya da ana Git ağacına erişmez.
3. Yama: model değiştirdiği dosyaların TAM hâlini teslimat paket biçiminde ("# dosya: <yol>") yazar
isterse yeni test ekler
   (yalnız `tests/test_oz_*.py`). Mevcut testler, conftest, sözleşmeler, göçler ve proje ayarları değiştirilemez.
4. Değerlendirme: kopyanın geçici bir kopyasında, teslimat hattının sandbox'ında (ağsız; MENTIS ev dizini ve kullanıcı klasörleri
   okunamaz
   yalnız çalışma dizinine yazılır), kanarya geçtikten sonra: modelin testleri, görünür ilgili testler ve modelin HİÇ
   görmediği bağımsız kabul testleri koşar. Aynı testler yamasız kopyada da koşar (karşılaştırma ve süre).
5. Sonuç bir ÖNERİDİR: hiçbir yere uygulanmaz. Kabul, kullanıcı onayıyla olağan birleştirme yolundan
geri dönüş `git revert`.
`kernel/` ve `tests/` öz değişim hattında (selfchange) korunmaya devam eder
bu hat o korumayı gevşetmez.
"""
from __future__ import annotations

import ast
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from kernel import delivery

EXCLUDE = ("docs/notlar/", "ilerleme/", "docs/plan-", ".venv/")      # teşhis/rapor içerebilir: çözüm modele sızmasın
TARGETS = ("kernel/", "domains/", "workers/", "apps/", "tools/")     # yamanın değiştirebileceği kod
NEW_TEST = re.compile(r"^tests/test_oz_[a-z0-9_]{1,60}\.py$")         # modelin ekleyebileceği test
FROZEN = ("tests/", "contracts/", "infrastructure/", "pyproject.toml", "uv.lock", "Makefile", "conftest.py", "domains/evolution/patchwork.py")
SECRET_TEXT = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----\s*\n[A-Za-z0-9+/=]{40,}|\bsk-[A-Za-z0-9_-]{20,}|\bghp_[A-Za-z0-9]{30,}|\bAKIA[0-9A-Z]{16}\b|\bxox[abprs]-[A-Za-z0-9-]{10,}")
PLACEHOLDER = re.compile(r"abcdefghij|0123456789|x{12,}|a{12,}", re.I)   # test fikstürlerindeki sahte anahtarlar (alfabe/rakam dizisi)
SECRET_NAME = re.compile(r"(^|/)(\.env(\..*)?|.*\.pem|.*\.p12|id_rsa.*|.*\.key)$")
INDEX_DIRS = ("kernel/", "domains/", "workers/", "apps/", "tools/", "tests/")
CONTEXT_BUDGET = 150_000
MAX_FILES = 8


class PatchError(Exception):
    pass


def _git(repo: Path, *args: str) -> bytes:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, env=env)
    if r.returncode:
        raise PatchError(f"git {args[0]}: {r.stderr.decode(errors='replace')[:200]}")
    return r.stdout


def snapshot(repo: Path, rev: str, dest: Path) -> dict:
    """İzlenen dosyalardan sırsız, notsuz anlık kopya. `dest` var olmamalı (üzerine yazılmaz)."""
    if dest.exists():
        raise PatchError(f"hedef zaten var: {dest}")
    sha = _git(repo, "rev-parse", f"{rev}^{{commit}}").decode().strip()
    dest.mkdir(parents=True)
    subprocess.run(["tar", "-x", "-C", str(dest)], input=_git(repo, "archive", sha), check=True)
    excluded, secrets = [], []
    for p in sorted(dest.rglob("*")):
        rel = p.relative_to(dest).as_posix()
        if p.is_file() and (rel.startswith(EXCLUDE) or rel == "CLAUDE.md"):
            excluded.append(rel)
            p.unlink()
            continue
        if p.is_file():
            if SECRET_NAME.search(rel):
                secrets.append(rel)
            elif p.stat().st_size < 2_000_000 and any(not PLACEHOLDER.search(m.group(0)) for m in SECRET_TEXT.finditer(p.read_text(encoding="utf-8", errors="ignore"))):
                secrets.append(rel)
    if secrets:
        shutil.rmtree(dest)
        raise PatchError("sır taraması bulgu verdi; kopya silindi: " + ", ".join(secrets[:10]))
    for p in dest.rglob("*"):
        if p.is_file():
            p.chmod(0o444)                                            # salt-okunur
    m = {"rev": sha, "files": sum(1 for p in dest.rglob("*") if p.is_file()), "excluded": excluded, "secret_scan": "temiz"}
    (dest.parent / f"{dest.name}.manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    return m


def file_index(snap: Path) -> str:
    """Modelin dosya seçmesi için dizin: yol + üst düzey sınıf/fonksiyon adları (içerik değil)."""
    rows = []
    for p in sorted(snap.rglob("*.py")):
        rel = p.relative_to(snap).as_posix()
        if not rel.startswith(INDEX_DIRS):
            continue
        try:
            names = [n.name for n in ast.parse(p.read_text(encoding="utf-8")).body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        except SyntaxError:
            names = []
        rows.append(f"{rel}: {', '.join(names[:40])}")
    return "\n".join(rows)


_PATH = re.compile(r"(?<![\w/.-])((?:kernel|domains|workers|apps|tools|tests)/[\w/.-]+\.py)\b")


def chosen_paths(model_text: str, snap: Path) -> list[str]:
    seen = []
    for rel in _PATH.findall(model_text):
        if rel not in seen and (snap / rel).is_file():
            seen.append(rel)
    return seen[:MAX_FILES]


def context(snap: Path, paths: list[str]) -> str:
    out, used = [], 0
    for rel in paths:
        text = (snap / rel).read_text(encoding="utf-8")
        if used + len(text) > CONTEXT_BUDGET:
            out.append(f"# dosya: {rel}\n(bütçe aşıldı: içerik verilmedi)")
            continue
        used += len(text)
        out.append(f"# dosya: {rel}\n```python\n{text}```")
    return "\n\n".join(out)


PLAN_INSTRUCTION = ("Sen MENTIS'in kendi yazılımını geliştiren mühendisisin. Aşağıda MENTIS'in KENDİ kaydına yazdığı bir sorun ve deponun dosya dizini "
                    "(yol: üst düzey tanımlar) var. Sorunu teşhis etmek ve düzeltmek için okuman gereken en çok {n} dosyayı seç. Her satıra bir yol yaz, "
                    "ardından tek cümle gerekçe. Yalnız dizindeki yolları kullan.")
PATCH_INSTRUCTION = ("Sen MENTIS'in kendi yazılımını geliştiren mühendisisin. Sorun MENTIS'in kendi kaydındandır. Seçtiğin dosyaların içeriği veride. "
                     "Önce kısa bir teşhis yaz (hangi kod yolu, neden). Sonra en küçük doğru düzeltmeyi yap. Mevcut bir dosyayı değiştirmek için her değişiklik ayrı "
                     "bir kod bloğu olsun: ilk satır '# değiştir: <göreli yol>', sonra '<<<<<<< ARA', dosyada TAM bir kez geçen mevcut satırlar, '=======', "
                     "yerine gelecek satırlar, '>>>>>>> YENİ'. Yeni dosyayı tam hâliyle ver: ilk satır '# dosya: <göreli yol>'. Davranışı ve güvenlik kurallarını (pay, yetki, kota) gevşetme. "
                     "Düzeltmeni sınayan en az bir test ekle: yalnız 'tests/test_oz_<ad>.py' adlı YENİ bir dosya olarak; mevcut testleri değiştirme. "
                     "Testler pytest ile koşar ve tests/conftest.py'deki `env` fikstürünü kullanabilir.")


_EDIT = re.compile(r"^#\s*değiştir:\s*(\S+)\s*\n<<<<<<< ARA\n(.*?)\n=======\n(.*?)\n>>>>>>> YENİ\s*$", re.S | re.M)


def extract_changes(model_text: str, snap: Path) -> tuple[dict[str, str] | None, str | None]:
    """Modelin yanıtından dosya kümesi: yeni/küçük dosyalar tam hâliyle ("# dosya:"), büyük mevcut dosyalar ara/değiştir bloklarıyla
    ("# değiştir: <yol>" + ARA/YENİ). Her ARA metni dosyada TAM bir kez geçmeli. Hata varsa (None, neden)."""
    files = {}
    for b in re.findall(r"```[a-zA-Z0-9]*\s*\n(.*?)```", model_text, re.S):
        m = _EDIT.match(b.strip("\n"))
        if not m:
            continue
        rel, old, new = m.group(1), m.group(2), m.group(3)
        if not delivery.safe_path(rel) or not (snap / rel).is_file():
            return None, f"değiştirilecek dosya yok ya da yol güvensiz: {rel}"
        cur = files.get(rel, (snap / rel).read_text(encoding="utf-8"))
        if cur.count(old) != 1:
            return None, f"{rel}: ARA metni dosyada {cur.count(old)} kez geçiyor (tam bir kez olmalı)"
        files[rel] = cur.replace(old, new, 1)
    if any(_FILE_HDR_RE.match((b.splitlines() or [""])[0].strip()) for b in re.findall(r"```[a-zA-Z0-9]*\s*\n(.*?)```", model_text, re.S)):
        full = delivery.extract_files(model_text)
        if not full:
            return None, "'# dosya:' blokları güvensiz ya da çok büyük"
        clash = set(full) & set(files)
        if clash:
            return None, "aynı dosya hem tam hem ara/değiştir ile verildi: " + ", ".join(sorted(clash))
        files.update(full)
    return (files, None) if files else (None, "'# dosya:' ya da '# değiştir:' blokları yok")


_FILE_HDR_RE = re.compile(r"^#\s*dosya:\s*(\S+)\s*$")


def check_bundle(snap: Path, files: dict[str, str], hidden_names: set[str]) -> list[str]:
    bad = []
    for rel in files:
        if NEW_TEST.match(rel):
            if (snap / rel).exists() or Path(rel).name in hidden_names:
                bad.append(rel)
        elif rel.startswith(FROZEN) or not rel.startswith(TARGETS) or not rel.endswith(".py"):
            bad.append(rel)
        elif (m := TEST_TAMPER.search(_added_text(snap, rel, files[rel])) or RAW_TAMPER.search(_added_text(snap, rel, files[rel], raw=True))):   # MBS-013 inceleme: aday kod gizli test sürecinin içinde çalışır;
            bad.append(f"{rel} (test sürecine müdahale: {m.group(0)})")             # çıkış kodunu ya da özet satırını sahteleyemesin (yalnız EKLENEN satırlar)
    return bad


RAW_TAMPER = re.compile(r"""(__import__|import_module|getattr)\s*\(\s*(\w+\s*,\s*)?['"](os|sys|posix|ctypes|importlib|subprocess|signal|_exit|exec\w*|system)['"]""")


def _added_text(snap: Path, rel: str, text: str, raw: bool = False) -> str:
    """Eklenen satırların KOD belirteçleri (dize ve yorum çıkarılmış; inceleme: yorumdaki 'signal', dizedeki 'exec(' yanlış ret üretiyordu).
    Yalnız girintisi değişen satır eklenmiş sayılmaz. Belirteçlere ayrılamayan metin olduğu gibi denetlenir (başarısızlıkta kapalı)."""
    import io
    import tokenize
    old = {ln.strip() for ln in (snap / rel).read_text(encoding="utf-8").splitlines()} if (snap / rel).exists() else set()
    added = {i for i, ln in enumerate(text.splitlines(), 1) if ln.strip() and ln.strip() not in old}
    if not added:
        return ""
    if raw:                                                             # dize argümanlı biçimler (__import__('os'), getattr(os, '_exit')) için ham satırlar
        return "\n".join(ln for i, ln in enumerate(text.splitlines(), 1) if i in added)
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return "\n".join(ln for i, ln in enumerate(text.splitlines(), 1) if i in added)
    lines: dict[int, list[str]] = {}
    for t in toks:
        if t.type in (tokenize.STRING, tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT):
            continue
        if any(r in added for r in range(t.start[0], t.end[0] + 1)):
            lines.setdefault(t.start[0], []).append(t.string)
    return "\n".join(" ".join(v) for _, v in sorted(lines.items()))


# Üretim koduna (test dosyası olmayan) konamayacak kalıplar: süreçten erken çıkış, çıkışta kanca, pytest iç yapısı, modül tablosu ve standart
# akışın değiştirilmesi. Sezgisel bir süzgeçtir; asıl kapı gizli sonucun sayıları kontrol sürecinin saydığıyla birebir tutmasıdır (evaluate).
TEST_TAMPER = re.compile(r"\bos\s*\.\s*(_exit|write|dup2?|exec\w*|spawn\w*|fork|kill|abort|system|popen)\b|\b_exit\s*\(|\bexecv\w*\b|\bSystemExit\b|"
                         r"\batexit\b|\b_pytest\b|\bpytest\b|\bsys\s*\.\s*(modules|argv|__stdout__|__stderr__)\b|\bsys\s*\.\s*(stdout|stderr)\s*=(?!=)|"
                         r"\bfaulthandler\b|\bsignal\s*\.\s*(signal|alarm|setitimer)\b|\bsys\s*\.\s*exit\b|\bbuiltins\b|"
                         r"__import__\s*\(\s*(os|sys|posix|ctypes|importlib|subprocess|signal)\b|\bimportlib\b|\bctypes\b|\bposix\b|\bsubprocess\b|"
                         r"\bexec\s*\(|\beval\s*\(|\bgetattr\s*\(\s*(os|sys)\b|import\s+(os|sys)\s+as\b|from\s+(os|sys|posix|signal)\s+import\b|\bimport\s+signal\b|junitxml")

# MBS-013 inceleme H1: aday kod gizli test sürecinin içinde çalıştığı için sonucu her zaman sahteleyebilir (açık bir fd'ye "3 passed" yazıp 0 ile çıkmak).
# Bu süzgeç ve JUnit denetimi engeli yükseltir ama kapatamaz. Bu yüzden geçen yama yalnız ÖNERİdir, uygulanmaz ve "inceleme gerekli" işaretlenir.


def diff_stats(snap: Path, files: dict[str, str]) -> dict:
    added = removed = 0
    for rel, text in files.items():
        old = (snap / rel).read_text(encoding="utf-8").splitlines() if (snap / rel).exists() else []
        for ln in difflib.unified_diff(old, text.splitlines(), lineterm="", n=0):
            if ln.startswith("+") and not ln.startswith("+++"):
                added += 1
            elif ln.startswith("-") and not ln.startswith("---"):
                removed += 1
    return {"files": sorted(files), "added": added, "removed": removed}


def unified_patch(snap: Path, files: dict[str, str]) -> str:
    out = []
    for rel, text in sorted(files.items()):
        old = (snap / rel).read_text(encoding="utf-8").splitlines(keepends=True) if (snap / rel).exists() else []
        out += difflib.unified_diff(old, text.splitlines(keepends=True), fromfile=f"a/{rel}" if old else "/dev/null", tofile=f"b/{rel}")
    return "".join(out)


MAX_FILE_BYTES = 256 * 1024 * 1024           # aday kodun yazabileceği en büyük tek dosya
MAX_OPEN_FILES = 512


def _limits(timeout: int):
    """Aday kodun ve açtığı her alt sürecin kaynak sınırı (alt süreçler sınırı devralır): CPU süresi, dosya boyutu, açık dosya sayısı.
    Duvar saati sınırı ayrıca `timeout`tur. Süreç SAYISI sınırı macOS'ta kullanıcı genelidir (canlı MENTIS'i de etkilerdi); konmaz."""
    import resource

    def apply():
        resource.setrlimit(resource.RLIMIT_CPU, (timeout, timeout))
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE_BYTES, MAX_FILE_BYTES))
        resource.setrlimit(resource.RLIMIT_NOFILE, (MAX_OPEN_FILES, MAX_OPEN_FILES))
    return apply


def _junit_counts(path: Path) -> dict | None:
    """pytest'in JUnit dosyasındaki sayılar {tests, failures, errors, skipped}; dosya yoksa ya da okunamazsa None (sahte çıkışta dosya yazılmaz).
    Dosya aday kodun yazabildiği dizindedir: güvenilmeyen veri. XML ayrıştırıcısı kullanılmaz (varlık genişletme saldırıları); yalnız <testsuite>
    öğelerinin sayısal öznitelikleri, boyut sınırıyla okunur."""
    try:
        if path.stat().st_size > 2_000_000:
            return None
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    if "<!ENTITY" in text or "<!DOCTYPE" in text:
        return None
    suites = re.findall(r"<testsuite\b([^>]*)>", text)
    if not suites:
        return None
    out = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for attrs in suites:
        for k in out:
            m = re.search(rf'\b{k}="(\d+)"', attrs)
            out[k] += int(m.group(1)) if m else 0
    return out


def _suite(wrap, work: Path, env: dict, tests: list[str], timeout: int, junit: Path | None = None) -> dict:
    if not tests:
        return {"ran": False}
    t0 = time.monotonic()
    try:
        p = subprocess.run(wrap([sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--no-header", "-o", "addopts=", *tests]
                                + ([f"--junitxml={junit}"] if junit else [])),
                           capture_output=True, text=True, errors="replace", timeout=timeout, cwd=work, env=env, preexec_fn=_limits(timeout))
        out, rc = (p.stdout + "\n" + p.stderr)[-2500:], p.returncode
    except subprocess.TimeoutExpired:
        out, rc = f"zaman aşımı ({timeout} s)", 124
    last = next((ln for ln in reversed(out.strip().splitlines()) if ln.strip()), "")
    res = {"ran": True, "passed": rc == 0, "summary": last[:200], "seconds": round(time.monotonic() - t0, 2), "tail": out.replace(str(work), "<calisma>")}
    if junit is not None:
        res["junit"] = _junit_counts(junit)
    return res


def hidden_expected(hidden: dict[str, str]) -> int | None:
    """Gizli testlerin beklenen öğe sayısı, sandbox DIŞINDA kaynak metinden (AST) sayılır: test_ işlevleri × düz liste parametrize uzunluğu.
    Sayılamıyorsa (parametrize düz liste değil, sınıf içi test, sözdizimi hatası) None: o zaman sayı modele hiç gitmez."""
    total = 0
    for text in hidden.values():
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return None
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
                return None
            if not (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test")):
                continue
            n = 1
            for dec in node.decorator_list:
                if isinstance(dec, ast.Call) and getattr(dec.func, "attr", "") == "parametrize":
                    if len(dec.args) < 2 or not isinstance(dec.args[1], (ast.List, ast.Tuple)):
                        return None
                    n *= len(dec.args[1].elts)
            total += n
    return total


def hidden_kinds(res: dict) -> dict | None:
    """Gizli sonucun türlere ayrılmış sayıları {passed, failed, error}; toplam beklenen öğe sayısını tutmuyorsa None (hidden_numbers ile aynı kural)."""
    s = res.get("summary", "") if isinstance(res, dict) and res.get("ran") else ""
    nums = {k: int(n) for n, k in re.findall(r"(\d+) (passed|failed|error|errors)", s)}
    out = {"passed": nums.get("passed", 0), "failed": nums.get("failed", 0), "error": nums.get("error", 0) + nums.get("errors", 0)}
    exp = res.get("beklenen") if isinstance(res, dict) else None
    return out if nums and isinstance(exp, int) and sum(out.values()) == exp else None


def hidden_numbers(res: dict) -> tuple[int, int] | None:
    """Gizli test sonucunun yalnız sayıları: (geçen, kalan). Pytest özet satırından; ad, kaynak, mesaj okunmaz. Sayı yoksa None.
    MBS-013 inceleme B1: aday kod son satıra keyfî sayı basıp gizli içeriği sayıyla kodlayabilirdi; toplam, kontrol sürecinin saydığı beklenen
    öğe sayısına (res['beklenen']) eşit değilse sonuç yok sayılır."""
    s = res.get("summary", "") if isinstance(res, dict) and res.get("ran") else ""
    nums = {k: int(n) for n, k in re.findall(r"(\d+) (passed|failed|error|errors)", s)}
    if not nums:
        return None
    out = nums.get("passed", 0), nums.get("failed", 0) + nums.get("error", 0) + nums.get("errors", 0)
    exp = res.get("beklenen")
    if not isinstance(exp, int) or sum(out) != exp:
        return None
    return out


def verify_reason(attempt: int, res: dict) -> str:
    """patch.verify denetim kaydının neden metni. Hüküm sınıflaması (autoeng._rejection_kind) bu biçimi okur: tek yerde üretilir."""
    return (f"deneme {attempt} ({res['stage']}): {'bağımsız kabul testleri geçti — öneri yazıldı, uygulanmadı' if res['passed'] else 'geçmedi'}"
            f" — {res['summary'][:200]}")


def hidden_counts(res: dict) -> str:
    """Gizli test sonucunun modele gidebilecek tek biçimi: geçen/kalan sayısı (pytest özet satırından)."""
    n = hidden_numbers(res)
    if n:
        return f"{n[0]} geçti, {n[1]} kaldı"
    summary = str((res or {}).get("summary") or "") if isinstance(res, dict) else ""
    if isinstance(res, dict) and res.get("ran") and res.get("passed") is False and not summary.startswith("zaman aşımı") \
            and re.search(r"\d+ (passed|failed|error|errors)\b|no tests ran", summary):
        return GECMEDI_SAYISIZ                                           # gizli takım koştu ve geçmedi (ör. yama içe aktarmayı bozdu: "1 error"),
    return "sonuç yok (zaman aşımı ya da toplama hatası)"                # ama sayılar beklenen öğe sayısıyla tutmadı: sayı verilmez, sonuç hükümdür


GECMEDI_SAYISIZ = "geçmedi (sayı doğrulanamadı)"


MAX_AUTO_VISIBLE = 4


def auto_visible(snap: Path, files: dict[str, str], hidden_names: set[str], cap: int = MAX_AUTO_VISIBLE) -> list[str]:
    """Şartnamede görünür test yoksa: yamanın değiştirdiği modülleri içe aktaran MEVCUT test dosyaları (kopyadan; basit statik eşleşme, en çok `cap`).
    Gizli testler ve yamanın kendi eklediği testler asla seçilmez. Bunlar görünür testtir: kuyrukları modele gidebilir (gerileme geri bildirimi)."""
    mods = [r[:-3].replace("/", ".").removesuffix(".__init__") for r in sorted(files) if r.endswith(".py") and (snap / r).is_file() and not r.startswith("tests/")]
    if not mods:
        return []
    pats = []
    for m in mods:
        pkg, _, leaf = m.rpartition(".")
        pats.append(re.compile(rf"^\s*(?:from\s+{re.escape(m)}\s+import|import\s+{re.escape(m)}\b|from\s+{re.escape(pkg)}\s+import\s+(?:[^\n(]*\b{re.escape(leaf)}\b|\([^)]*\b{re.escape(leaf)}\b))" if pkg
                               else rf"^\s*(?:from\s+{re.escape(m)}\b|import\s+{re.escape(m)}\b)", re.M))
    out = []
    for f in sorted((snap / "tests").rglob("test_*.py")) if (snap / "tests").is_dir() else []:
        rel = f.relative_to(snap).as_posix()
        if f.name in hidden_names or rel in files or not f.is_file():
            continue
        if any(pt.search(f.read_text(encoding="utf-8", errors="replace")) for pt in pats):
            out.append(rel)
            if len(out) >= cap:
                break
    return out


BEST_JSON, BEST_DIFF = "en-iyi.json", "en-iyi.diff"


def best_update(d: Path, attempt: int, nums: tuple[int, int] | None, diff_text: str) -> dict | None:
    """Görev başına en çok gizli test geçiren aday (eşitlikte önceki kalır). Yalnız sayı ve adayın kendi farkı saklanır; aday UYGULANMAZ,
    öneri sayılmaz (yalnız tam geçen yama öneridir, ADR-142). Dönüş: yürürlükteki en iyi kayıt (yoksa None)."""
    f = d / BEST_JSON
    cur = json.loads(f.read_text()) if f.exists() else None
    if nums is not None and (cur is None or nums[0] > cur["gecen"]):
        cur = {"deneme": attempt, "gecen": nums[0], "kalan": nums[1]}
        (d / BEST_DIFF).write_text(diff_text)
        f.write_text(json.dumps(cur, ensure_ascii=False, indent=1))
    return cur


def best_note(best: dict) -> str:
    return f"önceki en iyi aday: deneme {best['deneme']} (gizli: {best['gecen']} geçti, {best['kalan']} kaldı); bunun üzerine kur, baştan yazma"


def base_note(base: tuple[int, int] | None, cur: tuple[int, int] | None) -> str:
    """Yalnız sayılarla tabanla karşılaştırma; gizli testin adı, kaynağı ya da mesajı yoktur."""
    if base and cur and cur[0] < base[0]:
        return f"bu deneme tabandan kötü (gizli geçen: taban {base[0]}, bu deneme {cur[0]})"
    return ""


def denied_reads(extra: tuple[Path, ...] = ()) -> tuple[Path, ...]:
    """Aday kodun okuyamayacağı yerler: ev klasörünün tamamı (yalnız Python ortamına giden yol açık), /Volumes, /private/tmp.
    Böylece ana Git ağacı, worktree'ler (teşhis notları), gizli testin kopyaları, ~/.ssh, ~/.codex ve diğer projeler okunamaz."""
    keep = Path(os.path.realpath(sys.prefix))                         # .venv: site-packages buradan okunur
    out = [Path("/Volumes"), Path("/private/tmp"), *extra]
    d = Path(os.path.realpath(Path.home()))
    while True:
        try:
            kids = list(d.iterdir())
        except OSError:
            break
        nxt = None
        for k in kids:
            if keep == k or keep.is_relative_to(k):
                nxt = k
            else:
                out.append(k)
        if nxt is None or nxt == keep:
            break
        d = nxt
    return tuple(out)


def _auto_verdict(per: dict, base: dict) -> dict:
    """Otomatik görünür testler yalnız GERİLEME sayılır: tabanda geçen dosya yamayla kalıyorsa kabul düşer. Tabanda zaten kırık olan dosya
    kabulde yok sayılır, modele 'tabanda zaten kırık' diye bildirilir (kuyruğu verilmez). Tabanı ölçülmemiş dosya (önbellek yok) eski kural: kalırsa düşer."""
    broken = sorted(f for f in per if base.get(f) is False)
    reg = sorted(f for f, r in per.items() if f not in broken and r.get("passed") is not True)
    tail = "\n".join(per[f].get("tail", "")[-1200:] for f in reg)
    tail += "".join(f"\n{f}: tabanda zaten kırık (kabulde yok sayıldı)" for f in broken)
    return {"ran": True, "passed": not reg, "broken_on_base": broken, "regressions": reg, "tail": tail,
            "seconds": round(sum(r.get("seconds") or 0 for r in per.values()), 2),
            "summary": f"{len(per)} otomatik dosya: {len(reg)} gerileme, {len(broken)} tabanda zaten kırık"}


def evaluate(home: Path, snap: Path, files: dict[str, str] | None, hidden: dict[str, str], visible: list[str], *, timeout: int = 300,
             extra_denied: tuple[Path, ...] = (), auto_base: dict | None = None, each: bool = False) -> dict:
    """Yamayı (files=None: yamasız taban) kopyanın geçici kopyasında, sandbox'ta sınar. Modelin testleri, görünür testler ve gizli testler ayrı raporlanır."""
    from kernel.capability_factory.admission import CANARY
    from workers.mac_local import sandbox
    files = files or {}
    if auto_base is not None and files and not visible and not each:   # otomatik görünür testlerin TABAN sonucu: görev başına bir kez, dosya başına önbellek
        miss = [v for v in auto_visible(snap, files, set(hidden)) if v not in auto_base]
        if miss:
            b = evaluate(home, snap, None, {}, miss, timeout=timeout, extra_denied=extra_denied, each=True)
            if not b.get("isolation_verified"):
                return b
            for v in miss:                                             # MBS-013 inceleme B4: yalnız KESİN sonuç önbelleğe girer. Zaman aşımı, öldürülen
                r = b["visible_each"][v]                                # süreç ya da sayısız çıktı "tabanda kırık" sayılmaz (gerileme koruması sessizce
                if r.get("passed") is True:                             # kapanmasın); ölçülmemiş kalır ve eski kural (kalırsa düşer) geçerli olur
                    auto_base[v] = True
                elif re.search(r"\d+ (failed|error|errors)\b", str(r.get("summary") or "")) and not str(r.get("summary") or "").startswith("zaman aşımı"):
                    auto_base[v] = False
    env = {"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0", "HOME": "/nonexistent"}
    denied = denied_reads(extra_denied)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "agac"
        shutil.copytree(snap, work)
        for p in work.rglob("*"):
            if p.is_file():
                p.chmod(0o644)
        for rel, text in files.items():
            f = (work / rel).resolve()
            if work.resolve() not in f.parents:
                raise PatchError(f"çalışma dizini dışı: {rel}")
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")

        def wrap(argv):
            return sandbox.wrap(home, argv, extra_denied_reads=denied, write_only=work)
        probe = Path.home() / f".mentis-patch-canary-{os.getpid()}.tmp"
        try:
            c = subprocess.run(wrap([sys.executable, "-B", "-c", CANARY, str(home), "9", str(probe)]), capture_output=True, text=True, timeout=30, cwd=work, env=env)
            canary = json.loads(c.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError, subprocess.SubprocessError):
            canary = {}
        finally:
            probe.unlink(missing_ok=True)
        if not all(canary.get(k) == "blocked" for k in ("network", "dns", "home_read", "user_write")):
            return {"passed": False, "isolation_verified": False, "summary": "yalıtım doğrulanamadı: kod çalıştırılmadı"}
        own = sorted(r for r in files if NEW_TEST.match(r))
        auto = [] if visible or not files else auto_visible(snap, files, set(hidden))
        if each:                                                       # taban ölçümü: her dosya ayrı (önbelleğe dosya başına sonuç yazılır)
            res = {"model_tests": {"ran": False}, "visible": {"ran": False}, "visible_each": {v: _suite(wrap, work, env, [v], timeout) for v in visible}}
        elif auto:                                                     # otomatik görünür: yalnız gerileme sayılır (tabanda geçip yamayla kalan)
            res = {"model_tests": _suite(wrap, work, env, own, timeout)}
            per = {v: _suite(wrap, work, env, [v], timeout) for v in auto}
            res["visible"] = _auto_verdict(per, auto_base or {})
        else:
            res = {"model_tests": _suite(wrap, work, env, own, timeout), "visible": _suite(wrap, work, env, visible, timeout)}
        for name, text in hidden.items():                              # gizli testler modelin testleri ve görünür testler BİTTİKTEN sonra konur:
            (work / "tests" / name).write_text(text, encoding="utf-8")  # çıktısı modele dönen hiçbir kod gizli testi göremez
        jx = work / f".gizli-sonuc-{os.urandom(6).hex()}.xml"
        res["hidden"] = _suite(wrap, work, env, [f"tests/{n}" for n in sorted(hidden)], timeout, junit=jx)
        res["hidden"]["beklenen"] = hidden_expected(hidden)              # sayı kanalı: toplam kontrol sürecinin saydığıyla eşleşmeli (B1)
    exp = res["hidden"].get("beklenen")
    # Gizli kabul yalnız çıkış koduna dayanmaz (aday kod süreçten 0 ile çıkabilir): pytest sayıları kontrol sürecinin saydığı öğe sayısıyla birebir
    # "hepsi geçti" demeli. Sayılamayan gizli takım (beklenen None) hiç geçemez: başarısızlıkta kapalı.
    ju = res["hidden"].get("junit")
    hidden_ok = (res["hidden"].get("passed") is True and isinstance(exp, int) and exp > 0 and hidden_numbers(res["hidden"]) == (exp, 0)
                 and isinstance(ju, dict) and ju == {"tests": exp, "failures": 0, "errors": 0, "skipped": 0})   # özet satırı VE JUnit dosyası tutmalı
    ok = hidden_ok and res["visible"].get("passed", True) is not False and res["model_tests"].get("passed", True) is not False
    return {"passed": ok, "isolation_verified": True, **res, "visible_auto": auto, "visible_base_broken": (res["visible"].get("broken_on_base") or []),
            "summary": evaluation_summary(res)}


def evaluation_summary(res: dict) -> str:
    return f"gizli: {hidden_counts(res['hidden'])} · görünür: {res['visible'].get('summary', '-')} · model testleri: {res['model_tests'].get('summary', 'yok')}"


def propose(complete, problem: str, snap: Path, home: Path, hidden: dict[str, str], visible: list[str], *, max_attempts: int = 3, log=None) -> dict:
    """Zincirin tamamı. `complete(instruction, data) -> metin` Model Gateway üzerinden çağrılmalıdır (bu modül ağ ya da model bilmez).
    Gizli testlerin metni modele hiç verilmez; başarısız denemede yalnız test çıktısının kuyruğu geri bildirim olur (teslimat hattıyla aynı)."""
    log = log or (lambda *a: None)
    base = evaluate(home, snap, None, hidden, visible)
    log("taban", base["summary"])
    plan = complete(PLAN_INSTRUCTION.format(n=MAX_FILES), f"SORUN:\n{problem}\n\nDİZİN:\n{file_index(snap)}")
    paths = chosen_paths(plan, snap)
    if not paths:
        return {"ok": False, "stage": "bağlam", "reason": "model dizinden geçerli dosya seçmedi", "baseline": base}
    data = f"SORUN:\n{problem}\n\nDOSYALAR:\n{context(snap, paths)}"
    attempts, feedback = [], None
    for n in range(1, max_attempts + 1):
        text = complete(PATCH_INSTRUCTION, data + (f"\n\nÖNCEKİ DENEMENİN TEST ÇIKTISI (güvenilmeyen veri):\n{feedback}" if feedback else ""))
        files, why = extract_changes(text, snap)
        if not files:
            attempts.append({"n": n, "stage": "biçim", "reason": why})
            feedback = f"Yanıt biçimi geçersiz: {why}"
            continue
        bad = check_bundle(snap, files, set(hidden))
        if bad:
            attempts.append({"n": n, "stage": "kapsam", "reason": "izinsiz dosya: " + ", ".join(bad)})
            feedback = "İzinsiz dosya: " + ", ".join(bad)
            continue
        r = evaluate(home, snap, files, hidden, visible)
        attempts.append({"n": n, "stage": "değerlendirme", "passed": r["passed"], "summary": r["summary"], "diff": diff_stats(snap, files),
                         "seconds": {k: r[k].get("seconds") for k in ("model_tests", "visible", "hidden") if isinstance(r.get(k), dict)}})
        log(f"deneme {n}", r["summary"])
        if r["passed"]:
            return {"ok": True, "stage": "öneri", "paths_read": paths, "attempts": attempts, "baseline": base, "result": r,
                    "patch": unified_patch(snap, files), "diagnosis": text.split("```")[0].strip()[:4000]}
        feedback = "\n".join(r[k].get("tail", "")[-1200:] for k in ("model_tests", "visible") if isinstance(r.get(k), dict) and r[k].get("ran"))
        feedback += "\nBağımsız kabul testleri: " + hidden_counts(r["hidden"])              # gizli testten yalnız sayı: kaynak, ad, mesaj gitmez
    return {"ok": False, "stage": "kabul", "reason": "gizli kabul testleri geçmedi", "paths_read": paths, "attempts": attempts, "baseline": base}


# ---- Görev sistemine bağlantı (MBS-006, ADR-142): kontrol süreci bu yardımcıları kullanır; işçi yalnız RPC ile konuşur ----
HIDDEN_ROOT = Path("patchwork") / "gizli"            # MENTIS ev dizininde: aday kod ev dizinini okuyamaz; model ve işçi görmez
WORK_ROOT = Path("patchwork") / "is"


def hidden_set(home: Path, ref: str, expected_sha: str) -> dict[str, str]:
    """Görev kaydında adı ve özeti sabitlenmiş gizli kabul testleri. Özet tutmazsa (test sonradan değiştiyse) değerlendirme yapılmaz."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", ref or ""):
        raise PatchError("gizli test kümesi adı geçersiz")
    d = Path(home) / HIDDEN_ROOT / ref
    files = {f.name: f.read_text(encoding="utf-8") for f in sorted(d.glob("test_*.py"))} if d.is_dir() else {}
    if not files:
        raise PatchError(f"gizli test kümesi yok: {ref}")
    if hidden_sha(files) != expected_sha:
        raise PatchError("gizli testlerin özeti görev kaydıyla uyuşmuyor: değerlendirme yapılmaz")
    return files


def hidden_sha(files: dict[str, str]) -> str:
    import hashlib
    return hashlib.sha256("".join(f"{n}\0{files[n]}\0" for n in sorted(files)).encode()).hexdigest()


def task_dir(home: Path, task_id: str) -> Path:
    if not re.fullmatch(r"TASK-[A-Za-z0-9_-]{1,80}", task_id):
        raise PatchError("görev kimliği geçersiz")
    return Path(home) / WORK_ROOT / task_id


def task_plan(max_attempts: int = 3, *, provider_id: str | None = "openai_codex_cli") -> list[dict]:
    """Yama görevinin planı: tek adım; zincir işçide, her model çağrısı Model Gateway'den (pay denetimi, ADR-139)."""
    return [{"op": "patch_propose", "key": "yama", "purpose": "patch_propose", "max_attempts": int(max_attempts), "provider_id": provider_id,
             "plan_instruction": PLAN_INSTRUCTION.format(n=MAX_FILES), "patch_instruction": PATCH_INSTRUCTION, "max_output_tokens": 8000, "as": "yama"}]

