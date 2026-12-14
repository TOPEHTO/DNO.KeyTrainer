import json
import random
from pathlib import Path

LAYOUTS = {
    key: json.loads((Path(__file__).parent / "layouts" / f"{key}.json").read_text(encoding="utf-8"))
    for key in ("ru", "en")
}
STAGES = ["Диагностика","Опорная позиция","Средний ряд","Верхний ряд","Нижний ряд","Алфавит",
          "Регистр","Пунктуация","Числа","Спецсимволы","Читаем и печатаем","Темп","Деловая практика","Экзамен"]
# Каждая строка задаёт отдельную учебную цель. Вертикальная черта разделяет упражнения.
MATERIAL = {
"ru": [
"тихо|река|две руки|лёгкий шаг|пять минут|счёт до ста|пиши ровно|смена темпа|длина слова|школа рядом|мелкий шрифт|диагностика пройдена",
"аа оо|ао оа|ва ло|ыва олд|фы дж|фыва олдж|ав ов|ал ла|афа оло|вава лоло|фал вал|два вала",
"ап па|ро ор|пр рп|пар|ров|пора|плод|двор|лапа|вода|провод|пропала фара",
"ку ук|ен не|ги иг|шщ щш|йц цй|зх хз|ке ек|нг гн|цена|шнур|купол|кенгуру",
"яч ча|см мс|ит ти|ьб бь|юя яю|ми им|чисто|смысл|мосты|мять|тюль|синий мяч",
"ёлка|объём|съезд|ёжик|юность|чаша|жизнь|щавель|эхо|цапля|финиш|хлеб",
"Анна|Москва|Ока|Ямал|Волга|Юра|Ёж|Чита|Тула|Алтай|Казань|Дальний Восток",
"Стой!|Куда?|Да, иду.|Лес: сосны и ель.|Ура! Ура!|Вот так...|День (ясный)|кто-то|точка; пауза|«Привет»|Да — верно.|Он сказал: «Жду».",
"10 01|23 32|45 54|67 76|89 98|1024|3,14|08:45|12.05|1/2|100 000|2026–2027",
"+7|№ 15|50%|а = б|<тег>|[ряд]|{ключ}|дом@почта|#школа|2 * 8|путь/файл|цена ₽",
"Снег лёг на тёплую землю.|Ручей огибает корни сосны.|Синица ждёт у кормушки.|Вода в тени остывает медленнее.|Карта помогает сверить маршрут.|Луна отражает свет Солнца.|Маяк подаёт сигнал кораблям.|После дождя пахнет хвоей.|В музее открыли зал графики.|Мост соединяет два берега.|Звонок застал нас в библиотеке.|К вечеру на реке утих ветер.",
"так как|день за днём|легко писать|слово за словом|плавный шаг|вдох и выдох|руки на месте|один два три|тише воды|пора домой|всё впереди|быстро и точно",
"Тема письма: итоги недели.|Секция А, ряд 4, место 12.|На складе осталось 38 деталей.|Встреча начнётся в 15:30.|В таблице две колонки.|Проверьте версию 2.7.1.|Бюджет вырос на 8,5%.|Отчёт готов к отправке.|Каталог: книги и карты.|Укажите номер заявки № 304.|Тираж составил 1200 штук.|Срок сдачи — 21 мая.",
"Сквозь туман проступал берег.|На полке лежал старый атлас.|Кто первым заметил звезду?|На часах было 11:42.|Шаг за шагом выстроился мост.|Выставка открыта до пятницы.|Группа заняла места в зале.|Новая глава начинается здесь.|У костра слышны тихие голоса.|К вечеру мастер закончил эскиз.|Семь раз проверь расчёт.|Высокая точность требует внимания."
],
"en": [
"ink|river|both hands|quiet step|five minutes|count to ten|type evenly|change pace|long words|school gate|fine print|check complete",
"ff jj|fj jf|df jk|sdf jkl|as l;|asdf jkl;|fa ja|fl lf|aff jll|dad lad|ask a lad|a sad lass",
"fg gf|hj jh|gh hg|gas|had|flag|glass|dash|shall|flask|salad|a glad lad",
"qw wq|er re|ty yt|ui iu|op po|we ew|tree|quiet|power|tower|write|upper row",
"zx xz|cv vc|bn nb|mm nn|vb bv|xc cx|mix|cabin|vivid|bamboo|zinc|calm breeze",
"jazz|quick|waltz|fox|vivid|nymph|glyph|jump|box|zeal|frost|sphinx",
"Anna|London|June|York|Alice|River Lea|Oak Street|Friday|April|New Dawn|North Pole|Blue Lake",
"Stop!|Ready?|Yes, please.|List: tea and milk.|Go! Run!|Wait...|Day (clear)|well-lit|rest; resume|What now?|It's fine.|She said, \"Hi.\"",
"01 10|12 21|34 43|56 65|78 87|90 09|2048|3.14|09:15|06/12|10,000|2001-2026",
"+44|No. 5|25%|a = b|<tag>|[row]|{key}|me@home|#club|4 * 2|dir/file|$19",
"Snow covered the narrow path.|The stream winds around a pine.|A small bird waits by the feeder.|Water cools in the shade.|We marked the trail on a map.|The moon reflects sunlight.|A beacon guides boats home.|The air smells of pine after rain.|The museum opened a new room.|A bridge joins the two banks.|We met at the library door.|By dusk the wind had eased.",
"one by one|day after day|easy typing|word by word|steady pace|in and out|hands at rest|one two three|still water|time for home|look ahead|speed and care",
"Subject: weekly notes.|Hall A, row 4, seat 12.|We have 38 parts left.|The meeting starts at 15:30.|Add two columns to the table.|Check version 2.7.1.|Costs rose by 8.5%.|The report is ready to send.|Catalog: maps and books.|Please quote order #304.|We printed 1,200 copies.|Submit the draft by May 21.",
"The shore appeared in the mist.|An old atlas lay on the shelf.|Who saw the first star?|The clock read 11:42.|Step by step the bridge took shape.|The show ends on Friday.|The class took their seats.|A new chapter begins here.|Soft voices drifted from the camp.|The artist finished at dusk.|Check the figures twice.|A steady rhythm takes practice."
]}
TIPS = ["Наберите образец в естественном темпе.", "Найдите метки на опорных клавишах и смотрите на экран.",
        "Возвращайте пальцы на средний ряд.", "Тянитесь к верхнему ряду без перемещения всей кисти.",
        "Согните палец к нижнему ряду.", "Сохраняйте ритм на редких буквах.", "Удерживайте Shift противоположной рукой.",
        "Следите за пробелами вокруг знаков.", "Сначала найдите цифру, затем возвращайте палец на опору.",
        "Проверьте сочетание с Shift.", "Прочитайте предложение целиком.", "Удерживайте одинаковый интервал между словами.",
        "Сверяйте каждое значение с образцом.", "Работайте самостоятельно, сохраняя точность."]
