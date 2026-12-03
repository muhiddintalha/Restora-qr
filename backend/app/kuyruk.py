"""RQ kuyruğu yardımcıları. İşler Redis'te bekler; worker kapalıyken kaybolmaz."""

from __future__ import annotations

import logging
from typing import Any

from redis.exceptions import RedisError
from rq import Queue, Retry, Worker
from rq.exceptions import NoSuchJobError
from rq.job import Job
from rq.registry import FailedJobRegistry, StartedJobRegistry

from app.ayarlar import ayarlar
from app.redis_baglanti import kuyruk_redis

log = logging.getLogger(__name__)

DURUM_ETIKETLERI = {
    "created": "olusturuldu",
    "queued": "kuyrukta",
    "started": "calisiyor",
    "finished": "tamamlandi",
    "failed": "basarisiz",
    "deferred": "ertelendi",
    "scheduled": "zamanlandi",
    "stopped": "durduruldu",
    "canceled": "iptal",
}


def kuyruk() -> Queue:
    return Queue(ayarlar().kuyruk_adi, connection=kuyruk_redis())


def is_ekle(fonksiyon: str, *argumanlar: Any, aciklama: str) -> str | None:
    """İşi kuyruğa ekler ve iş kimliğini döner. Redis erişilemezse None döner."""
    a = ayarlar()
    try:
        is_ = kuyruk().enqueue_call(
            fonksiyon,
            args=argumanlar,
            timeout=a.is_zaman_asimi_sn,
            result_ttl=a.is_sonuc_saklama_sn,
            failure_ttl=a.is_sonuc_saklama_sn,
            description=aciklama,
            retry=Retry(max=2, interval=[5, 15]),
        )
    except (RedisError, OSError) as hata:
        log.warning("İş kuyruğa eklenemedi (%s): %s", aciklama, hata)
        return None
    return is_.id


def is_durumu(is_id: str) -> dict[str, Any] | None:
    try:
        is_ = Job.fetch(is_id, connection=kuyruk_redis())
    except NoSuchJobError:
        return None
    durum = is_.get_status(refresh=True)
    ham = durum.value if hasattr(durum, "value") else str(durum)
    sonuc = is_.return_value() if ham == "finished" else None
    hata = None
    if ham == "failed" and is_.exc_info:
        hata = is_.exc_info.strip().splitlines()[-1]
    return {
        "is_id": is_.id,
        "durum": DURUM_ETIKETLERI.get(ham, ham),
        "aciklama": is_.description,
        "sonuc": sonuc if isinstance(sonuc, dict) else None,
        "hata": hata,
        "kuyruga_girme": is_.enqueued_at,
        "bitis": is_.ended_at,
    }


def kuyruk_istatistigi() -> dict[str, Any]:
    """Sistem ekranı için kuyruk ve worker bilgisi."""
    baglanti = kuyruk_redis()
    k = kuyruk()
    isciler = Worker.all(connection=baglanti)
    return {
        "bekleyen_is": k.count,
        "calisan_is": StartedJobRegistry(queue=k).count,
        "basarisiz_is": FailedJobRegistry(queue=k).count,
        "worker_sayisi": len(isciler),
        "workerlar": [
            {"ad": w.name, "durum": str(getattr(w.get_state(), "value", w.get_state()))}
            for w in isciler
        ],
    }
