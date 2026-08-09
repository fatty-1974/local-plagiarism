from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

import xxhash


@dataclass(frozen=True)
class Shingle:
    """
    Один шингл.

    hash     — хэш последовательности слов
    text     — сама последовательность
    position — позиция первого слова
    """

    hash: int
    text: str
    position: int


class ShingleGenerator:
    """
    Генератор шинглов.

    Например при size=5:

        это простой текст для проверки
        простой текст для проверки системы
        текст для проверки системы плагиата
    """

    def __init__(self, size: int = 5):

        if size < 2:
            raise ValueError(
                "Размер шингла должен быть >= 2"
            )

        self.size = size

    def tokenize(self, text: str) -> list[str]:
        return text.split()

    def generate(
        self,
        text: str,
    ) -> Iterator[Shingle]:

        words = self.tokenize(text)

        if len(words) < self.size:
            return

        for position in range(
            len(words) - self.size + 1
        ):

            shingle_text = " ".join(
                words[
                    position:
                    position + self.size
                ]
            )

            shingle_hash = (
                xxhash.xxh64_intdigest(
                    shingle_text.encode("utf-8")
                )
            )

            yield Shingle(
                hash=shingle_hash,
                text=shingle_text,
                position=position,
            )