CODE = {"Python":"for item in items:\n    print(item)", "HTML":'<p class="note">Hello</p>',
        "CSS":".note {\n  color: navy;\n}", "JavaScript":"const sum = (a, b) => a + b;",
        "SQL":"SELECT name FROM books ORDER BY name;", "Bash":'for name in a b; do\n  echo "$name"\ndone',
        "C":"int main(void) {\n    return 0;\n}", "C++":"std::vector<int> values{1, 2, 3};",
        "JSON":'{\n  "name": "Ada",\n  "active": true\n}', "YAML":"lesson:\n  title: Home row\n  minutes: 5"}


def course(layout):
    result = []
    for stage, line in enumerate(MATERIAL[layout]):
        units = line.split("|")
        for i,unit in enumerate(units):
            if stage in (1,2,3,4,5,6,8,9,11):
                text = " ".join([unit,unit,units[max(0,i-1)],unit])
            elif stage in (10,12,13):
                text = " ".join([unit, units[(i+1)%len(units)], units[(i+5)%len(units)]])
            else:
                text = " ".join([unit, units[(i+1)%len(units)], unit])
            result.append((f"{stage}.{i+1}  {STAGES[stage]} · {unit}",text,TIPS[stage]))
    return result


def practice(layout, mode, missed=None):
    material = MATERIAL[layout]
    if mode == "Работа над ошибками" and missed:
        words = [w for stage in material for part in stage.split("|") for w in part.split()]
        weights = [1 + sum(missed.get(c,0) for c in w) for w in words]
        return " ".join(random.choices(words,weights=weights,k=18))
    if mode == "Слова":
        return " ".join(random.sample(material[5].split("|"),10))
    return " ".join(random.sample(material[13 if mode=="Экзамен" else 10].split("|"),6))
