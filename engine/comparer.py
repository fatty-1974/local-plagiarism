
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from engine.result import (
    MatchFragment,
    MatchType,
)


@dataclass
class ComparisonResult:
    """
    Результат сравнения документа
    с одним источником.

    Важно:

    - matched_words — количество уникальных слов
      проверяемого документа, покрытых совпадениями;
    - exact_words — количество уникальных слов,
      покрытых exact-совпадениями;
    - lemma_words — количество уникальных слов,
      покрытых lemma-совпадениями.

    Для одного результата всегда выполняется:

        exact_words + lemma_words == matched_words

    При пересечении exact и lemma
    приоритет имеет exact.
    """

    document_id: int

    matched_words: int

    percentage: float

    fragments: list[MatchFragment]

    @property
    def exact_words(self) -> int:
        """
        Количество уникальных слов документа,
        которые покрыты exact-совпадениями.

        Если слово одновременно попадает
        в exact и lemma фрагмент, учитывается
        только как exact.
        """

        return Comparer.calculate_typed_matched_words(
            self.fragments,
            "exact",
        )

    @property
    def lemma_words(self) -> int:
        """
        Количество уникальных слов документа,
        которые покрыты lemma-совпадениями.

        Слова, которые уже покрыты exact,
        здесь не учитываются.
        """

        return Comparer.calculate_typed_matched_words(
            self.fragments,
            "lemma",
        )


