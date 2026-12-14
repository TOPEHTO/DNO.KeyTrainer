# DNO.KeyTrainer

[Скачать установочный RPM](https://github.com/TOPEHTO/DNO.KeyTrainer/raw/refs/heads/main/releases/0.2.1/dno-keytrainer-0.2.1-1.noarch.rpm) · [Файлы выпуска](releases/0.2.1) · [Шаблон CSV](docs/class-template.csv)

Автономный клавиатурный тренажёр для Linux. Выпуск 0.2.1 содержит нативный русскоязычный интерфейс Qt Widgets, курсы печати, локальные профили и школьные задания. Рабочее имя пакета — dno-keytrainer.

## Установка

На компьютере с DNF откройте терминал в папке с RPM и выполните:

```sh
sudo dnf install ./dno-keytrainer-0.2.1-1.noarch.rpm
dno-keytrainer
```

В KDE приложение также доступно через раздел образования. Административные права нужны для установки системного пакета. Для запуска достаточно обычной учётной записи. В пакете заявлена RPM-возможность python3dist(pyqt5). Доступность её поставщика на конкретной сборке МОС предстоит проверить через `dnf repoquery --whatprovides 'python3dist(pyqt5)'`. Python должен включать sqlite3. Дополнительные возможности используют Qt Multimedia, Qt PrintSupport и локальный espeak-ng либо espeak.

Для запуска из распакованного исходного архива в каталоге проекта выполните `/usr/bin/python3 -m keytrainer`. Тренажёр работает с системным PyQt5 и локальными файлами.

## Обновление и удаление

Установите более свежий RPM через `sudo dnf upgrade ./имя-файла.rpm`. Чтобы удалить приложение, выполните `sudo dnf remove dno-keytrainer`. Профили хранятся в пользовательском каталоге данных XDG и переживают удаление программы. В меню параметров доступны резервное копирование и восстановление.

## Сборка и проверка

Для сборки нужны rpmbuild, GNU tar, gzip, install и стандартные утилиты сборочной системы RPM. Выполните `./packaging/build.sh`. Каталог dist получит бинарный RPM, исходный RPM, архив и SHA256SUMS. Проверка файлов из этого каталога выполняется командой `sha256sum -c SHA256SUMS`. Исходники можно также собрать командой `rpmbuild --rebuild dno-keytrainer-0.2.1-1.src.rpm` в настроенной среде RPM.

Тесты запускаются из корня проекта:

```sh
QT_QPA_PLATFORM=offscreen /usr/bin/python3 -m unittest discover -s tests -v
```

[Руководство пользователя и учителя](docs/GUIDE.md) · [Архитектура, формулы и формат урока](docs/ARCHITECTURE.md) · [Состояние проекта](PROJECT_STATUS.md) · [Протокол проверок](TEST_REPORT.md) · [Матрица функций](docs/MATRIX.md)
