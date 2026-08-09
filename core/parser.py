from __future__ import annotations

from pathlib import Path

import fitz
from docx import Document


TEXT_EXTENSIONS = {
    ".txt",
    ".text",
    ".md",
    ".csv",
    ".log",
}

SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | {
    ".docx",
    ".pdf",
}


class TextParser:
    """
    Извлекает обычный текст из документов.
    """

    @staticmethod
    def read(path: str | Path) -> str:
        file_path = Path(path)

        if not file_path.exists():
            raise FileNotFoundError(
                f"Файл не найден: {file_path}"
            )

        if not file_path.is_file():
            raise ValueError(
                f"Это не файл: {file_path}"
            )

        extension = file_path.suffix.lower()

        if extension in TEXT_EXTENSIONS:
            return TextParser._read_txt(file_path)

        if extension == ".docx":
            return TextParser._read_docx(file_path)

        if extension == ".pdf":
            return TextParser._read_pdf(file_path)

        raise ValueError(
            f"Формат не поддерживается: {extension}"
        )

    @staticmethod
    def _read_txt(path: Path) -> str:
        """
        Чтение TXT.

        Сначала пробуем UTF-8.
        Если не получилось — Windows-1251.
        """

        try:
            return path.read_text(
                encoding="utf-8"
            )
        except UnicodeDecodeError:
            return path.read_text(
                encoding="cp1251",
                errors="replace",
            )

    @staticmethod
    def _read_docx(path: Path) -> str:
        """
        Извлечение текста из DOCX.
        """

        document = Document(path)

        parts: list[str] = []

        # Обычные абзацы
        for paragraph in document.paragraphs:
            text = paragraph.text.strip()

            if text:
                parts.append(text)

        # Таблицы
        for table in document.tables:
            for row in table.rows:
                for cell in row.cells:
                    text = cell.text.strip()

                    if text:
                        parts.append(text)

        return "\n".join(parts)

    @staticmethod
    def _read_pdf(path: Path) -> str:
        """
        Извлечение текста из PDF.
        """

        parts: list[str] = []

        with fitz.open(path) as pdf:

            for page in pdf:
                text = page.get_text()

                if text:
                    parts.append(text)

        return "\n".join(parts)