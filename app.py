
from __future__ import annotations

import argparse
from pathlib import Path

from core.normalize import TextNormalizer
from core.parser import TextParser
from core.shingles import ShingleGenerator

from database.storage import Storage
from engine.checker import Checker


# ==========================================================
# INDEX
# ==========================================================

def command_index(
    directory: str,
    db_path: str = "database/_data/index.db",
) -> None:
    """
    Индексирует папку.
    """

    storage = Storage(
        db_path=db_path
    )

    try:
        from engine.indexer import Indexer

        indexer = Indexer(
            storage=storage
        )

        indexer.index_directory(
            directory
        )

    finally:
        storage.close()


# ==========================================================
# REBUILD
# ==========================================================

def command_rebuild(
    db_path: str = "database/_data/index.db",
) -> None:
    """
    Полностью перестраивает индекс.
    """

    storage = Storage(
        db_path=db_path
    )

    try:
        from engine.indexer import Indexer

        indexer = Indexer(
            storage=storage
        )

        indexer.rebuild_all()

    finally:
        storage.close()


# ==========================================================
# CHECK
# ==========================================================

def command_check(
    file_path: str,
    db_path: str = "database/_data/index.db",
) -> None:
    """
    Проверяет документ.
    """

    input_path = (
        Path(file_path)
        .resolve()
    )

    if not input_path.exists():
        raise FileNotFoundError(
            f"Файл не найден: {input_path}"
        )

    storage = Storage(
        db_path=db_path
    )

    try:
        checker = Checker(
            storage=storage
        )

        result = checker.check_file(
            str(input_path)
        )

        print()
        print(
            "НАЙДЕННЫЕ ИСТОЧНИКИ"
        )
        print()

        if not result.sources:

            print(
                "Совпадений не найдено."
            )

            return

        for index, source in enumerate(
            result.sources,
            start=1,
        ):

            print(
                f"{index}. "
                f"{source.filename}"
            )

            print(
                f"   Путь: "
                f"{source.path}"
            )

            print(
                f"   Совпадение: "
                f"{source.percentage:.2f}%"
            )

            print(
                f"   Совпало слов: "
                f"{source.matched_words}"
            )

            exact_matches = getattr(
                source,
                "exact_words",
                getattr(
                    source,
                    "exact_matches",
                    0,
                ),
            )

            lemma_matches = getattr(
                source,
                "lemma_words",
                getattr(
                    source,
                    "lemma_matches",
                    0,
                ),
            )

            print(
                f"   Точных слов: "
                f"{exact_matches}"
            )

            print(
                f"   Лемматических слов: "
                f"{lemma_matches}"
            )

            print(
                f"   Фрагментов: "
                f"{len(source.fragments)}"
            )

            print()

    finally:
        storage.close()


# ==========================================================
# REPORT
# ==========================================================

def command_report(
    file_path: str,
    db_path: str = "database/_data/index.db",
) -> None:
    """
    Проверяет документ и создаёт HTML-отчёт.
    """

    input_path = (
        Path(file_path)
        .resolve()
    )

    if not input_path.exists():
        raise FileNotFoundError(
            f"Файл не найден: {input_path}"
        )

    storage = Storage(
        db_path=db_path
    )

    try:

        checker = Checker(
            storage=storage
        )

        result = checker.check_file(
            str(input_path)
        )

        original_text = (
            input_path.read_text(
                encoding="utf-8",
                errors="replace",
            )
        )

        from engine.report import HTMLReport

        reporter = HTMLReport(
            output_dir="reports"
        )

        report_path = (
            reporter.generate(
                result=result,
                original_text=original_text,
            )
        )

        originality = (
            reporter.calculate_originality(
                result
            )
        )

        plagiarism = (
            100.0
            - originality
        )

        print()
        print(
            "=" * 60
        )
        print(
            "LOCAL PLAGIARISM"
        )
        print(
            "=" * 60
        )

        print(
            f"Документ: "
            f"{input_path.name}"
        )

        print(
            f"Всего слов: "
            f"{result.total_words}"
        )

        matched_words = getattr(
            result,
            "matched_words",
            None,
        )

        if matched_words is not None:

            print(
                f"Совпавших слов: "
                f"{matched_words}"
            )

        print(
            f"Источников: "
            f"{len(result.sources)}"
        )

        print(
            f"Оригинальность: "
            f"{originality:.2f}%"
        )

        print(
            f"Заимствования: "
            f"{plagiarism:.2f}%"
        )

        print(
            "-" * 60
        )

        print(
            "HTML-отчёт создан:"
        )

        print(
            Path(report_path)
            .resolve()
        )

        print(
            "=" * 60
        )

    finally:
        storage.close()


# ==========================================================
# DEBUG
# ==========================================================

