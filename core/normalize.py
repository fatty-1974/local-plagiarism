from __future__ import annotations

import re


class TextNormalizer:
    """
    Нормализация текста перед сравнением.
    """

    @staticmethod
    def normalize(text: str) -> str:
        if not text:
            return ""

        # Приводим к нижнему регистру
        text = text.lower()

        # Ё и Е считаем одинаковыми
        text = text.replace("ё", "е")

        # Неразрывный пробел
        text = text.replace("\xa0", " ")

        # Убираем переносы строк
        text = re.sub(
            r"[\r\n\t]+",
            " ",
            text,
        )

        # Оставляем буквы, цифры и пробелы.
        # Unicode \w поддерживает русский язык.
        text = re.sub(
            r"[^\w\s-]",
            " ",
            text,
        )

        # Дефисы отдельно нормализуем
        text = re.sub(
            r"-+",
            " ",
            text,
        )

        # Несколько пробелов → один
        text = re.sub(
            r"\s+",
            " ",
            text,
        )

        return text.strip()

    @staticmethod
    def words(text: str) -> list[str]:
        normalized = TextNormalizer.normalize(text)

        if not normalized:
            return []

        return normalized.split()