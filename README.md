<div align="center">

<img src="assets/banner.png" width="100%" alt="Repository Guardian">

# REPOSITORY GUARDIAN

### ASSET GUARD

**ЭГИДА АРХИВА**

*An elegant order for digital worlds.*

![Python](https://img.shields.io/badge/Python-3.11%2B-315C48?style=flat-square&logo=python&logoColor=E8DFC9)
![CLI](https://img.shields.io/badge/Interface-CLI-C5A66A?style=flat-square)
![Status](https://img.shields.io/badge/Project-Hackathon-315C48?style=flat-square)

</div>

---

<div align="center">

**━━━━━━━━━━━━━━━** <span style="color:#C5A66A">✦</span> **━━━━━━━━━━━━━━━**

### 01 / О ПРОЕКТЕ

</div>

**Repository Guardian (Asset Guard)** — локальная CLI-утилита на Python для автоматической проверки игровых репозиториев.

Инструмент помогает поддерживать порядок в файлах, находить дубликаты и контролировать игровые ресурсы, предотвращая накопление технического беспорядка в проекте.

<div align="center">

<span style="color:#315C48">━━━━━━━━━━━━━━━━━━━━━━━━━━━━</span>

### 02 / ВОЗМОЖНОСТИ

</div>

| Модуль | Описание |
|:---|:---|
| **Name Checker** | Проверка имён файлов, форматов названий, запрещённых символов и лишних суффиксов. |
| **Duplicate Finder** | Поиск побайтовых дубликатов, совпадений регистра и визуально одинаковых изображений. |
| **Asset Inspector** | Контроль размера ассетов, разрешения текстур, расхода VRAM и Power-of-Two. |
| **CLI Reporter** | Вывод результатов проверки и создание отчётов JSON / Markdown. |

Поддерживаются пресеты для **Unreal Engine** и **Unity**.

<div align="center">

<span style="color:#C5A66A">━━━━━━━━━━━━━━━━━━━━━━━━━━━━</span>

### 03 / НАЧАЛО РАБОТЫ

</div>

**Требования:** Python 3.11 или новее. Базовый запуск не требует установки дополнительных зависимостей.

```powershell
# Создать демонстрационный репозиторий
python create_demo_repo.py

# Запустить проверку
python -m asset_guard demo_game_repo
```

<details>
<summary><b>Дополнительные команды</b></summary>

**Выбор игрового движка**
```powershell
python -m asset_guard demo_game_repo --preset unreal
python -m asset_guard demo_game_repo --preset unity
```

**Проверка отдельных файлов**
```powershell
python -m asset_guard demo_game_repo --files assets/textures/texture.png
python -m asset_guard demo_game_repo --paths-file changed_files.txt
```

**Сохранение отчётов**
```powershell
python -m asset_guard demo_game_repo --json report.json --markdown report.md
```

**Настройка проекта**
```powershell
python -m asset_guard path/to/your/game --init
```

**Проверка перед коммитом**
```powershell
python -m asset_guard path/to/your/game --install-hook
```

</details>

<div align="center">

<span style="color:#315C48">━━━━━━━━━━━━━━━━━━━━━━━━━━━━</span>

### 04 / ТЕСТИРОВАНИЕ

</div>

```powershell
python -m unittest discover -s tests -v
```

<div align="center">

<span style="color:#C5A66A">━━━━━━━━━━━━━━━━━━━━━━━━━━━━</span>

### 05 / ТЕХНОЛОГИИ

</div>

`Python 3.11+` &nbsp; · &nbsp; `CLI` &nbsp; · &nbsp; `Git` &nbsp; · &nbsp; `GitHub` &nbsp; · &nbsp; `Pillow`

<div align="center">

<span style="color:#315C48">━━━━━━━━━━━━━━━━━━━━━━━━━━━━</span>

### 06 / КОМАНДА

**ЭГИДА АРХИВА**

</div>

| Участник | Роль |
|:---|:---|
| Ангелина | Lead Developer / Backend |
| Саша | Frontend Developer / Designer / Tester |
| Ваня | Project Manager / Director of Happiness |
| Вероника | HR Manager |
| Соня | Strategic Analyst |

---

<div align="center">

<span style="color:#C5A66A">✦</span>

### REPOSITORY GUARDIAN

**Разработано для кейса TuderDev**

НКЭиВТ · Hackathon 2026

*Where order protects creation.*

<span style="color:#315C48">━━━━━━━━━━━━━━━━━━━━━━━━━━━━</span>

</div>