def command_debug(
    file_path: str,
    db_path: str = "database/_data/index.db",
) -> None:
    """
    Подробная диагностика проверки документа.

    Показывает:

    - количество слов;
    - количество шинглов;
    - найденных кандидатов;
    - exact/lemma совпадения;
    - позиции совпадений;
    - итоговые фрагменты;
    - процент каждого источника.

    Проверяемый документ автоматически
    исключается из списка источников.
    """

    input_path = (
        Path(file_path)
        .resolve()
    )

    if not input_path.exists():

        raise FileNotFoundError(
            f"Файл не найден: {input_path}"
        )

    storage = Storage(
        db_path=db_path
    )

    try:

        # ==================================================
        # ЧТЕНИЕ
        # ==================================================

        original_text = (
            TextParser.read(
                str(input_path)
            )
        )

        text = (
            TextNormalizer.normalize(
                original_text
            )
        )

        words = text.split()

        generator = (
            ShingleGenerator(
                5
            )
        )

        shingles = list(
            generator.generate(
                text
            )
        )

        # ==================================================
        # ПОИСК
        # ==================================================

        from engine.searcher import Searcher

        searcher = Searcher(
            storage=storage,
            shingle_size=5,
        )

        # ==================================================
        # ОПРЕДЕЛЯЕМ ID ТЕКУЩЕГО ДОКУМЕНТА
        # ==================================================

        current_document_id = None

        current_document = (
            storage.get_document_by_path(
                str(input_path)
            )
        )

        if current_document is not None:

            try:
                current_document_id = int(
                    current_document[0]
                )
            except (
                TypeError,
                ValueError,
            ):
                current_document_id = None

        # ==================================================
        # КАНДИДАТЫ
        # ==================================================

        candidates = (
            searcher.find_candidates(
                shingles,
                min_matches=1,
                limit=50,
                exclude_document_id=(
                    current_document_id
                ),
            )
        )

        # ==================================================
        # ЗАГОЛОВОК
        # ==================================================

        print()
        print(
            "=" * 60
        )
        print(
            "LOCAL PLAGIARISM DEBUG"
        )
        print(
            "=" * 60
        )

        print(
            f"Документ: "
            f"{input_path.name}"
        )

        print(
            f"Слов: "
            f"{len(words)}"
        )

        print(
            f"Шинглов: "
            f"{len(shingles)}"
        )

        if current_document_id is not None:

            print(
                f"ID документа: "
                f"{current_document_id}"
            )

        print()

        # ==================================================
        # КАНДИДАТЫ
        # ==================================================

        print(
            "КАНДИДАТЫ"
        )

        print(
            "-" * 60
        )

        if not candidates:

            print(
                "Кандидаты не найдены."
            )

        else:

            print(
                f"{'ID':<6}"
                f"{'Файл':<25}"
                f"{'Exact':<10}"
                f"{'Lemma':<10}"
                f"{'Всего':<10}"
            )

            print(
                "-" * 60
            )

            for candidate in candidates:

                # Дополнительная защита.
                # Даже если Searcher по какой-то причине
                # вернул текущий документ, здесь он будет
                # исключён.
                if (
                    current_document_id is not None
                    and candidate.document_id
                    == current_document_id
                ):
                    continue

                document = (
                    storage
                    .get_document_by_id(
                        candidate.document_id
                    )
                )

                if document is None:
                    continue

                filename = str(
                    document[2]
                )

                print(
                    f"{candidate.document_id:<6}"
                    f"{filename[:24]:<25}"
                    f"{candidate.exact_matches:<10}"
                    f"{candidate.lemma_matches:<10}"
                    f"{candidate.matches:<10}"
                )

        print()

        # ==================================================
        # ПОЗИЦИИ
        # ==================================================

        print(
            "ПОЗИЦИИ СОВПАДЕНИЙ"
        )

        print(
            "-" * 60
        )

        for candidate in candidates:

            # Никогда не показываем позиции
            # самого проверяемого документа.
            if (
                current_document_id is not None
                and candidate.document_id
                == current_document_id
            ):
                continue

            document = (
                storage
                .get_document_by_id(
                    candidate.document_id
                )
            )

            if document is None:
                continue

            source_filename = str(
                document[2]
            )

            positions = (
                searcher
                .get_matching_positions(
                    shingles,
                    candidate.document_id,
                )
            )

            print()
            print(
                f"{source_filename} "
                f"(ID={candidate.document_id})"
            )

            print(
                f"Количество позиций: "
                f"{len(positions)}"
            )

            if positions:

                preview = positions[:30]

                print(
                    "Первые позиции:"
                )

                for item in preview:

                    if len(item) == 3:

                        (
                            document_position,
                            source_position,
                            match_type,
                        ) = item

                    else:

                        (
                            document_position,
                            source_position,
                        ) = item

                        match_type = (
                            "exact"
                        )

                    print(
                        f"документ "
                        f"{document_position:>4}"
                        f" -> источник "
                        f"{source_position:>4}"
                        f"  [{match_type}]"
                    )

                if len(positions) > 30:

                    print(
                        f"  ... ещё "
                        f"{len(positions) - 30}"
                    )

        # ==================================================
        # ПОЛНАЯ ПРОВЕРКА
        # ==================================================

        print()
        print(
            "ИТОГОВОЕ СРАВНЕНИЕ"
        )

        print(
            "-" * 60
        )

        checker = Checker(
            storage=storage,
            shingle_size=5,
        )

        result = checker.check_file(
            str(input_path),
            min_matches=1,
            max_sources=50,
        )

        if not result.sources:

            print(
                "Итоговых источников не найдено."
            )

        else:

            for index, source in enumerate(
                result.sources,
                start=1,
            ):

                print()
                print(
                    f"{index}. "
                    f"{source.filename}"
                )

                print(
                    f"   ID: "
                    f"{source.document_id}"
                )

                print(
                    f"   Процент: "
                    f"{source.percentage:.2f}%"
                )

                print(
                    f"   Совпало слов: "
                    f"{source.matched_words}"
                )

                exact_words = getattr(
                    source,
                    "exact_words",
                    getattr(
                        source,
                        "exact_matches",
                        0,
                    ),
                )

                lemma_words = getattr(
                    source,
                    "lemma_words",
                    getattr(
                        source,
                        "lemma_matches",
                        0,
                    ),
                )

                print(
                    f"   Точных слов: "
                    f"{exact_words}"
                )

                print(
                    f"   Лемматических слов: "
                    f"{lemma_words}"
                )

                print(
                    f"   Фрагментов: "
                    f"{len(source.fragments)}"
                )

                for fragment_index, fragment in enumerate(
                    source.fragments,
                    start=1,
                ):

                    match_type = getattr(
                        fragment,
                        "match_type",
                        "exact",
                    )

                    if hasattr(
                        match_type,
                        "value",
                    ):
                        match_type = (
                            match_type.value
                        )

                    print(
                        f"   Фрагмент #{fragment_index}:"
                    )

                    print(
                        f"      "
                        f"document "
                        f"{fragment.document_start}"
                        f"-"
                        f"{fragment.document_end}"
                    )

                    print(
                        f"      "
                        f"source "
                        f"{fragment.source_start}"
                        f"-"
                        f"{fragment.source_end}"
                    )

                    print(
                        f"      "
                        f"слов: "
                        f"{fragment.words}"
                    )

                    print(
                        f"      "
                        f"тип: "
                        f"{match_type}"
                    )

        # ==================================================
        # ЗАВЕРШЕНИЕ
        # ==================================================

        print()
        print(
            "=" * 60
        )
        print(
            "DEBUG ЗАВЕРШЁН"
        )
        print(
            "=" * 60
        )

    finally:
        storage.close()


