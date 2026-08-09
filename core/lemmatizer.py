from __future__ import annotations

import re
from functools import lru_cache

import pymorphy3


class Lemmatizer:
    """
    Локальная лемматизация русского текста
    с использованием pymorphy3.
    """

    _morph = pymorphy3.MorphAnalyzer()

    WORD_RE = re.compile(
        r"[а-яёa-z0-9]+",
        re.IGNORECASE,
    )

    # Слова, которые обычно не несут
    # полезной информации при сравнении.
    STOP_WORDS = {
        "и",
        "в",
        "во",
        "не",
        "что",
        "он",
        "на",
        "я",
        "с",
        "со",
        "как",
        "а",
        "то",
        "все",
        "она",
        "так",
        "его",
        "но",
        "да",
        "ты",
        "к",
        "у",
        "же",
        "вы",
        "за",
        "бы",
        "по",
        "только",
        "ее",
        "мне",
        "было",
        "вот",
        "от",
        "меня",
        "еще",
        "нет",
        "о",
        "из",
        "ему",
        "теперь",
        "когда",
        "даже",
        "ну",
        "вдруг",
        "ли",
        "если",
        "уже",
        "или",
        "ни",
        "быть",
        "был",
        "была",
        "были",
        "есть",
        "для",
        "до",
        "без",
        "под",
        "над",
        "при",
        "через",
        "про",
    }

    @classmethod
    @lru_cache(maxsize=200_000)
    def lemmatize_word(
        cls,
        word: str,
    ) -> str:
        """
        Возвращает нормальную форму слова.
        """

        word = word.lower().strip()

        if not word:
            return ""

        parsed = cls._morph.parse(word)

        if not parsed:
            return word

        return parsed[0].normal_form

    @classmethod
    def tokenize(
        cls,
        text: str,
    ) -> list[str]:
        """
        Разбивает текст на слова.
        """

        return cls.WORD_RE.findall(
            text.lower()
        )

    @classmethod
    def lemmatize(
        cls,
        text: str,
    ) -> list[str]:
        """
        Возвращает последовательность лемм.
        """

        words = cls.tokenize(text)

        result: list[str] = []

        for word in words:

            lemma = cls.lemmatize_word(
                word
            )

            if not lemma:
                continue

            result.append(lemma)

        return result

    @classmethod
    def lemmatize_without_stopwords(
        cls,
        text: str,
    ) -> list[str]:
        """
        Лемматизация с удалением
        распространённых служебных слов.
        """

        words = cls.tokenize(text)

        result: list[str] = []

        for word in words:

            if word in cls.STOP_WORDS:
                continue

            lemma = cls.lemmatize_word(
                word
            )

            if lemma:
                result.append(lemma)

        return result