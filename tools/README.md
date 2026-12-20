# Проверка и сборка первого этапа

Запускайте команды из корня репозитория. Для проверки достаточно Python 3.10 или новее.

```sh
python3 tools/sdd.py check
```

Скрипт сверяет коды требований, действий UML и критериев приёмки, содержимое таблиц и версии документов. Решения по спецификации и плану принимает рецензент.

## Обновление документов

Сначала проверьте локальные изменения командой `git status --short`. Требования редактируются в [spec.md](../Stage%201/SDD/spec.md), тексты плана и задач — в [шаблоне плана](.build/plan.template.md) и [шаблоне задач](.build/tasks.template.md). До рецензии на спецификацию используйте предварительную сборку.

```sh
python3 tools/sdd.py specify
python3 tools/sdd.py plan --preview
python3 tools/sdd.py tasks --preview
python3 tools/sdd.py check
```

Содержательные изменения и результаты проверки записываются в [журнал](../Stage%201/SDD/review/log.md). Таблицы CSV создаются из спецификации, разделитель — точка с запятой.

## Рецензирование

Перед рецензией сохраните проверяемую версию в Git. Для каждого решения приложите отдельный файл в [review](../Stage%201/SDD/review/). В [gates.json](../Stage%201/SDD/review/gates.json) укажите рецензента (`reviewer`), дату (`date`), хеш проверенного коммита (`revision`) и путь к решению от корня проекта (`decision_file`). Статус `approved` ставится только при явном согласовании этой версии. [Бланк](../Stage%201/SDD/review/form.md) служит для оформления отзыва.

1. После согласования спецификации преподавателем (G1) выполните `python3 tools/sdd.py plan`, затем `python3 tools/sdd.py tasks --preview` и `python3 tools/sdd.py check`. Зафиксируйте план в Git и передайте его на проверку.
2. После согласования плана (G2) выполните `python3 tools/sdd.py tasks` и `python3 tools/sdd.py check`. Сохраните задачи и запись в журнале в Git.

При изменении согласованного документа потребуется рецензия новой версии.

## Диаграммы и отчёт

Если изменились схемы, сначала перенесите ручные правки из [draw.io](../Stage%201/Диаграммы/Исходники/games.drawio) в [models.py](.build/models.py). Следующие команды перезаписывают исходники и изображения диаграмм, а также альбом UML. Для сборки нужны Inkscape, Liberation Sans, `fc-match`, PyMuPDF и ReportLab.

```sh
python3 tools/.build/models.py
python3 tools/.build/atlas.py
python3 tools/sdd.py check
```

Для черновика отчёта нужны python-docx и LibreOffice Writer. При изменении структуры проверьте номера страниц в [report.py](.build/report.py).

```sh
python3 tools/.build/report.py
soffice --headless --convert-to pdf --outdir .local/build .local/build/ИУС_Дьяченко_Этап1.docx
```

Черновики сохраняются в `.local/build`. Перед заменой файлов в [Stage 1](../Stage%201/) перенесите ручные правки и проверьте титульный лист, оглавление, подписи и разрывы таблиц.
