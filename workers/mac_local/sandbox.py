"""İşçi sandbox'ı (G42, O-36, O-46): işçi süreci işletim sistemi düzeyinde kısıtlanır.

- Ağ tümüyle kapalıdır; tek açık yol kontrol sürecinin Unix soketidir. Dışarıya çıkış yalnızca geçitlerden olur.
- MENTIS ev dizini (kontrol veritabanı, anahtar tutamacı, günlükler) okunamaz ve yazılamaz.
- Kullanıcı dizinlerine ve harici disklere yazılamaz; anahtar zinciri aracı çalıştırılamaz.
macOS `sandbox-exec` kullanılır (Apple "kullanımdan kalkmış" der; macOS 26.6'da çalışır — ADR-053).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from kernel.rpc import sock_path

SANDBOX_EXEC = "/usr/bin/sandbox-exec"


def _q(p: Path | str) -> str:
    return '"' + str(p).replace("\\", "\\\\").replace('"', '\\"') + '"'


def profile(home: Path, extra_denied_reads: tuple[Path, ...] = (), write_only: Path | None = None) -> str:
    home = Path(os.path.realpath(home))
    sock = Path(os.path.realpath(sock_path(home).parent)) / sock_path(home).name
    lines = [
        "(version 1)",
        "(allow default)",
        "(deny network*)",
        f"(allow network-outbound (remote unix-socket (path-literal {_q(sock)})))",
        f"(deny file-read* file-write* (subpath {_q(home)}))",
        f"(allow file-read* file-write* (literal {_q(sock)}))",
        '(deny file-write* (subpath "/Users") (subpath "/Volumes"))',
        '(deny process-exec* (literal "/usr/bin/security"))',
        '(deny file-read* (regex #"/Library/Keychains/"))',
    ]
    for p in extra_denied_reads:
        lines.append(f"(deny file-read* file-write* (subpath {_q(os.path.realpath(p))}))")
    if write_only is not None:                               # değerlendirme kipi: yalnızca çalışma dizinine yazılabilir
        lines.append('(deny file-write* (subpath "/"))')
        lines.append(f'(allow file-write* (subpath {_q(os.path.realpath(write_only))}) (literal "/dev/null") (literal "/dev/dtracehelper") (literal "/dev/tty"))')
    return "\n".join(lines)


def wrap(home: Path, argv: list[str], extra_denied_reads: tuple[Path, ...] = (), write_only: Path | None = None) -> list[str]:
    return [SANDBOX_EXEC, "-p", profile(home, extra_denied_reads, write_only), *argv]


def worker_command(home: Path, *args: str, extra_denied_reads: tuple[Path, ...] = ()) -> list[str]:
    return wrap(home, [sys.executable, "-B", "-m", "workers.mac_local.worker", "--home", str(home), *args], extra_denied_reads)
