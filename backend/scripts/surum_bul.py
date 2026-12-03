"""Derleme sırasında çalışan imajın commit SHA'sını bulur.

Kullanım: python surum_bul.py <GIT_SHA argümanı> <depo kökü>
Argüman boşsa SHA, git kurulu olmadan .git klasöründen okunur.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

SHA_DESENI = re.compile(r"^[0-9a-f]{7,40}$")


def git_klasorunden_oku(kok: Path) -> str | None:
    git = kok / ".git"
    if not git.is_dir():
        return None
    head = (git / "HEAD").read_text(encoding="utf-8").strip()
    if not head.startswith("ref: "):
        return head  # ayrık HEAD doğrudan SHA içerir
    ref = head[len("ref: "):]
    ref_dosyasi = git / ref
    if ref_dosyasi.is_file():
        return ref_dosyasi.read_text(encoding="utf-8").strip()
    paketli = git / "packed-refs"
    if paketli.is_file():
        for satir in paketli.read_text(encoding="utf-8").splitlines():
            if satir.endswith(" " + ref):
                return satir.split(" ", 1)[0]
    return None


def main() -> None:
    arguman = sys.argv[1].strip() if len(sys.argv) > 1 else ""
    kok = Path(sys.argv[2]) if len(sys.argv) > 2 else Path.cwd()
    sha = arguman or git_klasorunden_oku(kok) or ""
    print(sha if SHA_DESENI.match(sha) else "bilinmiyor")


if __name__ == "__main__":
    main()
