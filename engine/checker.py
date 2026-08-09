from __future__ import annotations

from pathlib import Path

from core.normalize import TextNormalizer
from core.parser import TextParser
from core.shingles import ShingleGenerator

from database.storage import Storage

from engine.comparer import Comparer
from engine.result import (
    CheckResult,
    SourceResult,
)


class Checker:
    """
    Основной движок проверки документа.

    Выполняет:

    1. чтение документа;
    2. нормализацию;
    3. построение шинглов;
    4. поиск кандидатов;
    5. exact-сравнение;
    6. lemma-сравнение;
    7. построение фрагментов;
    8. исключение самого документа;
    9. объединение одинаковых источников;
    10. расчёт итогового результата.
    """

    def __init__(
        self,
        storage: Storage,
        shingle_size: int = 5,
    ) -> None:

        self.storage = storage

        self.generator = (
            ShingleGenerator(
                shingle_size
            )
        )

        self.comparer = Comparer(
            shingle_size
        )

        from engine.searcher import Searcher

        self.searcher = Searcher(
            storage=storage,
            shingle_size=shingle_size,
        )

    # ==================================================
    # ПРОВЕРКА ФАЙЛА
    # ==================================================

    def check_file(
        self,
        path: str,
        min_matches: int = 2,
        max_sources: int = 50,
    ) -> CheckResult:
        """
        Проверяет один документ.

        Одинаковые файлы в базе определяются
        по SHA-256 и отображаются как один источник.
        """

        input_path = (
            Path(path)
            .resolve()
        )

        if not input_path.exists():

            raise FileNotFoundError(
                f"Файл не найден: {input_path}"
            )

        # ==================================================
        # ID ПРОВЕРЯЕМОГО ДОКУМЕНТА
        # ==================================================

        checking_document = (
            self.storage.get_document(
                str(input_path)
            )
        )

        checking_document_id: int | None = None

        if checking_document is not None:

            checking_document_id = int(
                checking_document[0]
            )

        # ==================================================
        # ЧТЕНИЕ
        # ==================================================

        original_text = (
            TextParser.read(
                str(input_path)
            )
        )

        # ==================================================
        # НОРМАЛИЗАЦИЯ
        # ==================================================

        text = (
            TextNormalizer.normalize(
                original_text
            )
        )

        words = text.split()

        total_words = len(words)

        result = CheckResult(
            filename=str(input_path),
            total_words=total_words,
        )

        # ==================================================
        # СЛИШКОМ КОРОТКИЙ ДОКУМЕНТ
        # ==================================================

        if (
            total_words
            < self.generator.size
        ):
            return result

        # ==================================================
        # ПОСТРОЕНИЕ ШИНГЛОВ
        # ==================================================

        shingles = list(
            self.generator.generate(
                text
            )
        )

        if not shingles:
            return result

        # ==================================================
        # ПОИСК КАНДИДАТОВ
        # ==================================================

        candidates = (
            self.searcher.find_candidates(
                shingles,
                min_matches=min_matches,
                limit=max_sources,
            )
        )

        # ==================================================
        # ОДИН SHA-256 = ОДИН ИСТОЧНИК
        # ==================================================

        best_by_checksum: dict[
            str,
            SourceResult,
        ] = {}

        # ==================================================
        # СРАВНЕНИЕ
        # ==================================================

        for candidate in candidates:

            # --------------------------------------------------
            # ИСКЛЮЧАЕМ САМ ДОКУМЕНТ
            # --------------------------------------------------

            if (
                checking_document_id is not None
                and
                candidate.document_id
                == checking_document_id
            ):
                continue

            # --------------------------------------------------
            # ДОКУМЕНТ ИСТОЧНИКА
            # --------------------------------------------------

            document = (
                self.storage
                .get_document_by_id(
                    candidate.document_id
                )
            )

            if document is None:
                continue

            source_id = int(
                document[0]
            )

            source_path = str(
                Path(
                    document[1]
                ).resolve()
            )

            source_filename = str(
                document[2]
            )

            source_checksum = str(
                document[5]
            )

            # --------------------------------------------------
            # ДОПОЛНИТЕЛЬНАЯ ЗАЩИТА
            # --------------------------------------------------

            if (
                source_path
                == str(input_path)
            ):
                continue

            # --------------------------------------------------
            # ПОЗИЦИИ
            # --------------------------------------------------

            positions = (
                self.searcher
                .get_matching_positions(
                    shingles,
                    source_id,
                )
            )

            if not positions:
                continue

            # --------------------------------------------------
            # СРАВНЕНИЕ
            # --------------------------------------------------

            comparison = (
                self.comparer.compare(
                    document_id=source_id,
                    total_words=total_words,
                    positions=positions,
                )
            )

            if not comparison.fragments:
                continue

            # --------------------------------------------------
            # SOURCE RESULT
            #
            # ВАЖНО:
            # exact_words и lemma_words
            # вычисляются автоматически
            # из fragments.
            # --------------------------------------------------

            source_result = SourceResult(
                document_id=source_id,
                filename=source_filename,
                path=source_path,
                percentage=float(
                    comparison.percentage
                ),
                matched_words=int(
                    comparison.matched_words
                ),
                fragments=list(
                    comparison.fragments
                ),
            )

            # --------------------------------------------------
            # ДЕДУПЛИКАЦИЯ ПО SHA-256
            # --------------------------------------------------

            old_result = (
                best_by_checksum.get(
                    source_checksum
                )
            )

            if old_result is None:

                best_by_checksum[
                    source_checksum
                ] = source_result

                continue

            # --------------------------------------------------
            # СРАВНИВАЕМ ДВА ОДИНАКОВЫХ ФАЙЛА
            # --------------------------------------------------

            new_score = (
                source_result.percentage,
                source_result.matched_words,
                len(
                    source_result.fragments
                ),
            )

            old_score = (
                old_result.percentage,
                old_result.matched_words,
                len(
                    old_result.fragments
                ),
            )

            if new_score > old_score:

                best_by_checksum[
                    source_checksum
                ] = source_result

        # ==================================================
        # ИТОГОВЫЕ ИСТОЧНИКИ
        # ==================================================

        result.sources = list(
            best_by_checksum.values()
        )

        # ==================================================
        # СОРТИРОВКА
        # ==================================================

        result.sources.sort(
            key=lambda source: (
                source.percentage,
                source.matched_words,
                len(
                    source.fragments
                ),
            ),
            reverse=True,
        )

        # ==================================================
        # ОГРАНИЧЕНИЕ
        # ==================================================

        if (
            len(result.sources)
            > max_sources
        ):

            result.sources = (
                result.sources[
                    :max_sources
                ]
            )

        return result