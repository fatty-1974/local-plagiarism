# Local Anti-Plagiarism

Локальная утилита для поиска текстовых совпадений в собственной коллекции документов.
Проект индексирует документы в SQLite-базу и затем проверяет выбранный файл по exact- и lemma-шинглам.

## Установка

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Быстрый старт

```bash
python app.py index collection
python app.py check check/test.txt
python app.py report check/test.txt
```

По умолчанию индекс хранится в `database/_data/index.db`.
Для отдельной базы можно передать глобальную опцию `--db-path` перед подкомандой:

```bash
python app.py --db-path /tmp/local-plagiarism.db index collection
python app.py --db-path /tmp/local-plagiarism.db check check/test.txt
```

## Поддерживаемые форматы

Индексатор и парсер используют общий список расширений:

- `.txt`
- `.text`
- `.md`
- `.csv`
- `.log`
- `.docx`
- `.pdf`

## Команды

- `index` — индексировать папку с документами.
- `rebuild` — полностью перестроить индексы документов, уже известных базе.
- `check` — проверить документ и вывести найденные источники в консоль.
- `report` — проверить документ и создать HTML-отчёт в папке `reports/`.
- `debug` — показать подробную диагностику кандидатов, позиций и фрагментов.

## Ограничения

- Проверка выполняется только по локально проиндексированной коллекции.
- Качество lemma-сравнения зависит от русскоязычной морфологии `pymorphy3`.
- Для точной интерпретации результата важно регулярно переиндексировать изменённые документы.
