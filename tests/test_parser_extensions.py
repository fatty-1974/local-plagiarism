from core.parser import SUPPORTED_EXTENSIONS, TEXT_EXTENSIONS


def test_supported_extensions_include_indexable_and_rich_formats() -> None:
    assert TEXT_EXTENSIONS <= SUPPORTED_EXTENSIONS
    assert {".txt", ".text", ".md", ".csv", ".log"} <= SUPPORTED_EXTENSIONS
    assert {".docx", ".pdf"} <= SUPPORTED_EXTENSIONS
