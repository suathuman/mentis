"""Video altyazısı (WebVTT) ayrıştırıcısı — MENTIS'in KENDİ KURDUĞU ilk araç (ADR-089).

Bu dosyanın gövdesini sistem yazdı: görev TASK-KUR-ALTYAZI-002, gizli kabul testleri 7/7, yalıtılmış ortamda doğrulandı. İlk turda
(TASK-KUR-ALTYAZI-001) şartnameye uyan ama gerçek otomatik altyazı biçiminde yineleme bırakan bir sürüm üretti; eksik şartnamedeydi,
düzeltilmiş şartnameyle ikinci turda bu sürümü yazdı. Akıl hocası (Claude Code oturumu) kodu ayrıca bağımsız testlerle sınadı
(`tests/test_captions.py`). Yalnızca metin işler: ağ, dosya ve süreç erişimi yoktur.
"""
import re

_TS = r"(?:(\d+):)?(\d+):(\d{2})\.(\d{3})"
_TIME_RE = re.compile(r"^\s*" + _TS + r"\s*-->\s*" + _TS + r"(?:\s+.*)?\s*$")
_TAG_RE = re.compile(r"<[^>]*>")


def _to_sec(h, m, s, ms):
    return int(h or 0) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def _clean(lines):
    parts = [_TAG_RE.sub("", ln) for ln in lines]
    s = " ".join(parts)
    s = (s.replace("&lt;", "<").replace("&gt;", ">")
          .replace("&nbsp;", " ").replace("&amp;", "&"))
    return re.sub(r"\s+", " ", s).strip()


def parse_vtt(text):
    if not isinstance(text, str) or not text.strip():
        return []
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    if lines and lines[0].strip().startswith("WEBVTT"):
        lines = lines[1:]
    blocks, cur = [], []
    for ln in lines:
        if ln.strip() == "":
            if cur:
                blocks.append(cur)
                cur = []
        else:
            cur.append(ln)
    if cur:
        blocks.append(cur)

    out = []
    for blk in blocks:
        first = blk[0].strip()
        if first.startswith("NOTE") or first.startswith("STYLE") \
                or first.startswith("REGION"):
            continue
        idx = None
        for i, ln in enumerate(blk):
            if "-->" in ln:
                idx = i
                break
        if idx is None:
            continue
        m = _TIME_RE.match(blk[idx])
        if not m:
            continue
        g = m.groups()
        start = _to_sec(*g[0:4])
        end = _to_sec(*g[4:8])
        body = _clean(blk[idx + 1:])
        if not body:
            continue
        out.append({"start": start, "end": end, "text": body})
    return out


def dedupe_rolling(cues):
    kept = []
    prev_orig = None
    for c in cues:
        t = c["text"]
        if kept and prev_orig is not None:
            prev = kept[-1]
            if t == prev_orig:
                prev["end"] = c["end"]
                continue
            if t.startswith(prev_orig + " "):
                new = t[len(prev_orig) + 1:].strip()
                prev_orig = t
                if new:
                    nc = dict(c)
                    nc["text"] = new
                    kept.append(nc)
                else:
                    prev["end"] = c["end"]
                continue
            if prev_orig.endswith(t):
                n = len(t)
                if n == len(prev_orig) or prev_orig[-n - 1] == " ":
                    prev["end"] = c["end"]
                    continue
        kept.append(dict(c))
        prev_orig = t
    return kept


def to_paragraphs(cues, gap_seconds=4.0, max_chars=600):
    paras = []
    cur = None
    for c in cues:
        t = c["text"]
        if cur is not None:
            gap = c["start"] - cur["end"]
            if gap > gap_seconds or len(cur["text"]) + 1 + len(t) > max_chars:
                paras.append(cur)
                cur = None
        if cur is None:
            cur = {"start": c["start"], "end": c["end"], "text": t}
        else:
            cur["text"] = cur["text"] + " " + t
            cur["end"] = c["end"]
    if cur is not None:
        paras.append(cur)
    return paras


def transcript(text):
    paras = to_paragraphs(dedupe_rolling(parse_vtt(text)))
    out = []
    for p in paras:
        secs = int(p["start"])
        out.append(f"[{secs // 60:02d}:{secs % 60:02d}] {p['text']}")
    return "\n\n".join(out)


def plain_text(text):
    """Altyazının düz metni: sözcük düzeyinde bindirme temizliği. Akıl hocası ekledi (12.11.2026): `dedupe_rolling` gerçek YouTube otomatik
    altyazısındaki iki satırlı kayan biçimde (blok, öncekinin SON satırıyla başlayıp yeni sözcük ekler) yineleme bırakıyordu; eksik yine
    şartnamedeydi. Burada her bloğun, o ana kadarki metnin sonuyla çakışan baş sözcükleri atılır. Sınır: gerçekten art arda yinelenen
    sözcük ("çok çok") blok sınırına denk gelirse teke iner."""
    words = []
    for c in parse_vtt(text):
        w = c["text"].split()
        k = 0
        for n in range(min(len(w), len(words), 60), 0, -1):
            if words[-n:] == w[:n]:
                k = n
                break
        words += w[k:]
    return " ".join(words)
