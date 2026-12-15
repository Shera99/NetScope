"""DTO модуля ``ingest``; наружу они отдаются через ``netscope.ingest.public``."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from netscope.sources.public import SourceId

Afi = Literal[4, 6]


class PeerStats(BaseModel):
    """Сессия коллектора (peer) и число её префиксов в одном RIB-дампе."""

    model_config = ConfigDict(frozen=True)

    collector: str = Field(description="Коллектор, например rrc00 или route-views2.")
    source: SourceId = Field(description="Набор данных коллектора.")
    peer_ip: str = Field(description="IP-адрес peer'а — BGP-сессии коллектора.")
    peer_asn: int = Field(description="ASN peer'а.")
    afi: Afi = Field(description="Семейство адресов: 4 или 6.")
    prefixes: int = Field(ge=0, description="Число префиксов семейства в RIB-дампе у этого peer'а.")


class AfiSelection(BaseModel):
    """Итог отбора сессий по одному семейству адресов."""

    afi: Afi
    sessions_total: int = Field(description="Сессий этого семейства во всех дампах.")
    max_prefixes: int = Field(description="Наибольшая таблица среди сессий.")
    full_feed_threshold: int = Field(description="Порог full-feed: доля от наибольшей таблицы.")
    full_feed: int = Field(description="Сессий не ниже порога.")
    distinct_asns: int = Field(description="Разных peer-AS среди full-feed (одна сессия на AS).")
    requested: int = Field(description="Сколько сессий просили отобрать.")
    selected: int = Field(description="Сколько отобрано.")


class SessionSelection(BaseModel):
    """Набор путей: отобранные full-feed сессии (08 §5.2, упрощённо для шага 0)."""

    generated_at: datetime
    full_feed_ratio: float
    afi: list[AfiSelection]
    sessions: list[PeerStats]
