from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class MatchType(str, Enum):
    """
    Тип найденного совпадения.
    """

    EXACT = "exact"
    LEMMA = "lemma"


@dataclass(frozen=True)
class MatchFragment:
    """
    Один совпавший фрагмент проверяемого документа.

    source_start/source_end
        Диапазон слов в исходном документе.

    document_start/document_end
        Диапазон слов в проверяемом документе.

    words
        Количество слов во фрагменте.

    match_type
        Тип совпадения:
            exact — точное;
            lemma — по леммам.
    """

    source_start: int
    source_end: int

    document_start: int
    document_end: int

    words: int

    match_type: str = MatchType.EXACT.value


@dataclass
class SourceResult:
    """
    Один найденный источник.
    """

    document_id: int

    filename: str

    path: str

    percentage: float

    matched_words: int

    fragments: list[MatchFragment] = field(
        default_factory=list
    )

    # ==================================================
    # ТОЧНЫЕ СОВПАДЕНИЯ
    # ==================================================

    @property
    def exact_words(self) -> int:
        """
        Количество уникальных слов в точных совпадениях.

        Если exact- и lemma-фрагменты пересекаются,
        exact имеет приоритет.
        """

        exact_ranges = self._document_ranges(
            MatchType.EXACT.value
        )

        return self._count_merged_ranges(
            exact_ranges
        )

    # ==================================================
    # ЛЕММАТИЧЕСКИЕ СОВПАДЕНИЯ
    # ==================================================

    @property
    def lemma_words(self) -> int:
        """
        Количество уникальных слов в лемматических
        совпадениях без слов, уже покрытых exact.
        """

        exact_positions = self._covered_positions(
            self._document_ranges(
                MatchType.EXACT.value
            )
        )

        lemma_positions = self._covered_positions(
            self._document_ranges(
                MatchType.LEMMA.value
            )
        )

        return len(
            lemma_positions
            - exact_positions
        )

    # ==================================================
    # ДИАПАЗОНЫ СОВПАДЕНИЙ
    # ==================================================

    def _document_ranges(
        self,
        match_type: str | None = None,
    ) -> list[tuple[int, int]]:
        """
        Возвращает полуоткрытые диапазоны слов
        проверяемого документа: [start, end).
        """

        ranges: list[
            tuple[int, int]
        ] = []

        for fragment in self.fragments:

            fragment_type = (
                fragment.match_type.value
                if isinstance(
                    fragment.match_type,
                    MatchType,
                )
                else str(
                    fragment.match_type
                )
            )

            if (
                match_type is not None
                and fragment_type != match_type
            ):
                continue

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
                continue

            ranges.append(
                (
                    start,
                    end,
                )
            )

        return ranges

    @staticmethod
    def _covered_positions(
        ranges: list[tuple[int, int]],
    ) -> set[int]:
        """
        Возвращает множество позиций слов,
        покрытых диапазонами.
        """

        positions: set[int] = set()

        for start, end in ranges:
            positions.update(
                range(
                    start,
                    end,
                )
            )

        return positions

    @staticmethod
    def _count_merged_ranges(
        ranges: list[tuple[int, int]],
    ) -> int:
        """
        Считает количество уникальных позиций
        в наборе потенциально пересекающихся
        полуоткрытых диапазонов.
        """

        if not ranges:
            return 0

        ranges = sorted(
            ranges,
            key=lambda item: (
                item[0],
                item[1],
            ),
        )

        merged: list[
            tuple[int, int]
        ] = [
            ranges[0]
        ]

        for start, end in ranges[1:]:

            old_start, old_end = (
                merged[-1]
            )

            if start <= old_end:

                merged[-1] = (
                    old_start,
                    max(
                        old_end,
                        end,
                    ),
                )

            else:

                merged.append(
                    (
                        start,
                        end,
                    )
                )

        return sum(
            end - start
            for start, end in merged
        )

@dataclass
class CheckResult:
    """
    Полный результат проверки документа.
    """

    filename: str

    total_words: int

    sources: list[SourceResult] = field(
        default_factory=list
    )

    # ==================================================
    # ОБЩЕЕ КОЛИЧЕСТВО ЗАИМСТВОВАННЫХ СЛОВ
    # ==================================================

    @property
    def matched_words(self) -> int:
        """
        Количество уникальных слов проверяемого
        документа, покрытых совпадениями.

        Используется document_start/document_end,
        поскольку именно они относятся
        к проверяемому тексту.
        """

        ranges: list[
            tuple[int, int]
        ] = []

        for source in self.sources:

            for fragment in source.fragments:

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
                    continue

                ranges.append(
                    (
                        start,
                        end,
                    )
                )

        if not ranges:
            return 0

        ranges.sort(
            key=lambda item: (
                item[0],
                item[1],
            )
        )

        merged: list[
            tuple[int, int]
        ] = [
            ranges[0]
        ]

        for start, end in ranges[1:]:

            old_start, old_end = (
                merged[-1]
            )

            if start <= old_end:

                merged[-1] = (
                    old_start,
                    max(
                        old_end,
                        end,
                    ),
                )

            else:

                merged.append(
                    (
                        start,
                        end,
                    )
                )

        return sum(
            end - start
            for start, end in merged
        )

    # ==================================================
    # ПРОЦЕНТ ЗАИМСТВОВАНИЯ
    # ==================================================

    @property
    def overall_percentage(self) -> float:
        """
        Общий процент заимствования.
        """

        if self.total_words <= 0:
            return 0.0

        value = (
            self.matched_words
            / self.total_words
            * 100.0
        )

        return round(
            min(
                100.0,
                max(
                    0.0,
                    value,
                ),
            ),
            2,
        )

    # ==================================================
    # ОРИГИНАЛЬНОСТЬ
    # ==================================================

    @property
    def originality_percentage(self) -> float:
        """
        Процент оригинальности документа.
        """

        value = (
            100.0
            - self.overall_percentage
        )

        return round(
            min(
                100.0,
                max(
                    0.0,
                    value,
                ),
            ),
            2,
        )

    # ==================================================
    # МАКСИМАЛЬНЫЙ ИСТОЧНИК
    # ==================================================

    @property
    def max_source_percentage(self) -> float:
        """
        Максимальный процент совпадения
        с одним источником.
        """

        if not self.sources:
            return 0.0

        return round(
            max(
                source.percentage
                for source in self.sources
            ),
            2,
        )

    # ==================================================
    # КОЛИЧЕСТВО ИСТОЧНИКОВ
    # ==================================================

    @property
    def source_count(self) -> int:
        """
        Количество найденных источников.
        """

        return len(
            self.sources
        )

    # ==================================================
    # ЕСТЬ ЛИ СОВПАДЕНИЯ
    # ==================================================

    @property
    def has_matches(self) -> bool:
        """
        Есть ли найденные совпадения.
        """

        return self.matched_words > 0

    # ==================================================
    # СТАТИСТИКА
    # ==================================================

    def statistics(
        self,
    ) -> dict[str, object]:
        """
        Краткая статистика проверки.
        """

        return {
            "filename": self.filename,

            "total_words": (
                self.total_words
            ),

            "matched_words": (
                self.matched_words
            ),

            "original_words": (
                self.total_words
                - self.matched_words
            ),

            "overall_percentage": (
                self.overall_percentage
            ),

            "originality_percentage": (
                self.originality_percentage
            ),

            "source_count": (
                self.source_count
            ),

            "max_source_percentage": (
                self.max_source_percentage
            ),
        }