class Comparer:
    """
    Сравнивает позиции совпавших шинглов
    и объединяет их в непрерывные фрагменты.

    Поддерживаются два формата входных данных:

        (document_position, source_position)

    и:

        (
            document_position,
            source_position,
            match_type
        )

    где match_type:

        "exact"
        "lemma"

    Основные правила:

    1. exact имеет приоритет над lemma;
    2. одинаковая пара позиций документа/источника
       учитывается только один раз;
    3. перекрытия при подсчёте слов не дублируются;
    4. одно слово документа не может одновременно
       считаться exact и lemma;
    5. exact_words + lemma_words == matched_words.
    """

    def __init__(
        self,
        shingle_size: int = 5,
    ) -> None:

        if shingle_size < 2:
            raise ValueError(
                "Размер шингла должен быть >= 2"
            )

        self.shingle_size = shingle_size

    # ==================================================
    # ОСНОВНОЕ СРАВНЕНИЕ
    # ==================================================

    def compare(
        self,
        document_id: int,
        total_words: int,
        positions: Iterable[tuple],
    ) -> ComparisonResult:
        """
        Сравнивает позиции совпадений.

        Рассчитывает покрытие проверяемого
        документа.

        Процент считается только по уникальным
        словам документа.
        """

        fragments = self.build_fragments(
            positions
        )

        matched_words = (
            self.calculate_matched_words(
                fragments
            )
        )

        if total_words <= 0:
            percentage = 0.0

        else:
            percentage = (
                matched_words
                / total_words
                * 100.0
            )

        percentage = min(
            100.0,
            max(
                0.0,
                percentage,
            ),
        )

        return ComparisonResult(
            document_id=document_id,
            matched_words=matched_words,
            percentage=round(
                percentage,
                2,
            ),
            fragments=fragments,
        )

    # ==================================================
    # НОРМАЛИЗАЦИЯ ПОЗИЦИЙ
    # ==================================================

    @staticmethod
    def _normalize_position(
        item: tuple,
    ) -> tuple[
        int,
        int,
        MatchType,
    ] | None:
        """
        Приводит входную позицию
        к единому формату:

            (
                document_position,
                source_position,
                match_type
            )
        """

        if not isinstance(
            item,
            tuple,
        ):
            return None

        if len(item) not in (2, 3):
            return None

        try:
            document_position = int(
                item[0]
            )

            source_position = int(
                item[1]
            )

        except (
            TypeError,
            ValueError,
        ):
            return None

        if (
            document_position < 0
            or source_position < 0
        ):
            return None

        if len(item) == 2:

            match_type: MatchType = (
                MatchType.EXACT.value
            )

        else:

            raw_type = str(
                item[2]
            ).lower().strip()

            if raw_type not in (
                MatchType.EXACT.value,
                MatchType.LEMMA.value,
            ):
                return None

            match_type = raw_type  # type: ignore

        return (
            document_position,
            source_position,
            match_type,
        )

    # ==================================================
    # ПРИОРИТЕТ ТИПОВ
    # ==================================================

    @staticmethod
    def _match_type_priority(
        match_type: MatchType | str,
    ) -> int:
        """
        Возвращает приоритет типа совпадения.

        exact > lemma
        """

        raw_type = str(
            match_type
        ).lower().strip()

        if raw_type == MatchType.EXACT.value:
            return 2

        if raw_type == MatchType.LEMMA.value:
            return 1

        return 0

    # ==================================================
    # ПОСТРОЕНИЕ ФРАГМЕНТОВ
    # ==================================================

    def build_fragments(
        self,
        positions: Iterable[tuple],
    ) -> list[MatchFragment]:
        """
        Объединяет последовательные
        совпадающие шинглы.

        Для непрерывного фрагмента должны
        последовательно увеличиваться:

            document_position

        и:

            source_position

        Тип совпадения также должен
        оставаться одинаковым.

        Если одна и та же пара позиций
        встречается как exact и lemma,
        сохраняется exact.
        """

        normalized: list[
            tuple[
                int,
                int,
                MatchType,
            ]
        ] = []

        for item in positions:

            value = (
                self._normalize_position(
                    item
                )
            )

            if value is None:
                continue

            normalized.append(
                value
            )

        if not normalized:
            return []

        # --------------------------------------------------
        # Убираем дубликаты.
        #
        # Приоритет:
        #
        # exact > lemma
        # --------------------------------------------------

        unique: dict[
            tuple[int, int],
            MatchType,
        ] = {}

        for (
            document_position,
            source_position,
            match_type,
        ) in normalized:

            key = (
                document_position,
                source_position,
            )

            old_type = unique.get(
                key
            )

            if old_type is None:

                unique[key] = (
                    match_type
                )

                continue

            if (
                self._match_type_priority(
                    match_type
                )
                >
                self._match_type_priority(
                    old_type
                )
            ):

                unique[key] = (
                    match_type
                )

        ordered = sorted(
            (
                (
                    document_position,
                    source_position,
                    match_type,
                )
                for (
                    document_position,
                    source_position,
                ), match_type
                in unique.items()
            ),
            key=lambda item: (
                item[0],
                item[1],
                -self._match_type_priority(
                    item[2]
                ),
            ),
        )

        if not ordered:
            return []

        fragments: list[
            MatchFragment
        ] = []

        start_document = (
            ordered[0][0]
        )

        start_source = (
            ordered[0][1]
        )

        current_type = (
            ordered[0][2]
        )

        previous_document = (
            start_document
        )

        previous_source = (
            start_source
        )

        # --------------------------------------------------
        # Объединение последовательных шинглов
        # --------------------------------------------------

        for (
            document_position,
            source_position,
            match_type,
        ) in ordered[1:]:

            continuous = (
                document_position
                == previous_document + 1
                and
                source_position
                == previous_source + 1
                and
                match_type
                == current_type
            )

            if continuous:

                previous_document = (
                    document_position
                )

                previous_source = (
                    source_position
                )

                continue

            # Текущий фрагмент закончился.

            fragments.append(
                self._create_fragment(
                    document_start=(
                        start_document
                    ),
                    document_end=(
                        previous_document
                    ),
                    source_start=(
                        start_source
                    ),
                    source_end=(
                        previous_source
                    ),
                    match_type=(
                        current_type
                    ),
                )
            )

            start_document = (
                document_position
            )

            start_source = (
                source_position
            )

            current_type = (
                match_type
            )

            previous_document = (
                document_position
            )

            previous_source = (
                source_position
            )

        # --------------------------------------------------
        # Последний фрагмент
        # --------------------------------------------------

        fragments.append(
            self._create_fragment(
                document_start=(
                    start_document
                ),
                document_end=(
                    previous_document
                ),
                source_start=(
                    start_source
                ),
                source_end=(
                    previous_source
                ),
                match_type=(
                    current_type
                ),
            )
        )

        # --------------------------------------------------
        # Удаляем полностью вложенные фрагменты.
        # --------------------------------------------------

        fragments = (
            self._remove_contained_fragments(
                fragments
            )
        )

        fragments.sort(
            key=lambda fragment: (
                fragment.document_start,
                fragment.document_end,
                fragment.source_start,
                -self._match_type_priority(
                    fragment.match_type
                ),
            )
        )

        return fragments

    # ==================================================
    # СОЗДАНИЕ ФРАГМЕНТА
    # ==================================================

    def _create_fragment(
        self,
        document_start: int,
        document_end: int,
        source_start: int,
        source_end: int,
        match_type: MatchType,
    ) -> MatchFragment:
        """
        Преобразует диапазон шинглов
        в диапазон слов.
        """

        words = (
            document_end
            - document_start
            + self.shingle_size
        )

        return MatchFragment(
            source_start=source_start,
            source_end=(
                source_end
                + self.shingle_size
                - 1
            ),
            document_start=document_start,
            document_end=(
                document_end
                + self.shingle_size
                - 1
            ),
            words=words,
            match_type=match_type,
        )

    # ==================================================
    # УДАЛЕНИЕ ВЛОЖЕННЫХ ФРАГМЕНТОВ
    # ==================================================

    def _remove_contained_fragments(
        self,
        fragments: list[
            MatchFragment
        ],
    ) -> list[
        MatchFragment
    ]:
        """
        Удаляет полностью вложенные
        фрагменты.

        При одинаковом диапазоне
        exact имеет приоритет над lemma.

        Важно:

        Метод удаляет только полностью
        вложенные фрагменты.

        Частично пересекающиеся фрагменты
        сохраняются, а корректный подсчёт
        слов выполняется отдельно через
        наборы позиций.
        """

        if len(fragments) <= 1:
            return fragments

        ordered = sorted(
            fragments,
            key=lambda fragment: (
                fragment.document_start,
                -fragment.document_end,
                -self._match_type_priority(
                    fragment.match_type
                ),
            ),
        )

        result: list[
            MatchFragment
        ] = []

        for fragment in ordered:

            contained = False

            for existing in result:

                # Полностью внутри существующего
                # фрагмента.

                if (
                    fragment.document_start
                    >= existing.document_start
                    and
                    fragment.document_end
                    <= existing.document_end
                ):

                    # Если диапазон совпадает,
                    # exact имеет приоритет.

                    if (
                        fragment.document_start
                        == existing.document_start
                        and
                        fragment.document_end
                        == existing.document_end
                    ):

                        if (
                            self._match_type_priority(
                                fragment.match_type
                            )
                            >
                            self._match_type_priority(
                                existing.match_type
                            )
                        ):

                            try:
                                index = (
                                    result.index(
                                        existing
                                    )
                                )

                                result[index] = (
                                    fragment
                                )

                            except ValueError:
                                pass

                        contained = True
                        break

                    contained = True
                    break

            if contained:
                continue

            result.append(
                fragment
            )

        return result

    # ==================================================
    # ПОЛУЧЕНИЕ ДИАПАЗОНА СЛОВ ФРАГМЕНТА
    # ==================================================

    @staticmethod
    def _fragment_document_range(
        fragment: MatchFragment,
    ) -> range:
        """
        Возвращает позиции слов документа,
        покрываемых фрагментом.

        Верхняя граница включительная
        в MatchFragment, поэтому range
        получает +1.
        """

        start = max(
            0,
            int(
                fragment.document_start
            ),
        )

        end = (
            int(
                fragment.document_end
            )
            + 1
        )

        if end <= start:
            return range(0, 0)

        return range(
            start,
            end,
        )

    # ==================================================
    # ПОСТРОЕНИЕ КАРТЫ ТИПОВ ПО СЛОВАМ
    # ==================================================

    @classmethod
    def _build_word_type_map(
        cls,
        fragments: list[
            MatchFragment
        ],
    ) -> dict[
        int,
        str,
    ]:
        """
        Создаёт карту:

            позиция слова -> тип совпадения

        Например:

            {
                0: "lemma",
                1: "lemma",
                2: "exact",
                3: "exact",
            }

        Если одно слово покрыто несколькими
        фрагментами, используется приоритет:

            exact > lemma
        """

        word_types: dict[
            int,
            str,
        ] = {}

        for fragment in fragments:

            raw_type = str(
                fragment.match_type
            ).lower().strip()

            if raw_type not in (
                MatchType.EXACT.value,
                MatchType.LEMMA.value,
            ):
                continue

            priority = (
                cls._match_type_priority(
                    raw_type
                )
            )

            for position in (
                cls._fragment_document_range(
                    fragment
                )
            ):

                old_type = word_types.get(
                    position
                )

                if old_type is None:

                    word_types[position] = (
                        raw_type
                    )

                    continue

                old_priority = (
                    cls._match_type_priority(
                        old_type
                    )
                )

                if priority > old_priority:

                    word_types[position] = (
                        raw_type
                    )

        return word_types

    # ==================================================
    # ПОДСЧЁТ ВСЕХ СОВПАВШИХ СЛОВ
    # ==================================================

    @classmethod
    def calculate_matched_words(
        cls,
        fragments: list[
            MatchFragment
        ],
    ) -> int:
        """
        Считает уникальные слова
        проверяемого документа.

        Перекрытия не считаются повторно.

        Например, если имеются:

            exact: 0-9
            lemma: 5-13

        результат:

            matched_words = 14

        а не:

            10 + 9 = 19.
        """

        if not fragments:
            return 0

        word_types = (
            cls._build_word_type_map(
                fragments
            )
        )

        return len(
            word_types
        )

    # ==================================================
    # ПОДСЧЁТ СЛОВ КОНКРЕТНОГО ТИПА
    # ==================================================

    @classmethod
    def calculate_typed_matched_words(
        cls,
        fragments: list[
            MatchFragment
        ],
        match_type: MatchType | str,
    ) -> int:
        """
        Считает уникальные слова
        конкретного типа.

        Правило:

            exact > lemma

        Поэтому если слово одновременно
        попало в exact и lemma, оно считается
        только exact.

        Благодаря этому гарантируется:

            exact_words
            +
            lemma_words
            ==
            matched_words
        """

        if not fragments:
            return 0

        raw_type = str(
            match_type
        ).lower().strip()

        if raw_type not in (
            MatchType.EXACT.value,
            MatchType.LEMMA.value,
        ):
            return 0

        word_types = (
            cls._build_word_type_map(
                fragments
            )
        )

        return sum(
            1
            for value in word_types.values()
            if value == raw_type
        )

    # ==================================================
    # ПОДСЧЁТ EXACT
    # ==================================================

    @classmethod
    def calculate_exact_words(
        cls,
        fragments: list[
            MatchFragment
        ],
    ) -> int:
        """
        Удобный алиас для подсчёта
        exact-слов.
        """

        return cls.calculate_typed_matched_words(
            fragments,
            MatchType.EXACT.value,
        )

    # ==================================================
    # ПОДСЧЁТ LEMMA
    # ==================================================

    @classmethod
    def calculate_lemma_words(
        cls,
        fragments: list[
            MatchFragment
        ],
    ) -> int:
        """
        Удобный алиас для подсчёта
        lemma-слов.
        """

        return cls.calculate_typed_matched_words(
            fragments,
            MatchType.LEMMA.value,
        )

    # ==================================================
    # ПРОВЕРКА ВНУТРЕННЕЙ СТАТИСТИКИ
    # ==================================================

    @classmethod
    def validate_statistics(
        cls,
        fragments: list[
            MatchFragment
        ],
    ) -> bool:
        """
        Проверяет внутреннюю согласованность
        статистики.

        Должно выполняться:

            exact_words
            +
            lemma_words
            ==
            matched_words
        """

        matched = (
            cls.calculate_matched_words(
                fragments
            )
        )

        exact = (
            cls.calculate_exact_words(
                fragments
            )
        )

        lemma = (
            cls.calculate_lemma_words(
                fragments
            )
        )

        return (
            exact + lemma
            == matched
        )

