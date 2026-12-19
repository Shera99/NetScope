"""Отпечаток кода процесса — часть ETag.

Данные между выпусками не меняются, а схема ответа после выкладки может: без версии кода
в ETag новый клиент получил бы ``304`` и остался со старым телом. Отпечаток считается по
исходным файлам пакета, поэтому не зависит от способа сборки, а пересборка образа без
изменений кода кеш не сбрасывает.
"""

import hashlib
from functools import lru_cache
from pathlib import Path

_PACKAGE = Path(__file__).resolve().parent.parent


@lru_cache(maxsize=1)
def code_fingerprint() -> str:
    """Короткий хеш исходного кода пакета ``netscope``; считается один раз на процесс."""
    digest = hashlib.sha256()
    for path in sorted(_PACKAGE.rglob("*.py")):
        digest.update(path.relative_to(_PACKAGE).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:16]
