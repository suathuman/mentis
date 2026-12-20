"""Fetch Gateway: sunucunun zorunlu sıkıştırması (Stack Exchange) açılır; açılmış boyut sınırlıdır; bilinmeyen kodlama ret (MBS-013 imza paketi 4)."""
import gzip
import zlib

import pytest

from kernel.gateways.fetch import MAX_BYTES, FetchError, decode_body


def test_gzip_and_deflate_bodies_are_decoded_and_identity_is_untouched():
    text = '{"items": [{"title": "Ünicode başlık"}]}'.encode()
    assert decode_body({"content-encoding": "gzip"}, gzip.compress(text)) == text
    assert decode_body({"content-encoding": "deflate"}, zlib.compress(text)) == text
    raw = zlib.compressobj(wbits=-zlib.MAX_WBITS)
    assert decode_body({"content-encoding": "deflate"}, raw.compress(text) + raw.flush()) == text
    assert decode_body({}, text) == text and decode_body({"content-encoding": "identity"}, text) == text


def test_decompression_bomb_and_unknown_or_corrupt_encoding_are_refused():
    bomb = gzip.compress(b"0" * (MAX_BYTES + 10))
    assert len(bomb) < 100_000
    with pytest.raises(FetchError, match="sınırını aşıyor"):
        decode_body({"content-encoding": "gzip"}, bomb)
    with pytest.raises(FetchError, match="desteklenmeyen"):
        decode_body({"content-encoding": "br"}, b"x")
    with pytest.raises(FetchError, match="açılamadı"):
        decode_body({"content-encoding": "gzip"}, b"not gzip")


def test_truncated_gzip_stream_is_refused():
    body = gzip.compress(b"x" * 5000)[:-12]
    with pytest.raises(FetchError, match="yarım|açılamadı"):
        decode_body({"content-encoding": "gzip"}, body)
