"""Docker healthcheck komutları.

  python -m app.saglik_kontrol web     → /saglik 200 dönüyorsa sağlıklı
  python -m app.saglik_kontrol worker  → bu konteynerdeki RQ worker Redis'e kayıtlıysa sağlıklı
"""

from __future__ import annotations

import socket
import sys
import urllib.error
import urllib.request


def web() -> int:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/saglik", timeout=4) as yanit:
            return 0 if yanit.status == 200 else 1
    except (urllib.error.URLError, OSError):
        return 1


def worker() -> int:
    from rq import Worker

    from app.redis_baglanti import isci_redis

    try:
        baglanti = isci_redis()
        baglanti.ping()
        bu_makine = socket.gethostname()
        return 0 if any(w.hostname == bu_makine for w in Worker.all(connection=baglanti)) else 1
    except Exception:  # noqa: BLE001 — healthcheck her hatada "sağlıksız" demeli
        return 1


if __name__ == "__main__":
    hedef = sys.argv[1] if len(sys.argv) > 1 else "web"
    sys.exit(worker() if hedef == "worker" else web())
