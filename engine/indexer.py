from __future__ import annotations

import xxhash
from pathlib import Path

from core.lemmatizer import Lemmatizer
from core.normalize import TextNormalizer
from core.parser import TextParser
from core.shingles import ShingleGenerator
from database.storage import Storage


class Indexer:
    """
    Индексатор локальной базы документов.

    Создаёт два индекса:

    1. shingles
       Точные совпадения.

    2. lemma_shingles
       Совпадения по нормальным формам слов.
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

        self.shingle_generator = (
            ShingleGenerator(
                size=shingle_size
            )
        )

    # ======================================================
    # INDEX DIRECTORY
    # ======================================================

    def index_directory(
        self,
        directory: str,
    ) -> None:
        """
        Индексирует все поддерживаемые документы
        в папке и подпапках.
        """

        directory_path = Path(
            directory
        ).resolve()

        if not directory_path.exists():

            raise FileNotFoundError(
                f"Папка не найдена: "
                f"{directory_path}"
            )

        if not directory_path.is_dir():

            raise NotADirectoryError(
                f"Это не папка: "
                f"{directory_path}"
            )

        files = self._find_files(
            directory_path
        )

        if not files:

            print(
                "В папке нет документов."
            )

            return

        print(
            f"Найдено документов: "
            f"{len(files)}"
        )

        print()

        for number, file_path in enumerate(
            files,
            start=1,
        ):

            print(
                f"[{number}/{len(files)}] "
                f"{file_path.name}"
            )

            try:

                self.index_file(
                    str(file_path)
                )

            except Exception as exc:

                print(
                    f"  ОШИБКА: {exc}"
                )

    # ======================================================
    # INDEX FILE
    # ======================================================

    def index_file(
        self,
        file_path: str,
    ) -> None:
        """
        Индексирует один документ.
        """

        path = Path(
            file_path
        ).resolve()

        if not path.exists():

            raise FileNotFoundError(
                f"Файл не найден: {path}"
            )

        if not path.is_file():

            raise ValueError(
                f"Это не файл: {path}"
            )

        # --------------------------------------------------
        # Читаем документ
        # --------------------------------------------------

        text = TextParser.read(
            str(path)
        )

        if not text.strip():

            print(
                "  Пропуск: пустой документ."
            )

            return

        # --------------------------------------------------
        # Контрольная сумма
        # --------------------------------------------------

        checksum = (
            Storage.file_checksum(path)
        )

        # --------------------------------------------------
        # Ищем документ в базе
        # --------------------------------------------------

        existing = (
            self.storage.get_document(
                str(path)
            )
        )

        # ==================================================
        # НОВЫЙ ДОКУМЕНТ
        # ==================================================

        if existing is None:

            document_id = (
                self.storage.add_document(
                    path=str(path),
                    checksum=checksum,
                )
            )

            print(
                f"  Новый документ. "
                f"ID={document_id}"
            )

            need_exact_index = True
            need_lemma_index = True

        # ==================================================
        # СУЩЕСТВУЮЩИЙ ДОКУМЕНТ
        # ==================================================

        else:

            document_id = int(
                existing[0]
            )

            old_checksum = str(
                existing[5]
            )

            exact_count = (
                self._get_document_exact_count(
                    document_id
                )
            )

            lemma_count = (
                self._get_document_lemma_count(
                    document_id
                )
            )

            # ----------------------------------------------
            # Документ изменился
            # ----------------------------------------------

            if old_checksum != checksum:

                print(
                    "  Документ изменён. "
                    "Переиндексация..."
                )

                self._delete_indexes(
                    document_id
                )

                self.storage.update_document_checksum(
                    document_id=document_id,
                    checksum=checksum,
                    path=str(path),
                )

                need_exact_index = True
                need_lemma_index = True

            # ----------------------------------------------
            # Документ не изменился
            # ----------------------------------------------

            else:

                need_exact_index = (
                    exact_count == 0
                )

                need_lemma_index = (
                    lemma_count == 0
                )

                if (
                    not need_exact_index
                    and not need_lemma_index
                ):

                    print(
                        "  Без изменений."
                    )

                    return

                if need_exact_index:

                    print(
                        "  Точный индекс отсутствует. "
                        "Создаём..."
                    )

                if need_lemma_index:

                    print(
                        "  Лемматический индекс отсутствует. "
                        "Создаём..."
                    )

        # --------------------------------------------------
        # Нормализация
        # --------------------------------------------------

        normalized = (
            TextNormalizer.normalize(
                text
            )
        )

        # ==================================================
        # EXACT SHINGLES
        # ==================================================

        if need_exact_index:

            exact_shingles = list(
                self.shingle_generator.generate(
                    normalized
                )
            )

            if exact_shingles:

                self.storage.add_shingles(
                    document_id=document_id,
                    shingles=exact_shingles,
                )

            print(
                f"  Точных шинглов: "
                f"{len(exact_shingles)}"
            )

        # ==================================================
        # LEMMA SHINGLES
        # ==================================================

        if need_lemma_index:

            lemma_words = (
                Lemmatizer.lemmatize(
                    normalized
                )
            )

            lemma_shingles = (
                self._build_lemma_shingles(
                    lemma_words
                )
            )

            if lemma_shingles:

                self.storage.add_lemma_shingles(
                    document_id=document_id,
                    shingles=lemma_shingles,
                )

            print(
                f"  Лемматических шинглов: "
                f"{len(lemma_shingles)}"
            )

        print(
            "  Готово."
        )

    # ======================================================
    # REBUILD ALL
    # ======================================================

    def rebuild_all(
        self,
    ) -> None:
        """
        Полностью перестраивает индексы
        всех документов, уже находящихся
        в базе.

        Документы читаются с диска заново.
        """

        documents = (
            self.storage.get_all_documents()
        )

        if not documents:

            print(
                "В базе нет документов."
            )

            return

        total = len(
            documents
        )

        print(
            f"Полная переиндексация: "
            f"{total} документов"
        )

        print()

        for number, document in enumerate(
            documents,
            start=1,
        ):

            document_id = int(
                document[0]
            )

            path = Path(
                document[1]
            )

            print(
                f"[{number}/{total}] "
                f"{path.name}"
            )

            if not path.exists():

                print(
                    "  Файл не найден. "
                    "Пропуск."
                )

                continue

            if not path.is_file():

                print(
                    "  Это не файл. "
                    "Пропуск."
                )

                continue

            try:

                # ------------------------------------------
                # Полностью удаляем старые индексы
                # ------------------------------------------

                self.storage.delete_document_indexes(
                    document_id
                )

                # ------------------------------------------
                # Сбрасываем checksum.
                #
                # index_file() воспримет документ
                # как изменённый и создаст оба индекса.
                # ------------------------------------------

                self.storage.conn.execute(
                    """
                    UPDATE documents
                    SET checksum = ''
                    WHERE id = ?
                    """,
                    (document_id,),
                )

                self.storage.conn.commit()

                # ------------------------------------------
                # Строим индексы заново
                # ------------------------------------------

                self.index_file(
                    str(path)
                )

            except Exception as exc:

                print(
                    f"  ОШИБКА: {exc}"
                )

            print()

        print(
            "Переиндексация завершена."
        )

    # ======================================================
    # FIND FILES
    # ======================================================

    @staticmethod
    def _find_files(
        directory: Path,
    ) -> list[Path]:
        """
        Ищет поддерживаемые текстовые файлы.
        """

        extensions = {
            ".txt",
            ".text",
            ".md",
            ".csv",
            ".log",
        }

        files: list[Path] = []

        for path in directory.rglob("*"):

            if not path.is_file():
                continue

            if path.name.startswith(
                "~$"
            ):
                continue

            if path.suffix.lower() not in extensions:
                continue

            files.append(path)

        files.sort(
            key=lambda item: str(
                item
            ).lower()
        )

        return files

    # ======================================================
    # BUILD LEMMA SHINGLES
    # ======================================================

    def _build_lemma_shingles(
        self,
        words: list[str],
    ) -> list[tuple[str, int]]:
        """
        Строит шинглы из лемм.

        Возвращает:

            [
                (hash, position),
                ...
            ]
        """

        if len(words) < self.shingle_size:

            return []

        result: list[
            tuple[str, int]
        ] = []

        for position in range(
            len(words)
            - self.shingle_size
            + 1
        ):

            chunk = words[
                position:
                position + self.shingle_size
            ]

            shingle_text = " ".join(
                chunk
            )

            shingle_hash = (
                xxhash.xxh64_intdigest(
                    shingle_text.encode(
                        "utf-8"
                    )
                )
            )

            result.append(
                (
                    str(shingle_hash),
                    position,
                )
            )

        return result

    # ======================================================
    # DELETE INDEXES
    # ======================================================

    def _delete_indexes(
        self,
        document_id: int,
    ) -> None:
        """
        Удаляет оба индекса документа.
        """

        self.storage.delete_document_shingles(
            document_id
        )

        self.storage.delete_document_lemma_shingles(
            document_id
        )

    # ======================================================
    # EXACT COUNT
    # ======================================================

    def _get_document_exact_count(
        self,
        document_id: int,
    ) -> int:
        """
        Количество точных шинглов документа.
        """

        row = self.storage.conn.execute(
            """
            SELECT COUNT(*)
            FROM shingles
            WHERE document_id = ?
            """,
            (document_id,),
        ).fetchone()

        return int(
            row[0]
        )

    # ======================================================
    # LEMMA COUNT
    # ======================================================

    def _get_document_lemma_count(
        self,
        document_id: int,
    ) -> int:
        """
        Количество лемматических шинглов
        документа.
        """

        row = self.storage.conn.execute(
            """
            SELECT COUNT(*)
            FROM lemma_shingles
            WHERE document_id = ?
            """,
            (document_id,),
        ).fetchone()

        return int(
            row[0]
        )