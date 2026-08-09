from __future__ import annotations

from dataclasses import dataclass

from core.lemmatizer import Lemmatizer
from core.shingles import Shingle
from database.storage import Storage


@dataclass(frozen=True)
class Candidate:
    """
    Кандидат на источник заимствования.

    exact_matches
        Количество уникальных точных совпадений.

    lemma_matches
        Количество уникальных лемматических совпадений,
        которые НЕ были одновременно exact.

    matches
        Общее количество уникальных совпадений.
    """

    document_id: int
    matches: int
    exact_matches: int = 0
    lemma_matches: int = 0


class Searcher:
    """
    Двухуровневый поиск:

        1. exact
        2. lemma

    Приоритет:

        exact > lemma

    Для каждой пары:

        (document_position, source_position)

    может существовать только один тип совпадения.

    Если пара найдена и exact, и lemma,
    она считается exact.

    get_matching_positions() возвращает:

        (
            document_position,
            source_position,
            match_type,
        )

    где match_type:

        "exact"
        "lemma"
    """

    def __init__(
        self,
        storage: Storage,
        shingle_size: int = 5,
    ) -> None:

        if shingle_size < 2:
            raise ValueError(
                "Размер шингла должен быть >= 2"
            )

        self.storage = storage
        self.shingle_size = shingle_size

    # ==========================================================
    # EXACT
    # ==========================================================

    def _find_exact_rows(
        self,
        shingles: list[Shingle],
    ) -> list[tuple]:

        if not shingles:
            return []

        hashes = []

        for shingle in shingles:
            try:
                hashes.append(
                    str(shingle.hash)
                )
            except Exception:
                continue

        if not hashes:
            return []

        return list(
            self.storage.find_shingle_matches(
                hashes
            )
        )

    # ==========================================================
    # LEMMA
    # ==========================================================

    def _build_lemma_shingles(
        self,
        shingles: list[Shingle],
    ) -> list[tuple[str, int]]:

        result: list[
            tuple[str, int]
        ] = []

        if not shingles:
            return result

        import xxhash

        for shingle in shingles:

            try:
                text = str(
                    shingle.text
                ).strip()
            except Exception:
                continue

            if not text:
                continue

            try:
                lemmas = (
                    Lemmatizer.lemmatize(
                        text
                    )
                )
            except Exception:
                continue

            if not lemmas:
                continue

            if len(lemmas) != self.shingle_size:
                continue

            lemma_text = " ".join(
                str(item)
                for item in lemmas
            ).strip()

            if not lemma_text:
                continue

            lemma_hash = str(
                xxhash.xxh64_intdigest(
                    lemma_text.encode(
                        "utf-8"
                    )
                )
            )

            try:
                position = int(
                    shingle.position
                )
            except (
                TypeError,
                ValueError,
            ):
                continue

            if position < 0:
                continue

            result.append(
                (
                    lemma_hash,
                    position,
                )
            )

        return result

    # ==========================================================
    # NORMALIZE EXACT ROWS
    # ==========================================================

    @staticmethod
    def _normalize_exact_rows(
        rows: list[tuple],
    ) -> list[
        tuple[int, int, int]
    ]:

        result: set[
            tuple[int, int, int]
        ] = set()

        for row in rows:

            if len(row) < 3:
                continue

            try:
                raw_hash = row[0]

                document_id = int(
                    row[1]
                )

                source_position = int(
                    row[2]
                )

                hash_value = int(
                    raw_hash
                )

            except (
                TypeError,
                ValueError,
            ):
                continue

            if document_id < 0:
                continue

            if source_position < 0:
                continue

            result.add(
                (
                    document_id,
                    source_position,
                    hash_value,
                )
            )

        return list(result)

    # ==========================================================
    # NORMALIZE LEMMA ROWS
    # ==========================================================

    @staticmethod
    def _normalize_lemma_rows(
        rows: list[tuple],
    ) -> list[
        tuple[int, int, int]
    ]:

        result: set[
            tuple[int, int, int]
        ] = set()

        for row in rows:

            if len(row) < 3:
                continue

            try:
                raw_hash = row[0]

                document_id = int(
                    row[1]
                )

                source_position = int(
                    row[2]
                )

                hash_value = int(
                    raw_hash
                )

            except (
                TypeError,
                ValueError,
            ):
                continue

            if document_id < 0:
                continue

            if source_position < 0:
                continue

            result.add(
                (
                    document_id,
                    source_position,
                    hash_value,
                )
            )

        return list(result)

    # ==========================================================
    # QUERY EXACT MAP
    # ==========================================================

    @staticmethod
    def _build_exact_query_map(
        shingles: list[Shingle],
    ) -> dict[
        int,
        list[int],
    ]:

        result: dict[
            int,
            list[int],
        ] = {}

        for shingle in shingles:

            try:
                hash_value = int(
                    shingle.hash
                )

                position = int(
                    shingle.position
                )

            except (
                TypeError,
                ValueError,
            ):
                continue

            if position < 0:
                continue

            result.setdefault(
                hash_value,
                [],
            ).append(
                position
            )

        return result

    # ==========================================================
    # QUERY LEMMA MAP
    # ==========================================================

    @staticmethod
    def _build_lemma_query_map(
        lemma_shingles: list[
            tuple[str, int]
        ],
    ) -> dict[
        int,
        list[int],
    ]:

        result: dict[
            int,
            list[int],
        ] = {}

        for (
            lemma_hash,
            document_position,
        ) in lemma_shingles:

            try:
                hash_value = int(
                    lemma_hash
                )

                position = int(
                    document_position
                )

            except (
                TypeError,
                ValueError,
            ):
                continue

            if position < 0:
                continue

            result.setdefault(
                hash_value,
                [],
            ).append(
                position
            )

        return result

    # ==========================================================
    # EXACT POSITIONS
    # ==========================================================

    def _find_exact_positions(
        self,
        shingles: list[Shingle],
        document_id: int | None = None,
    ) -> dict[
        int,
        set[tuple[int, int]],
    ]:

        result: dict[
            int,
            set[tuple[int, int]],
        ] = {}

        if not shingles:
            return result

        query_map = (
            self._build_exact_query_map(
                shingles
            )
        )

        if not query_map:
            return result

        rows_raw = (
            self._find_exact_rows(
                shingles
            )
        )

        rows = (
            self._normalize_exact_rows(
                rows_raw
            )
        )

        for (
            row_document_id,
            source_position,
            hash_value,
        ) in rows:

            if (
                document_id is not None
                and row_document_id
                != document_id
            ):
                continue

            query_positions = (
                query_map.get(
                    hash_value,
                    [],
                )
            )

            for document_position in (
                query_positions
            ):

                result.setdefault(
                    row_document_id,
                    set(),
                ).add(
                    (
                        document_position,
                        source_position,
                    )
                )

        return result

    # ==========================================================
    # LEMMA POSITIONS
    # ==========================================================

    def _find_lemma_positions(
        self,
        shingles: list[Shingle],
        document_id: int | None = None,
    ) -> dict[
        int,
        set[tuple[int, int]],
    ]:

        result: dict[
            int,
            set[tuple[int, int]],
        ] = {}

        if not shingles:
            return result

        lemma_shingles = (
            self._build_lemma_shingles(
                shingles
            )
        )

        if not lemma_shingles:
            return result

        query_map = (
            self._build_lemma_query_map(
                lemma_shingles
            )
        )

        if not query_map:
            return result

        lemma_hashes = [
            lemma_hash
            for (
                lemma_hash,
                _position,
            ) in lemma_shingles
        ]

        rows_raw = (
            self.storage
            .find_lemma_shingle_matches(
                lemma_hashes
            )
        )

        rows = (
            self._normalize_lemma_rows(
                rows_raw
            )
        )

        for (
            row_document_id,
            source_position,
            hash_value,
        ) in rows:

            if (
                document_id is not None
                and row_document_id
                != document_id
            ):
                continue

            query_positions = (
                query_map.get(
                    hash_value,
                    [],
                )
            )

            for document_position in (
                query_positions
            ):

                result.setdefault(
                    row_document_id,
                    set(),
                ).add(
                    (
                        document_position,
                        source_position,
                    )
                )

        return result

    # ==========================================================
    # MERGE EXACT + LEMMA
    # ==========================================================

    @staticmethod
    def _merge_positions(
        exact_positions: set[
            tuple[int, int]
        ],
        lemma_positions: set[
            tuple[int, int]
        ],
    ) -> tuple[
        set[tuple[int, int]],
        set[tuple[int, int]],
    ]:
        """
        Возвращает:

            exact
            lemma_only

        exact имеет абсолютный приоритет.

        Если:

            exact = {(0, 10)}

            lemma = {(0, 10), (1, 11)}

        результат:

            exact =
                {(0, 10)}

            lemma_only =
                {(1, 11)}
        """

        exact = set(
            exact_positions
        )

        lemma_only = (
            set(lemma_positions)
            - exact
        )

        return (
            exact,
            lemma_only,
        )

    # ==========================================================
    # FIND CANDIDATES
    # ==========================================================

    def find_candidates(
        self,
        shingles: list[Shingle],
        min_matches: int = 2,
        limit: int = 50,
        exclude_document_id: int | None = None,
    ) -> list[Candidate]:
        """
        Находит документы-кандидаты.

        Алгоритм:

            1. exact search
            2. lemma search
            3. exact > lemma
            4. удаление дублей
            5. исключение текущего документа
            6. подсчёт статистики
            7. сортировка

        min_matches относится к общему количеству
        уникальных позиций после объединения.
        """

        if not shingles:
            return []

        try:
            min_matches = max(
                1,
                int(min_matches),
            )
        except (
            TypeError,
            ValueError,
        ):
            min_matches = 1

        try:
            limit = max(
                1,
                int(limit),
            )
        except (
            TypeError,
            ValueError,
        ):
            limit = 50

        if exclude_document_id is not None:

            try:
                exclude_document_id = int(
                    exclude_document_id
                )
            except (
                TypeError,
                ValueError,
            ):
                exclude_document_id = None

        # ------------------------------------------------------
        # EXACT
        # ------------------------------------------------------

        exact_positions = (
            self._find_exact_positions(
                shingles
            )
        )

        # ------------------------------------------------------
        # LEMMA
        # ------------------------------------------------------

        lemma_positions = (
            self._find_lemma_positions(
                shingles
            )
        )

        # ------------------------------------------------------
        # ALL DOCUMENTS
        # ------------------------------------------------------

        document_ids = (
            set(exact_positions.keys())
            |
            set(lemma_positions.keys())
        )

        candidates: list[
            Candidate
        ] = []

        for document_id in document_ids:

            if (
                exclude_document_id is not None
                and document_id
                == exclude_document_id
            ):
                continue

            exact_set = (
                exact_positions.get(
                    document_id,
                    set(),
                )
            )

            lemma_set = (
                lemma_positions.get(
                    document_id,
                    set(),
                )
            )

            (
                exact_set,
                lemma_only,
            ) = self._merge_positions(
                exact_set,
                lemma_set,
            )

            exact_matches = len(
                exact_set
            )

            lemma_matches = len(
                lemma_only
            )

            matches = (
                exact_matches
                + lemma_matches
            )

            if matches < min_matches:
                continue

            candidates.append(
                Candidate(
                    document_id=document_id,
                    matches=matches,
                    exact_matches=exact_matches,
                    lemma_matches=lemma_matches,
                )
            )

        # ------------------------------------------------------
        # SORT
        # ------------------------------------------------------

        candidates.sort(
            key=lambda item: (
                -item.matches,
                -item.exact_matches,
                -item.lemma_matches,
                item.document_id,
            )
        )

        return candidates[:limit]

    # ==========================================================
    # GET MATCHING POSITIONS
    # ==========================================================

    def get_matching_positions(
        self,
        shingles: list[Shingle],
        document_id: int,
    ) -> list[
        tuple[int, int, str]
    ]:
        """
        Возвращает все уникальные совпадения
        с указанным документом.

        Формат:

            (
                document_position,
                source_position,
                "exact",
            )

        или:

            (
                document_position,
                source_position,
                "lemma",
            )

        exact имеет приоритет над lemma.
        """

        if not shingles:
            return []

        try:
            document_id = int(
                document_id
            )
        except (
            TypeError,
            ValueError,
        ):
            return []

        exact_positions = (
            self._find_exact_positions(
                shingles,
                document_id=document_id,
            )
        )

        lemma_positions = (
            self._find_lemma_positions(
                shingles,
                document_id=document_id,
            )
        )

        exact_set = (
            exact_positions.get(
                document_id,
                set(),
            )
        )

        lemma_set = (
            lemma_positions.get(
                document_id,
                set(),
            )
        )

        (
            exact_set,
            lemma_only,
        ) = self._merge_positions(
            exact_set,
            lemma_set,
        )

        result: list[
            tuple[int, int, str]
        ] = []

        for (
            document_position,
            source_position,
        ) in exact_set:

            result.append(
                (
                    document_position,
                    source_position,
                    "exact",
                )
            )

        for (
            document_position,
            source_position,
        ) in lemma_only:

            result.append(
                (
                    document_position,
                    source_position,
                    "lemma",
                )
            )

        result.sort(
            key=lambda item: (
                item[0],
                item[1],
                0
                if item[2] == "exact"
                else 1,
            )
        )

        return result

    # ==========================================================
    # MATCHING STATISTICS
    # ==========================================================

    def get_matching_statistics(
        self,
        shingles: list[Shingle],
        document_id: int,
    ) -> dict[str, int]:
        """
        Статистика совпадений.

        Возвращает:

            {
                "exact": ...,
                "lemma": ...,
                "total": ...
            }

        exact + lemma = total

        При этом одна и та же позиция
        не может одновременно учитываться
        как exact и lemma.
        """

        positions = (
            self.get_matching_positions(
                shingles,
                document_id,
            )
        )

        exact = 0
        lemma = 0

        for (
            _document_position,
            _source_position,
            match_type,
        ) in positions:

            if match_type == "exact":
                exact += 1

            elif match_type == "lemma":
                lemma += 1

        return {
            "exact": exact,
            "lemma": lemma,
            "total": exact + lemma,
        }