# ==========================================================
# ARGUMENT PARSER
# ==========================================================

def build_parser() -> argparse.ArgumentParser:
    """
    Создаёт CLI-парсер.
    """

    parser = argparse.ArgumentParser(
        description="Local Anti-Plagiarism"
    )

    parser.add_argument(
        "--db-path",
        default="database/_data/index.db",
        help=(
            "Путь к SQLite-базе индекса "
            "(по умолчанию: database/_data/index.db)"
        ),
    )

    subparsers = (
        parser.add_subparsers(
            dest="command",
            required=True,
        )
    )

    # ==================================================
    # INDEX
    # ==================================================

    index_parser = (
        subparsers.add_parser(
            "index",
            help="Индексировать папку",
        )
    )

    index_parser.add_argument(
        "directory",
        help="Папка с документами",
    )

    # ==================================================
    # REBUILD
    # ==================================================

    subparsers.add_parser(
        "rebuild",
        help="Полностью перестроить индекс",
    )

    # ==================================================
    # CHECK
    # ==================================================

    check_parser = (
        subparsers.add_parser(
            "check",
            help="Проверить документ",
        )
    )

    check_parser.add_argument(
        "file",
        help="Путь к проверяемому файлу",
    )

    # ==================================================
    # REPORT
    # ==================================================

    report_parser = (
        subparsers.add_parser(
            "report",
            help=(
                "Проверить документ "
                "и создать HTML-отчёт"
            ),
        )
    )

    report_parser.add_argument(
        "file",
        help="Путь к проверяемому файлу",
    )

    # ==================================================
    # DEBUG
    # ==================================================

    debug_parser = (
        subparsers.add_parser(
            "debug",
            help=(
                "Подробно диагностировать "
                "совпадения"
            ),
        )
    )

    debug_parser.add_argument(
        "file",
        help="Путь к проверяемому файлу",
    )

    return parser


# ==========================================================
# MAIN
# ==========================================================

def main() -> None:
    """
    Точка входа программы.
    """

    parser = build_parser()

    args = parser.parse_args()

    if args.command == "index":

        command_index(
            args.directory,
            db_path=args.db_path,
        )

    elif args.command == "rebuild":

        command_rebuild(
            db_path=args.db_path
        )

    elif args.command == "check":

        command_check(
            args.file,
            db_path=args.db_path,
        )

    elif args.command == "report":

        command_report(
            args.file,
            db_path=args.db_path,
        )

    elif args.command == "debug":

        command_debug(
            args.file,
            db_path=args.db_path,
        )


# ==========================================================
# ENTRY POINT
# ==========================================================

if __name__ == "__main__":
    main()

