<div align="center">

<img src="assets/banner.png" width="100%" alt="Repository Guardian — Эгида архива">

# REPOSITORY GUARDIAN

### TUDERDEV ASSET GUARD

**ЭГИДА АРХИВА**

*Where order protects creation.*

![Python](https://img.shields.io/badge/Python-3.8%2B-315C48?style=flat-square&logo=python&logoColor=E8DFC9)
![Interface](https://img.shields.io/badge/Interface-CLI-C5A66A?style=flat-square)
![Project](https://img.shields.io/badge/Project-Game%20Development-315C48?style=flat-square)

</div>

---

## 01 / О проекте

**TuderDev Asset Guard** — локальная CLI-утилита на Python для автоматической проверки игровых репозиториев.

Она помогает поддерживать порядок в проекте: проверяет имена файлов и папок, находит дубликаты, контролирует игровые ресурсы и помогает безопасно устранять найденные проблемы.

## 02 / Возможности

| Модуль | Что делает |
|:---|:---|
| **Name Checker** | Проверяет имена файлов и папок, стили `snake_case`, `PascalCase`, `kebab-case`, запрещённые символы, лишние суффиксы и игровые префиксы. |
| **Duplicate Finder** | Находит побайтовые дубликаты, конфликты регистра и визуально одинаковые изображения. |
| **Asset Inspector** | Проверяет размер файлов, разрешение текстур, примерный расход VRAM и соответствие Power-of-Two. |
| **Auto-Fix** | Исправляет некорректные имена файлов и связанные `.meta`-файлы Unity. |
| **Quarantine** | Перемещает проблемные файлы в `_ReviewRequired`, сохраняя структуру папок. |
| **CLI Reporter** | Выводит результаты проверки и сохраняет отчёты в JSON и Markdown. |

Поддерживаются пресеты для **Unreal Engine** и **Unity**.

## 03 / Запуск приложения

### Через лаунчер

Основной способ запуска — файл **`ЗАПУСК.bat`**.

1. Запустите `ЗАПУСК.bat` двойным щелчком.
2. Выберите нужное действие в меню.
3. Укажите папку игрового проекта через проводник или перетащите её в окно запуска (Drag & Drop).

Лаунчер предоставляет меню из шести действий и позволяет пользоваться утилитой без ручного ввода команд Python.

### Визуальные режимы

В приложении доступны два варианта оформления:

- **Standard Edition** — классическая тема для повседневной работы.
- **New Year Edition** — праздничная тема с новогодней ёлочкой и гирляндой.

Оба режима сохраняют функциональность программы — меняется только оформление интерфейса.

Для выбора классической темы через CLI используется параметр:

```powershell
--theme classic
```

### Через командную строку

Требуется Python. Для запуска базовой проверки:

```powershell
python -m asset_guard path/to/your/game
```

Выбор игрового движка:

```powershell
python -m asset_guard path/to/your/game --preset unreal
python -m asset_guard path/to/your/game --preset unity
```

<details>
<summary><strong>Дополнительные команды</strong></summary>

**Исправление и очистка**

```powershell
python -m asset_guard path/to/your/game --fix-names
python -m asset_guard path/to/your/game --clean
```

**Выбор файлов для проверки**

```powershell
python -m asset_guard path/to/your/game --files file1.png file2.jpg
python -m asset_guard path/to/your/game --paths-file changed_files.txt
python -m asset_guard path/to/your/game --stdin
```

**Настройка и дополнительные режимы**

```powershell
python -m asset_guard path/to/your/game --init
python -m asset_guard path/to/your/game --install-hook
python -m asset_guard path/to/your/game --watch
```

**Экспорт отчётов**

```powershell
python -m asset_guard path/to/your/game --json report.json --markdown report.md
```

</details>

## 04 / Технические особенности

### Анализ текстур

Asset Guard считывает заголовок изображения, не загружая целиком весь файл в оперативную память. Это позволяет определять размеры текстур и проверять их характеристики с меньшими затратами ресурсов.

Поддерживаются заголовки форматов PNG, JPEG, WebP, BMP, GIF и TGA.

### Поиск дубликатов

Для поиска побайтовых дубликатов используется три этапа:

```text
FILE SIZE → PARTIAL BLAKE2B → FULL SHA-256
```

1. Сравнение размеров файлов.
2. Сравнение первых и последних 8 КБ с помощью BLAKE2b.
3. Полная проверка совпавших кандидатов с помощью SHA-256.

Полное хеширование выполняется потоково, блоками по 64 КБ.

### Контроль ресурсов и безопасность

- Проверка разрешения текстур и соответствия Power-of-Two.
- Оценка примерного расхода VRAM с учётом mipmaps.
- Исключение служебных директорий из сканирования.
- Защита от конфликтов имён и совпадений регистра в Windows.
- Безопасное переименование через временное имя.
- Перенос проблемных файлов в `_ReviewRequired` вместо безвозвратного удаления.

<details>
<summary><strong>Техническая справка</strong></summary>

| Особенность | Реализация |
|:---|:---|
| Проверка имён | O(N) по количеству файлов |
| Чтение заголовков изображений | Первые 64 байта |
| Частичный хеш | BLAKE2b |
| Полный хеш | SHA-256 |
| Размер блока при полном хешировании | 64 КБ |
| Конфигурация | `.assetguard.toml` |

Для визуального сравнения изображений и дополнительной обработки форматов используется Pillow.

</details>

## 05 / Технологии

- **Python** — основная логика приложения.
- **CLI** — интерфейс командной строки.
- **Pillow** — обработка и сравнение изображений.
- **TOML** — конфигурация проекта.
- **Git / GitHub** — контроль версий и совместная разработка.

## 06 / Тестирование

Проект включает 15 автоматических тестов, охватывающих проверку имён, поиск дубликатов, анализ изображений, конфигурацию, исправление файлов, карантин и работу Git-хука.

Запуск тестов:

```powershell
python -m unittest discover -s tests -v
```

## 07 / Структура проекта

| Файл | Назначение |
|:---|:---|
| `ЗАПУСК.bat` | Запуск приложения |
| `launcher.py` | Меню, выбор папки и Drag & Drop |
| `asset_guard/cli.py` | Обработка команд и аргументов |
| `asset_guard/scanner.py` | Сканирование, исправление и карантин |
| `asset_guard/checks.py` | Проверки файлов, папок и дубликатов |
| `asset_guard/image_probe.py` | Анализ заголовков изображений |
| `asset_guard/models.py` | Модели данных и расчёты |
| `asset_guard/config.py` | Загрузка конфигурации |
| `asset_guard/reporter.py` | Вывод и экспорт отчётов |
| `tests/test_asset_guard.py` | Автоматические тесты |

## 08 / Команда

**Эгида архива**

| Участник | Роль |
|:---|:---|
| Ангелина | Lead Developer / Backend |
| Саша | Frontend Developer / Designer / Tester |
| Ваня | Project Manager / Director of Happiness |
| Вероника | HR Manager |
| Соня | Strategic Analyst |

---

<div align="center">

### REPOSITORY GUARDIAN

**Разработано для кейса TuderDev**

НКЭиВТ · Hackathon 2026

*Where order protects creation.*

</div>
