#!/bin/sh
# Yerel CI kancası: `make hooks` ile kurulur. Denetim geçmeden commit olmaz.
cd "$(git rev-parse --show-toplevel)" && exec .venv/bin/python tools/ilerleme.py check   # make check ile aynı üç denetim; sonucu (başarısızlık dahil) ilerleme ekranına yazar
