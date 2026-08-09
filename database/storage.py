
from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Iterable

from core.shingles import Shingle


class Storage:
    """
    Работа с локальной SQLite-базой индекса.

    База содержит:

    documents
        Информация об индексированных документах.

    shingles
        Точные шинглы документов.

    lemma_shingles
        Лемматические шинглы документов.

    Вся работа выполняется локально.
    Интернет не используется.
    """

    def __init__(
        self,
        db_path: str = "database/_data/index.db",
    ) -> None:

        db_file = Path(db_path)

        db_file.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.conn = sqlite3.connect(
            str(db_file)
        )

        # ==================================================
        # SQLITE НАСТРОЙКИ
        # ==================================================

        self.conn.execute(
            "PRAGMA journal_mode=WAL"
        )

        self.conn.execute(
            "PRAGMA synchronous=NORMAL"
        )

        self.conn.execute(
            "PRAGMA foreign_keys=ON"
        )

        self.conn.execute(
            "PRAGMA temp_store=MEMORY"
        )

        self.conn.execute(
            "PRAGMA cache_size=-64000"
        )

        # ==================================================
        # ТАБЛИЦЫ
        # ==================================================

        self.create_tables()

    # ======================================================
    # СОЗДАНИЕ ТАБЛИЦ
    # ======================================================

    def create_tables(
        self,
    ) -> None:
        """
        Создаёт структуру SQLite-базы.
        """

        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (

                id INTEGER PRIMARY KEY,

                path TEXT NOT NULL UNIQUE,

                filename TEXT NOT NULL,

                filesize INTEGER NOT NULL,

                modified REAL NOT NULL,

                checksum TEXT NOT NULL,

                added TEXT NOT NULL
            );


            CREATE TABLE IF NOT EXISTS shingles (

                hash TEXT NOT NULL,

                document_id INTEGER NOT NULL,

                position INTEGER NOT NULL,

                FOREIGN KEY(document_id)
                    REFERENCES documents(id)
                    ON DELETE CASCADE
            );


            CREATE TABLE IF NOT EXISTS lemma_shingles (

                hash TEXT NOT NULL,

                document_id INTEGER NOT NULL,

                position INTEGER NOT NULL,

                FOREIGN KEY(document_id)
                    REFERENCES documents(id)
                    ON DELETE CASCADE
            );


            CREATE INDEX IF NOT EXISTS
            idx_shingles_hash
            ON shingles(hash);


            CREATE INDEX IF NOT EXISTS
            idx_shingles_document
            ON shingles(document_id);


            CREATE INDEX IF NOT EXISTS
            idx_shingles_hash_document
            ON shingles(hash, document_id);


            CREATE INDEX IF NOT EXISTS
            idx_lemma_shingles_hash
            ON lemma_shingles(hash);


            CREATE INDEX IF NOT EXISTS
            idx_lemma_shingles_document
            ON lemma_shingles(document_id);


            CREATE INDEX IF NOT EXISTS
            idx_lemma_shingles_hash_document
            ON lemma_shingles(hash, document_id);


            CREATE INDEX IF NOT EXISTS
            idx_documents_checksum
            ON documents(checksum);
            """
        )

        self.conn.commit()

    # ======================================================
    # SHA-256
    # ======================================================

    @staticmethod
    def file_checksum(
        path: Path,
    ) -> str:
        """
        Вычисляет SHA-256 файла.
        """

        sha = hashlib.sha256()

        with path.open("rb") as file:

            while True:

                chunk = file.read(
                    1024 * 1024
                )

                if not chunk:
                    break

                sha.update(chunk)

        return sha.hexdigest()

    # ======================================================
    # ДОКУМЕНТЫ
    # ======================================================

    def get_document(
        self,
        path: str,
    ):
        """
        Возвращает документ по пути.
        """

        absolute_path = str(
            Path(path).resolve()
        )

        return self.conn.execute(
            """
            SELECT
                id,
                path,
                filename,
                filesize,
                modified,
                checksum
            FROM documents
            WHERE path = ?
            """,
            (
                absolute_path,
            ),
        ).fetchone()

    # ------------------------------------------------------

    def get_document_by_path(
        self,
        path: str,
    ):
        """
        Совместимый алиас для get_document().

        Возвращает документ по абсолютному
        или относительному пути.

        Нужен для старого/текущего кода app.py,
        который вызывает:

            storage.get_document_by_path(...)
        """

        return self.get_document(
            path
        )

    # ------------------------------------------------------

    def get_document_by_id(
        self,
        document_id: int,
    ):
        """
        Возвращает документ по ID.
        """

        return self.conn.execute(
            """
            SELECT
                id,
                path,
                filename,
                filesize,
                modified,
                checksum
            FROM documents
            WHERE id = ?
            """,
            (
                document_id,
            ),
        ).fetchone()

    # ------------------------------------------------------

    def get_document_by_checksum(
        self,
        checksum: str,
    ):
        """
        Возвращает первый документ
        с указанным SHA-256.
        """

        return self.conn.execute(
            """
            SELECT
                id,
                path,
                filename,
                filesize,
                modified,
                checksum
            FROM documents
            WHERE checksum = ?
            ORDER BY id
            LIMIT 1
            """,
            (
                checksum,
            ),
        ).fetchone()

    # ------------------------------------------------------

    def get_documents_by_checksum(
        self,
        checksum: str,
    ) -> list[tuple]:
        """
        Возвращает все документы
        с одинаковым SHA-256.
        """

        return self.conn.execute(
            """
            SELECT
                id,
                path,
                filename,
                filesize,
                modified,
                checksum
            FROM documents
            WHERE checksum = ?
            ORDER BY id
            """,
            (
                checksum,
            ),
        ).fetchall()

    # ------------------------------------------------------

    def add_document(
        self,
        path: str,
        checksum: str,
    ) -> int:
        """
        Добавляет документ в базу.
        """

        file_path = Path(path).resolve()

        cursor = self.conn.execute(
            """
            INSERT INTO documents (
                path,
                filename,
                filesize,
                modified,
                checksum,
                added
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                str(file_path),
                file_path.name,
                file_path.stat().st_size,
                file_path.stat().st_mtime,
                checksum,
                datetime.now().isoformat(),
            ),
        )

        self.conn.commit()

        return int(
            cursor.lastrowid
        )

    # ------------------------------------------------------

    def update_document_checksum(
        self,
        document_id: int,
        checksum: str,
        path: str,
    ) -> None:
        """
        Обновляет информацию о файле
        после его изменения.
        """

        file_path = Path(path).resolve()

        self.conn.execute(
            """
            UPDATE documents
            SET
                filesize = ?,
                modified = ?,
                checksum = ?
            WHERE id = ?
            """,
            (
                file_path.stat().st_size,
                file_path.stat().st_mtime,
                checksum,
                document_id,
            ),
        )

        self.conn.commit()

    # ------------------------------------------------------

    def reset_document_checksum(
        self,
        document_id: int,
    ) -> None:
        """
        Сбрасывает checksum документа,
        чтобы следующая индексация создала
        оба поисковых индекса заново.
        """

        self.conn.execute(
            """
            UPDATE documents
            SET checksum = ''
            WHERE id = ?
            """,
            (
                document_id,
            ),
        )

        self.conn.commit()

    # ------------------------------------------------------

    def get_all_documents(
        self,
    ) -> list[tuple]:
        """
        Возвращает все документы базы.
        """

        return self.conn.execute(
            """
            SELECT
                id,
                path,
                filename,
                filesize,
                modified,
                checksum
            FROM documents
            ORDER BY id
            """
        ).fetchall()

    # ------------------------------------------------------

    def get_document_count(
        self,
    ) -> int:
        """
        Количество документов.
        """

        row = self.conn.execute(
            """
            SELECT COUNT(*)
            FROM documents
            """
        ).fetchone()

        return int(row[0])

    # ======================================================
    # EXACT SHINGLES
    # ======================================================

    def add_shingles(
        self,
        document_id: int,
        shingles: Iterable[Shingle],
    ) -> None:
        """
        Добавляет точные шинглы документа.
        """

        rows = [
            (
                str(shingle.hash),
                document_id,
                int(shingle.position),
            )
            for shingle in shingles
        ]

        if not rows:
            return

        self.conn.executemany(
            """
            INSERT INTO shingles (
                hash,
                document_id,
                position
            )
            VALUES (?, ?, ?)
            """,
            rows,
        )

        self.conn.commit()

    # ------------------------------------------------------

    def delete_document_shingles(
        self,
        document_id: int,
    ) -> None:
        """
        Удаляет все точные шинглы документа.
        """

        self.conn.execute(
            """
            DELETE FROM shingles
            WHERE document_id = ?
            """,
            (
                document_id,
            ),
        )

        self.conn.commit()

    # ------------------------------------------------------

    def find_shingle_matches(
        self,
        hashes: Iterable[str],
    ) -> list[tuple]:
        """
        Находит точные совпадения шинглов.

        Возвращает:

            (
                hash,
                document_id,
                source_position
            )
        """

        unique_hashes = list(
            dict.fromkeys(
                str(value)
                for value in hashes
            )
        )

        if not unique_hashes:
            return []

        placeholders = ",".join(
            "?"
            for _ in unique_hashes
        )

        query = f"""
            SELECT
                hash,
                document_id,
                position
            FROM shingles
            WHERE hash IN ({placeholders})
        """

        return self.conn.execute(
            query,
            unique_hashes,
        ).fetchall()

    # ------------------------------------------------------

    def get_shingle_count(
        self,
    ) -> int:
        """
        Общее количество точных шинглов.
        """

        row = self.conn.execute(
            """
            SELECT COUNT(*)
            FROM shingles
            """
        ).fetchone()

        return int(row[0])


    # ------------------------------------------------------

    def get_document_shingle_count(
        self,
        document_id: int,
    ) -> int:
        """
        Количество точных шинглов документа.
        """

        row = self.conn.execute(
            """
            SELECT COUNT(*)
            FROM shingles
            WHERE document_id = ?
            """,
            (
                document_id,
            ),
        ).fetchone()

        return int(
            row[0]
        )

    # ======================================================
    # LEMMA SHINGLES
    # ======================================================

    def add_lemma_shingles(
        self,
        document_id: int,
        shingles: Iterable,
    ) -> None:
        """
        Добавляет лемматические шинглы.

        Ожидаемый формат элемента:

            (
                hash,
                position
            )
        """

        rows = []

        for item in shingles:

            if not isinstance(
                item,
                (tuple, list),
            ):
                continue

            if len(item) != 2:
                continue

            try:

                hash_value = str(
                    item[0]
                )

                position = int(
                    item[1]
                )

            except (
                TypeError,
                ValueError,
            ):

                continue

            rows.append(
                (
                    hash_value,
                    document_id,
                    position,
                )
            )

        if not rows:
            return

        self.conn.executemany(
            """
            INSERT INTO lemma_shingles (
                hash,
                document_id,
                position
            )
            VALUES (?, ?, ?)
            """,
            rows,
        )

        self.conn.commit()

    # ------------------------------------------------------

    def delete_document_lemma_shingles(
        self,
        document_id: int,
    ) -> None:
        """
        Удаляет лемматические шинглы документа.
        """

        self.conn.execute(
            """
            DELETE FROM lemma_shingles
            WHERE document_id = ?
            """,
            (
                document_id,
            ),
        )

        self.conn.commit()

    # ------------------------------------------------------

    def find_lemma_shingle_matches(
        self,
        hashes: Iterable[str],
    ) -> list[tuple]:
        """
        Находит совпадения лемматических шинглов.

        Возвращает:

            (
                hash,
                document_id,
                source_position
            )
        """

        unique_hashes = list(
            dict.fromkeys(
                str(value)
                for value in hashes
            )
        )

        if not unique_hashes:
            return []

        placeholders = ",".join(
            "?"
            for _ in unique_hashes
        )

        query = f"""
            SELECT
                hash,
                document_id,
                position
            FROM lemma_shingles
            WHERE hash IN ({placeholders})
        """

        return self.conn.execute(
            query,
            unique_hashes,
        ).fetchall()

    # ------------------------------------------------------

    def get_lemma_shingle_count(
        self,
    ) -> int:
        """
        Общее количество лемматических шинглов.
        """

        row = self.conn.execute(
            """
            SELECT COUNT(*)
            FROM lemma_shingles
            """
        ).fetchone()

        return int(row[0])


    # ------------------------------------------------------

    def get_document_lemma_shingle_count(
        self,
        document_id: int,
    ) -> int:
        """
        Количество лемматических шинглов документа.
        """

        row = self.conn.execute(
            """
            SELECT COUNT(*)
            FROM lemma_shingles
            WHERE document_id = ?
            """,
            (
                document_id,
            ),
        ).fetchone()

        return int(
            row[0]
        )

    # ======================================================
    # ПОЛНОЕ УДАЛЕНИЕ ИНДЕКСОВ ДОКУМЕНТА
    # ======================================================

    def delete_document_indexes(
        self,
        document_id: int,
    ) -> None:
        """
        Удаляет все поисковые индексы документа.

        Удаляются:

        - exact shingles;
        - lemma shingles.

        Сам документ из таблицы documents
        НЕ удаляется.

        Используется при полной
        переиндексации документа.
        """

        self.conn.execute(
            """
            DELETE FROM shingles
            WHERE document_id = ?
            """,
            (
                document_id,
            ),
        )

        self.conn.execute(
            """
            DELETE FROM lemma_shingles
            WHERE document_id = ?
            """,
            (
                document_id,
            ),
        )

        self.conn.commit()

    # ======================================================
    # УДАЛЕНИЕ ДОКУМЕНТА
    # ======================================================

    def delete_document(
        self,
        document_id: int,
    ) -> None:
        """
        Удаляет документ.

        Благодаря ON DELETE CASCADE
        автоматически удаляются:

        - exact shingles;
        - lemma shingles.
        """

        self.conn.execute(
            """
            DELETE FROM documents
            WHERE id = ?
            """,
            (
                document_id,
            ),
        )

        self.conn.commit()

    # ======================================================
    # ПОИСК ДУБЛИКАТОВ
    # ======================================================

    def find_duplicate_documents(
        self,
    ) -> list[tuple]:
        """
        Возвращает группы одинаковых файлов.

        Одинаковыми считаются документы
        с одинаковым SHA-256.
        """

        return self.conn.execute(
            """
            SELECT
                checksum,
                COUNT(*) AS count
            FROM documents
            GROUP BY checksum
            HAVING COUNT(*) > 1
            ORDER BY count DESC
            """
        ).fetchall()

    # ======================================================
    # СТАТИСТИКА
    # ======================================================

    def get_statistics(
        self,
    ) -> dict[str, int]:
        """
        Возвращает статистику базы.
        """

        return {
            "documents": (
                self.get_document_count()
            ),
            "shingles": (
                self.get_shingle_count()
            ),
            "lemma_shingles": (
                self.get_lemma_shingle_count()
            ),
        }

    # ======================================================
    # VACUUM
    # ======================================================

    def vacuum(
        self,
    ) -> None:
        """
        Оптимизирует размер SQLite-файла.
        """

        self.conn.execute(
            "VACUUM"
        )

    # ======================================================
    # CLOSE
    # ======================================================

    def close(
        self,
    ) -> None:
        """
        Закрывает соединение с SQLite.
        """

        try:

            self.conn.commit()

        finally:

            self.conn.close()

