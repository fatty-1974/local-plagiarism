from __future__ import annotations

import html
from pathlib import Path

from engine.result import CheckResult, SourceResult


class HTMLReport:
    """
    HTML-отчёт Local Anti-Plagiarism.

    Поддерживает:

    - оригинальность;
    - процент заимствований;
    - количество слов;
    - количество совпавших слов;
    - exact / lemma совпадения;
    - список источников;
    - фрагменты совпадений;
    - подсветку совпавших участков документа;
    - адаптивную HTML-вёрстку;
    - полностью автономный HTML без внешних зависимостей.
    """

    # ==========================================================
    # ИНИЦИАЛИЗАЦИЯ
    # ==========================================================

    def __init__(
        self,
        output_dir: str | Path | None = None,
    ) -> None:

        if output_dir is None:
            self.output_dir = Path(".").resolve()
        else:
            self.output_dir = Path(
                output_dir
            ).resolve()

        self.output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

    # ==========================================================
    # ОРИГИНАЛЬНОСТЬ
    # ==========================================================

    def calculate_originality(
        self,
        result: CheckResult,
    ) -> float:
        """
        Рассчитывает процент оригинальности.

        Оригинальность =
            100 - процент заимствований.
        """

        if result is None:
            return 100.0

        plagiarism = float(
            result.overall_percentage
        )

        originality = (
            100.0
            - plagiarism
        )

        return round(
            max(
                0.0,
                min(
                    100.0,
                    originality,
                ),
            ),
            2,
        )

    # ==========================================================
    # GENERATE
    # ==========================================================

    def generate(
        self,
        result: CheckResult,
        original_text: str = "",
        output_path: str | Path | None = None,
    ) -> str:
        """
        Создаёт HTML-отчёт.

        Возвращает абсолютный путь
        к созданному файлу.
        """

        if result is None:
            raise ValueError(
                "result не может быть None"
            )

        if output_path is None:

            source_path = Path(
                result.filename
            )

            output_file = (
                self.output_dir
                / f"{source_path.stem}_report.html"
            )

        else:

            output_file = Path(
                output_path
            ).resolve()

        output_file.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        document_name = Path(
            result.filename
        ).name

        document = self._build_html(
            result=result,
            original_text=original_text,
            document_name=document_name,
        )

        output_file.write_text(
            document,
            encoding="utf-8",
        )

        return str(
            output_file.resolve()
        )

    # ==========================================================
    # HTML
    # ==========================================================

    def _build_html(
        self,
        result: CheckResult,
        original_text: str,
        document_name: str,
    ) -> str:

        originality = (
            self.calculate_originality(
                result
            )
        )

        plagiarism = round(
            float(
                result.overall_percentage
            ),
            2,
        )

        total_words = int(
            result.total_words
        )

        matched_words = int(
            result.matched_words
        )

        original_words = max(
            0,
            total_words - matched_words,
        )

        source_count = len(
            result.sources
        )

        exact_words = sum(
            int(source.exact_words)
            for source in result.sources
        )

        lemma_words = sum(
            int(source.lemma_words)
            for source in result.sources
        )

        if originality >= 80:

            originality_class = "good"

            originality_label = (
                "Высокая оригинальность"
            )

        elif originality >= 60:

            originality_class = "medium"

            originality_label = (
                "Средняя оригинальность"
            )

        else:

            originality_class = "bad"

            originality_label = (
                "Низкая оригинальность"
            )

        source_cards = (
            self._build_source_cards(
                result
            )
        )

        highlighted_text = (
            self._build_document_preview(
                original_text,
                result,
            )
        )

        if not highlighted_text:

            highlighted_text = (
                '<div class="empty-text">'
                "Исходный текст не передан "
                "для предпросмотра."
                "</div>"
            )

        escaped_name = html.escape(
            document_name
        )

        escaped_name_attribute = (
            html.escape(
                document_name,
                quote=True,
            )
        )

        return f"""<!DOCTYPE html>
<html lang="ru">

<head>

<meta charset="UTF-8">

<meta
    name="viewport"
    content="width=device-width, initial-scale=1.0"
>

<meta
    name="description"
    content="Отчёт проверки на плагиат"
>

<title>
    Local Anti-Plagiarism —
    {escaped_name}
</title>

<style>

* {{
    box-sizing: border-box;
}}

:root {{
    --bg: #f4f6f9;
    --card: #ffffff;
    --text: #202733;
    --muted: #737e8e;
    --border: #e3e7ed;
    --primary: #4b6cb7;
    --primary-dark: #182848;
    --green: #16834b;
    --yellow: #b87500;
    --red: #c0392b;
    --highlight: #fff0a8;
}}

html {{
    min-height: 100%;
}}

body {{
    margin: 0;

    min-height: 100vh;

    background: var(--bg);

    color: var(--text);

    font-family:
        -apple-system,
        BlinkMacSystemFont,
        "Segoe UI",
        Arial,
        sans-serif;
}}

.container {{
    width: min(
        1180px,
        calc(100% - 32px)
    );

    margin: 0 auto;
}}

.header {{
    margin-top: 32px;

    padding: 32px;

    border-radius: 20px;

    background:
        linear-gradient(
            135deg,
            var(--primary-dark),
            var(--primary)
        );

    color: white;

    box-shadow:
        0 14px 38px
        rgba(24, 40, 72, 0.22);
}}

.header-top {{
    display: flex;

    justify-content: space-between;

    align-items: flex-start;

    gap: 20px;
}}

.header h1 {{
    margin: 0;

    font-size: 30px;

    line-height: 1.2;
}}

.header-subtitle {{
    margin-top: 8px;

    font-size: 14px;

    opacity: 0.78;
}}

.filename {{
    margin-top: 18px;

    padding: 11px 14px;

    border-radius: 10px;

    background:
        rgba(255, 255, 255, 0.11);

    font-size: 14px;

    word-break: break-word;
}}

.status {{
    flex-shrink: 0;

    padding: 9px 14px;

    border-radius: 999px;

    background:
        rgba(255, 255, 255, 0.12);

    border:
        1px solid
        rgba(255, 255, 255, 0.18);

    font-size: 13px;

    font-weight: 600;
}}

.stats {{
    display: grid;

    grid-template-columns:
        repeat(4, minmax(0, 1fr));

    gap: 16px;

    margin-top: 20px;
}}

.stat {{
    background: var(--card);

    border-radius: 16px;

    padding: 22px;

    box-shadow:
        0 7px 22px
        rgba(0, 0, 0, 0.07);
}}

.stat-title {{
    color: var(--muted);

    font-size: 13px;

    font-weight: 600;

    text-transform: uppercase;

    letter-spacing: 0.03em;
}}

.stat-value {{
    margin-top: 8px;

    font-size: 31px;

    line-height: 1.1;

    font-weight: 800;
}}

.stat-value.good {{
    color: var(--green);
}}

.stat-value.medium {{
    color: var(--yellow);
}}

.stat-value.bad {{
    color: var(--red);
}}

.stat-subtitle {{
    margin-top: 8px;

    color: var(--muted);

    font-size: 13px;
}}

.section {{
    margin-top: 24px;

    padding: 26px;

    background: var(--card);

    border-radius: 18px;

    box-shadow:
        0 6px 22px
        rgba(0, 0, 0, 0.055);
}}

.section-title-row {{
    display: flex;

    align-items: center;

    justify-content: space-between;

    gap: 20px;

    margin-bottom: 20px;
}}

.section h2 {{
    margin: 0;

    font-size: 22px;
}}

.section-description {{
    color: var(--muted);

    font-size: 13px;

    line-height: 1.5;
}}

.summary-grid {{
    display: grid;

    grid-template-columns:
        repeat(3, minmax(0, 1fr));

    gap: 12px;
}}

.summary-item {{
    padding: 17px;

    border:
        1px solid
        var(--border);

    border-radius: 13px;

    background: #f8f9fb;
}}

.summary-label {{
    color: var(--muted);

    font-size: 13px;
}}

.summary-value {{
    margin-top: 5px;

    font-size: 21px;

    font-weight: 750;
}}

.progress {{
    margin-top: 20px;

    height: 12px;

    overflow: hidden;

    border-radius: 999px;

    background: #e9edf2;

    display: flex;
}}

.progress-original {{
    height: 100%;

    background: #4caf7a;

    width: {originality:.2f}%;
}}

.progress-plagiarism {{
    height: 100%;

    background: #d95b52;

    width: {plagiarism:.2f}%;
}}

.legend {{
    display: flex;

    flex-wrap: wrap;

    gap: 16px;

    margin-top: 12px;

    color: var(--muted);

    font-size: 13px;
}}

.legend-item {{
    display: flex;

    align-items: center;

    gap: 7px;
}}

.legend-dot {{
    width: 10px;

    height: 10px;

    border-radius: 50%;
}}

.legend-original {{
    background: #4caf7a;
}}

.legend-plagiarism {{
    background: #d95b52;
}}

.source-card {{
    margin-bottom: 16px;

    padding: 20px;

    border:
        1px solid
        var(--border);

    border-radius: 16px;

    background: #fff;

    transition:
        box-shadow 0.15s ease,
        transform 0.15s ease;
}}

.source-card:last-child {{
    margin-bottom: 0;
}}

.source-card:hover {{
    transform: translateY(-1px);

    box-shadow:
        0 8px 24px
        rgba(0, 0, 0, 0.06);
}}

.source-header {{
    display: flex;

    align-items: flex-start;

    justify-content: space-between;

    gap: 20px;
}}

.source-name {{
    font-size: 18px;

    font-weight: 750;
}}

.source-path {{
    margin-top: 7px;

    color: var(--muted);

    font-size: 12px;

    line-height: 1.5;

    word-break: break-all;
}}

.badge {{
    flex-shrink: 0;

    padding: 8px 13px;

    border-radius: 999px;

    font-size: 14px;

    font-weight: 750;
}}

.badge-high {{
    background: #fde8e7;

    color: #b42318;
}}

.badge-medium {{
    background: #fff2d7;

    color: #9a5a00;
}}

.badge-low {{
    background: #e7f6ed;

    color: #167347;
}}

.source-stats {{
    display: flex;

    flex-wrap: wrap;

    gap: 10px 20px;

    margin-top: 17px;

    padding-top: 15px;

    border-top:
        1px solid
        #edf0f4;

    color: var(--muted);

    font-size: 14px;
}}

.source-stats strong {{
    color: var(--text);
}}

.fragment-list {{
    margin-top: 17px;
}}

.fragment {{
    margin-top: 10px;

    padding: 16px;

    border-radius: 12px;

    border-left:
        4px solid
        var(--primary);

    background: #f7f9fc;
}}

.fragment:first-child {{
    margin-top: 0;
}}

.fragment-title {{
    margin-bottom: 10px;

    font-weight: 750;
}}

.fragment-grid {{
    display: grid;

    grid-template-columns:
        repeat(3, minmax(0, 1fr));

    gap: 10px;
}}

.fragment-row {{
    color: var(--muted);

    font-size: 13px;
}}

.fragment-row strong {{
    display: block;

    margin-top: 3px;

    color: var(--text);

    font-size: 14px;
}}

.type {{
    display: inline-block;

    margin-top: 4px;

    padding: 4px 9px;

    border-radius: 999px;

    font-size: 12px;

    font-weight: 700;
}}

.type-exact {{
    background: #e4efff;

    color: #245ca6;
}}

.type-lemma {{
    background: #eee6ff;

    color: #7045a8;
}}

.document-preview {{
    padding: 24px;

    border:
        1px solid
        var(--border);

    border-radius: 15px;

    background: #f8f9fb;

    font-size: 16px;

    line-height: 1.85;

    word-break: break-word;
}}

.highlight {{
    display: inline;

    padding: 3px 5px;

    border-radius: 5px;

    background: var(--highlight);

    color: #332900;

    box-decoration-break: clone;

    -webkit-box-decoration-break: clone;
}}

.empty-text {{
    padding: 18px;

    border-radius: 12px;

    background: #f5f7f9;

    color: var(--muted);

    text-align: center;
}}

.no-sources {{
    padding: 25px;

    border-radius: 13px;

    background: #f4f7fa;

    color: var(--muted);

    text-align: center;
}}

.footer {{
    margin: 28px 0 40px;

    color: #8b95a4;

    font-size: 12px;

    text-align: center;
}}

@media (max-width: 900px) {{

    .stats {{
        grid-template-columns:
            repeat(2, minmax(0, 1fr));
    }}

    .summary-grid {{
        grid-template-columns:
            repeat(2, minmax(0, 1fr));
    }}

    .fragment-grid {{
        grid-template-columns:
            repeat(2, minmax(0, 1fr));
    }}

}}

@media (max-width: 600px) {{

    .container {{
        width:
            calc(100% - 20px);
    }}

    .header {{
        margin-top: 10px;

        padding: 22px;
    }}

    .header-top {{
        flex-direction: column;
    }}

    .header h1 {{
        font-size: 24px;
    }}

    .stats {{
        grid-template-columns: 1fr;
    }}

    .summary-grid {{
        grid-template-columns: 1fr;
    }}

    .section {{
        padding: 18px;
    }}

    .source-header {{
        flex-direction: column;
    }}

    .fragment-grid {{
        grid-template-columns: 1fr;
    }}

    .document-preview {{
        padding: 17px;

        font-size: 15px;
    }}

}}

</style>

</head>

<body>

<div class="container">

    <div class="header">

        <div class="header-top">

            <div>

                <h1>
                    Local Anti-Plagiarism
                </h1>

                <div class="header-subtitle">
                    Локальный анализ совпадений документа
                </div>

            </div>

            <div class="status">
                Проверка завершена
            </div>

        </div>

        <div class="filename">
            Документ:
            <strong>{escaped_name}</strong>
        </div>

    </div>

    <div class="stats">

        <div class="stat">

            <div class="stat-title">
                Оригинальность
            </div>

            <div class="stat-value {originality_class}">
                {originality:.2f}%
            </div>

            <div class="stat-subtitle">
                {originality_label}
            </div>

        </div>

        <div class="stat">

            <div class="stat-title">
                Заимствования
            </div>

            <div class="stat-value">
                {plagiarism:.2f}%
            </div>

            <div class="stat-subtitle">
                Покрытие совпадениями
            </div>

        </div>

        <div class="stat">

            <div class="stat-title">
                Совпавшие слова
            </div>

            <div class="stat-value">
                {matched_words}
            </div>

            <div class="stat-subtitle">
                Из {total_words} слов
            </div>

        </div>

        <div class="stat">

            <div class="stat-title">
                Источники
            </div>

            <div class="stat-value">
                {source_count}
            </div>

            <div class="stat-subtitle">
                Найдено документов-источников
            </div>

        </div>

    </div>

    <div class="section">

        <div class="section-title-row">

            <div>

                <h2>
                    Общая статистика
                </h2>

                <div class="section-description">
                    Распределение слов проверяемого документа.
                </div>

            </div>

        </div>

        <div class="summary-grid">

            <div class="summary-item">

                <div class="summary-label">
                    Всего слов
                </div>

                <div class="summary-value">
                    {total_words}
                </div>

            </div>

            <div class="summary-item">

                <div class="summary-label">
                    Совпавшие слова
                </div>

                <div class="summary-value">
                    {matched_words}
                </div>

            </div>

            <div class="summary-item">

                <div class="summary-label">
                    Оригинальные слова
                </div>

                <div class="summary-value">
                    {original_words}
                </div>

            </div>

            <div class="summary-item">

                <div class="summary-label">
                    Точные слова
                </div>

                <div class="summary-value">
                    {exact_words}
                </div>

            </div>

            <div class="summary-item">

                <div class="summary-label">
                    Лемматические слова
                </div>

                <div class="summary-value">
                    {lemma_words}
                </div>

            </div>

            <div class="summary-item">

                <div class="summary-label">
                    Источники
                </div>

                <div class="summary-value">
                    {source_count}
                </div>

            </div>

        </div>

        <div class="progress">

            <div
                class="progress-original"
                title="Оригинальность"
            ></div>

            <div
                class="progress-plagiarism"
                title="Заимствования"
            ></div>

        </div>

        <div class="legend">

            <div class="legend-item">

                <span
                    class="legend-dot legend-original"
                ></span>

                Оригинальность:
                {originality:.2f}%

            </div>

            <div class="legend-item">

                <span
                    class="legend-dot legend-plagiarism"
                ></span>

                Заимствования:
                {plagiarism:.2f}%

            </div>

        </div>

    </div>

    <div class="section">

        <div class="section-title-row">

            <div>

                <h2>
                    Найденные источники
                </h2>

                <div class="section-description">
                    Документы, содержащие совпадающие
                    фрагменты проверяемого текста.
                </div>

            </div>

        </div>

        {source_cards}

    </div>

    <div class="section">

        <div class="section-title-row">

            <div>

                <h2>
                    Текст документа
                </h2>

                <div class="section-description">
                    Жёлтым выделены участки,
                    попавшие в совпадения.
                </div>

            </div>

        </div>

        <div class="document-preview">

            {highlighted_text}

        </div>

    </div>

    <div class="footer">

        Local Anti-Plagiarism —
        автоматический локальный отчёт

    </div>

</div>

</body>

</html>
"""

    # ==========================================================
    # ИСТОЧНИКИ
    # ==========================================================

    def _build_source_cards(
        self,
        result: CheckResult,
    ) -> str:

        if not result.sources:

            return (
                '<div class="no-sources">'
                "Совпадений не найдено."
                "</div>"
            )

        cards: list[str] = []

        for index, source in enumerate(
            result.sources,
            start=1,
        ):

            percentage = max(
                0.0,
                min(
                    100.0,
                    float(
                        source.percentage
                    ),
                ),
            )

            if percentage >= 70:

                badge_class = (
                    "badge-high"
                )

            elif percentage >= 30:

                badge_class = (
                    "badge-medium"
                )

            else:

                badge_class = (
                    "badge-low"
                )

            fragments = (
                self._build_fragments(
                    source
                )
            )

            filename = html.escape(
                str(
                    source.filename
                )
            )

            path = html.escape(
                str(
                    source.path
                )
            )

            exact_words = int(
                source.exact_words
            )

            lemma_words = int(
                source.lemma_words
            )

            cards.append(
                f"""
<div class="source-card">

    <div class="source-header">

        <div>

            <div class="source-name">
                Источник #{index} —
                {filename}
            </div>

            <div class="source-path">
                {path}
            </div>

        </div>

        <div class="badge {badge_class}">
            {percentage:.2f}%
        </div>

    </div>

    <div class="source-stats">

        <span>
            Совпало слов:
            <strong>
                {int(source.matched_words)}
            </strong>
        </span>

        <span>
            Точных:
            <strong>
                {exact_words}
            </strong>
        </span>

        <span>
            Лемматических:
            <strong>
                {lemma_words}
            </strong>
        </span>

        <span>
            Фрагментов:
            <strong>
                {len(source.fragments)}
            </strong>
        </span>

    </div>

    <div class="fragment-list">

        {fragments}

    </div>

</div>
"""
            )

        return "\n".join(
            cards
        )

    # ==========================================================
    # ФРАГМЕНТЫ
    # ==========================================================

    def _build_fragments(
        self,
        source: SourceResult,
    ) -> str:

        if not source.fragments:

            return (
                '<div class="empty-text">'
                "Фрагменты не найдены."
                "</div>"
            )

        result: list[str] = []

        for number, fragment in enumerate(
            source.fragments,
            start=1,
        ):

            raw_type = getattr(
                fragment,
                "match_type",
                "exact",
            )

            match_type = str(
                raw_type
            ).lower()

            if match_type.endswith(
                ".lemma"
            ):

                match_type = "lemma"

            elif match_type.endswith(
                ".exact"
            ):

                match_type = "exact"

            if match_type == "lemma":

                type_text = (
                    "Лемматическое совпадение"
                )

                type_class = (
                    "type-lemma"
                )

            else:

                type_text = (
                    "Точное совпадение"
                )

                type_class = (
                    "type-exact"
                )

            result.append(
                f"""
<div class="fragment">

    <div class="fragment-title">
        Фрагмент #{number}
    </div>

    <div class="fragment-grid">

        <div class="fragment-row">

            Позиции документа

            <strong>
                {int(fragment.document_start)}
                –
                {int(fragment.document_end)}
            </strong>

        </div>

        <div class="fragment-row">

            Позиции источника

            <strong>
                {int(fragment.source_start)}
                –
                {int(fragment.source_end)}
            </strong>

        </div>

        <div class="fragment-row">

            Слов

            <strong>
                {int(fragment.words)}
            </strong>

        </div>

    </div>

    <div class="fragment-row">

        Тип

        <span class="type {type_class}">
            {html.escape(type_text)}
        </span>

    </div>

</div>
"""
            )

        return "\n".join(
            result
        )

    # ==========================================================
    # ПРЕДПРОСМОТР ДОКУМЕНТА
    # ==========================================================

    def _build_document_preview(
        self,
        original_text: str,
        result: CheckResult,
    ) -> str:
        """
        Выделяет совпавшие диапазоны
        в проверяемом документе.

        Позиции MatchFragment —
        позиции слов, а не символов.
        """

        if not original_text:
            return ""

        words = original_text.split()

        if not words:
            return ""

        ranges: list[
            tuple[int, int]
        ] = []

        for source in result.sources:

            for fragment in source.fragments:

                start = max(
                    0,
                    int(
                        fragment.document_start
                    ),
                )

                end = min(
                    len(words),
                    int(
                        fragment.document_end
                    ) + 1,
                )

                if end > start:

                    ranges.append(
                        (
                            start,
                            end,
                        )
                    )

        if not ranges:

            return (
                html.escape(
                    original_text
                ).replace(
                    "\n",
                    "<br>",
                )
            )

        # ------------------------------------------------------
        # Объединяем пересекающиеся диапазоны.
        # ------------------------------------------------------

        ranges.sort()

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

        highlighted: list[str] = []

        current = 0

        for start, end in merged:

            if start > current:

                highlighted.append(
                    html.escape(
                        " ".join(
                            words[
                                current:start
                            ]
                        )
                    )
                )

                highlighted.append(
                    " "
                )

            highlighted.append(
                '<span class="highlight">'
            )

            highlighted.append(
                html.escape(
                    " ".join(
                        words[
                            start:end
                        ]
                    )
                )
            )

            highlighted.append(
                "</span>"
            )

            highlighted.append(
                " "
            )

            current = end

        if current < len(words):

            highlighted.append(
                html.escape(
                    " ".join(
                        words[
                            current:
                        ]
                    )
                )
            )

        return "".join(
            highlighted
        )

    # ==========================================================
    # ЦВЕТ ИСТОЧНИКА
    # ==========================================================

    @staticmethod
    def _source_color(
        index: int,
    ) -> str:

        colors = [
            "#4b6cb7",
            "#8e44ad",
            "#16a085",
            "#d35400",
            "#c0392b",
            "#2c7a7b",
            "#7f8c7d",
            "#2980b9",
        ]

        return colors[
            (index - 1)
            % len(colors)
        ]