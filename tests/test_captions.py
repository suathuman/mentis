"""Altyazı ayrıştırıcısı (MENTIS'in kurduğu araç, ADR-089): gizli kabul testleri + akıl hocasının bağımsız testleri."""
from domains.core.captions import dedupe_rolling, parse_vtt, to_paragraphs, transcript

VTT = """WEBVTT
Kind: captions

NOTE bu bir not
atlanmali

STYLE
::cue { color: white }

1
00:00:01.000 --> 00:00:03.500 align:start position:0%
merhaba <c>dünya</c>

00:00:03.500 --> 00:00:05.000
merhaba dünya<00:00:04.000><c> bugün</c> hava

01:05.250 --> 01:07.000
  Tom &amp; Jerry &lt;3&gt;&nbsp;ok
iki   satır

00:02:00.000 --> 00:02:01.000
<c></c>

bozuk --> satir
atlanir
"""

def test_parse_basic_and_tags():
    c = parse_vtt(VTT)
    assert [x["text"] for x in c] == ["merhaba dünya", "merhaba dünya bugün hava", "Tom & Jerry <3> ok iki satır"]
    assert c[0]["start"] == 1.0 and c[0]["end"] == 3.5 and c[2]["start"] == 65.25 and c[2]["end"] == 67.0

def test_parse_empty_and_garbage():
    assert parse_vtt("") == [] and parse_vtt("hiçbir şey") == [] and parse_vtt("WEBVTT\n\n") == []

def test_dedupe_rolling_and_exact():
    cues = [{"start": 0.0, "end": 1.0, "text": "a b"}, {"start": 1.0, "end": 2.0, "text": "a b"}, {"start": 2.0, "end": 3.0, "text": "a b c d"}, {"start": 3.0, "end": 4.0, "text": "a b c d e"}, {"start": 4.0, "end": 5.0, "text": "x"}]
    snap = [dict(c) for c in cues]
    out = dedupe_rolling(cues)
    assert [x["text"] for x in out] == ["a b", "c d", "e", "x"] and out[0]["end"] == 2.0 and cues == snap

def test_dedupe_prefix_must_be_word_boundary():
    out = dedupe_rolling([{"start": 0.0, "end": 1.0, "text": "ab"}, {"start": 1.0, "end": 2.0, "text": "abc"}])
    assert [x["text"] for x in out] == ["ab", "abc"]

def test_paragraphs_gap_and_size():
    cues = [{"start": 0.0, "end": 2.0, "text": "bir"}, {"start": 2.5, "end": 4.0, "text": "iki"}, {"start": 8.0, "end": 9.0, "text": "üç"}, {"start": 13.01, "end": 14.0, "text": "dört"}]
    p = to_paragraphs(cues)
    assert [x["text"] for x in p] == ["bir iki üç", "dört"] and p[0]["start"] == 0.0 and p[0]["end"] == 9.0
    q = to_paragraphs([{"start": float(i), "end": float(i) + 1, "text": "x" * 10} for i in range(5)], max_chars=25)
    assert [len(x["text"]) for x in q] == [21, 21, 10] and to_paragraphs([]) == []

def test_transcript_format():
    t = transcript(VTT)
    assert t.split("\n\n")[0] == "[00:01] merhaba dünya bugün hava" and "[01:05] Tom & Jerry <3> ok iki satır" in t
    assert transcript("WEBVTT\n\n62:05.000 --> 62:06.000\nson") == "[62:05] son" and transcript("") == ""

def test_real_rolling_suffix_repeat_is_dropped():
    cues = [{"start": 0.3, "end": 2.8, "text": "so today we're going"}, {"start": 2.8, "end": 2.9, "text": "so today we're going"},
            {"start": 2.9, "end": 5.5, "text": "so today we're going to talk about pricing"}, {"start": 5.5, "end": 5.6, "text": "to talk about pricing"},
            {"start": 5.6, "end": 8.0, "text": "to talk about pricing and value"}, {"start": 9.0, "end": 9.5, "text": "icing"}]
    out = dedupe_rolling(cues)
    assert [x["text"] for x in out] == ["so today we're going", "to talk about pricing", "to talk about pricing and value", "icing"]
    assert out[1]["end"] == 5.6


# Akıl hocasının bağımsız sınaması: MENTIS'in görmediği, kabul testlerinden farklı durumlar.

REAL = """WEBVTT
Kind: captions
Language: en

00:00:00.320 --> 00:00:02.870 align:start position:0%
\x20
so<00:00:00.480><c> today</c><00:00:00.800><c> we're</c><00:00:01.040><c> going</c>

00:00:02.870 --> 00:00:02.880 align:start position:0%
so today we're going
\x20

00:00:02.880 --> 00:00:05.590 align:start position:0%
so today we're going
to<00:00:03.120><c> talk</c><00:00:03.360><c> about</c><00:00:03.600><c> pricing</c>

00:00:05.590 --> 00:00:05.600 align:start position:0%
to talk about pricing
"""

def test_real_youtube_style_rolling_captions_become_clean_text():
    t = transcript(REAL)
    assert "so today we're going" in t and "talk about pricing" in t
    assert t.count("so today we're going") == 1 and t.count("talk about pricing") == 1, t      # kayan yineleme temizlenmeli

def test_crlf_bom_and_hours():
    c = parse_vtt("﻿WEBVTT\r\n\r\n01:00:00.000 --> 01:00:02.500\r\nbir saat\r\n")
    assert len(c) == 1 and c[0]["start"] == 3600.0 and c[0]["end"] == 3602.5 and c[0]["text"] == "bir saat"

def test_does_not_crash_on_hostile_input():
    for bad in ("\x00\x00", "WEBVTT\n\n--> -->\n", "WEBVTT\n\n00:00:01.000 --> \nmetin", "a" * 100000, "WEBVTT\n\n99:99:99.999 --> 99:99:99.999\nx"):
        assert isinstance(parse_vtt(bad), list) and isinstance(transcript(bad), str)
    assert dedupe_rolling([]) == [] and to_paragraphs([{"start": 0.0, "end": 1.0, "text": "tek"}])[0]["text"] == "tek"

def test_large_input_is_fast():
    import time
    big = "WEBVTT\n\n" + "\n\n".join(f"00:{i // 60:02d}:{i % 60:02d}.000 --> 00:{i // 60:02d}:{i % 60:02d}.900\nsatır {i}" for i in range(3000))
    t0 = time.time()
    out = transcript(big)
    assert time.time() - t0 < 3 and "satır 2999" in out
