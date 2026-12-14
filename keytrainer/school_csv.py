import csv
import io

HEADERS = ["Профиль", "Дата (UTC)", "Упражнение", "Зн/мин", "Первая точность, %", "Ошибки"]


def result_cells(row):
    metrics = row["metrics"]
    first = metrics["first"]
    return [row["name"], row["stamp"], row["title"], f"{metrics['net']:.1f}",
            f"{first:.1f}" if first is not None else "—", str(metrics["errors"])]


def write_csv(path, rows=None):
    with open(path, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        if rows is None:
            writer.writerow(["name", "class"])
            return
        writer.writerow(HEADERS)
        for row in rows:
            writer.writerow(["'" + cell if cell.lstrip().startswith(("=", "+", "-", "@")) else cell
                             for cell in result_cells(row)])


def import_roster(db, text, group=None):
    if group is None:
        header = text.partition("\n")[0]
        delimiter = ";" if ";" in header else ","
        reader = csv.DictReader(io.StringIO(text), delimiter=delimiter, strict=True)
        if not {"name", "class"}.issubset(reader.fieldnames or []):
            raise ValueError("Нужны колонки name,class")
        entries = ((row.get("name"), row.get("class")) for row in reader)
    else:
        entries = ((line, group) for line in text.splitlines() if line.strip())
    count = 0
    with db:
        for name, classroom in entries:
            name = (name or "").strip()
            if not 1 <= len(name) <= 80 or classroom is None:
                raise ValueError("Проверьте имя и класс в записи № " + str(count + 1))
            db.execute("INSERT INTO users(name,class) VALUES(?,?) ON CONFLICT(name) DO UPDATE SET class=excluded.class",
                       (name, classroom.strip()))
            count += 1
        if not count:
            raise ValueError("Список учеников пуст")
    return count
