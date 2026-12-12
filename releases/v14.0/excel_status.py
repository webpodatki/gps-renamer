# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""12.3: zakładka „Dokumentacja zdjęciowa” w pliku Excela listy obiektów.

Zasady:
- pierwsza zakładka (i każda inna poza „Dokumentacja zdjęciowa”) zostaje bez zmian w danych,
- kolumna „Uwagi” wpisana przez użytkownika nigdy nie jest nadpisywana,
- przed każdym zapisem powstaje kopia zapasowa pliku,
- plik otwarty w Excelu → czytelny komunikat, bez zapisu.
"""

import os
import shutil
from datetime import datetime
from pathlib import Path

from object_list import (DOCUMENTATION_SHEET, DONE, MISSING, PENDING, STATE_DESCRIPTIONS, STATE_LABELS,
                         _header_key, read_table)

# 12.4: „Notatka” — notatki zdjęć wpisane w programie (zapisywane za każdym razem od nowa);
# „Uwagi” — kolumna użytkownika, nigdy nienadpisywana.
HEADERS = ["ID (fid)", "Województwo", "Miasto", "Ulica", "Numer", "Stan", "Data zdjęć", "Liczba zdjęć", "Notatka",
           "Uwagi"]
# 14.0: wspólna paleta — fiolet = zapisane (udokumentowane), bursztyn = czeka na zapis
FILLS = {DONE: "E9DDFB", PENDING: "FFEB9C", MISSING: "FFC7CE"}
FONTS = {DONE: "5A32A3", PENDING: "9C5700", MISSING: "9C0006"}
HEADER_ROW = 3
BACKUPS_KEPT = 20


class ExcelBusy(RuntimeError):
    pass


def _file_is_open(path):
    """Excel blokuje otwarty plik i tworzy obok plik „~$nazwa.xlsx”."""
    path = Path(path)
    if (path.parent / ("~$" + path.name)).exists():
        return True
    try:
        with path.open("r+b"):
            pass
    except PermissionError:
        return True
    except OSError:
        return False
    return False


def _column(headers, *names):
    keys = [_header_key(h) for h in headers]
    for name in names:
        if name in keys:
            return keys.index(name)
    return None


def _table_values(source):
    """Dla każdego wiersza listy (numer jak w ObjectList: od 2) — fid i województwo z oryginalnej tabeli."""
    headers, rows = read_table(source)
    fid = _column(headers, "fid", "id obiektu", "id budynku", "id")
    region = _column(headers, "wojewodztwo", "woj")
    values = {}
    for index, row in enumerate(rows, 2):
        values[index] = (row[fid] if fid is not None else None, row[region] if region is not None else None)
    return values


def _old_notes(sheet):
    """Uwagi z poprzedniej wersji zakładki, według ID."""
    notes = {}
    header_row = id_col = notes_col = None
    for row in sheet.iter_rows(min_row=1, max_row=6):
        names = [str(cell.value or "").strip() for cell in row]
        if "Uwagi" in names:
            header_row = row[0].row
            notes_col = names.index("Uwagi") + 1
            id_col = next((i + 1 for i, name in enumerate(names) if name.startswith("ID")), 1)
            break
    if header_row is None:
        return notes
    for row in sheet.iter_rows(min_row=header_row + 1, values_only=True):
        key = row[id_col - 1] if len(row) >= id_col else None
        note = row[notes_col - 1] if len(row) >= notes_col else None
        if key not in (None, "") and note not in (None, ""):
            notes[str(key).strip()] = note
    return notes


def _backup(path, folder, now):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{Path(path).stem}_kopia_{now:%Y-%m-%d_%H-%M-%S}{Path(path).suffix}"
    shutil.copy2(path, target)
    copies = sorted(folder.glob(f"{Path(path).stem}_kopia_*{Path(path).suffix}"))
    for old in copies[:-BACKUPS_KEPT]:
        try:
            old.unlink()
        except OSError:
            pass
    return target


def _plain_id(value):
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def documentation_rows(project, session=None, notes=None):
    """12.5: wiersze zakładki „Dokumentacja zdjęciowa” (te same dla Excela i dla zakładki „Tabela” w programie).
    Zwraca (lista (stan, wiersz według HEADERS), liczniki stanów)."""
    values = _table_values(Path(project.objects.source))
    states = project.states(session)
    counts = {DONE: 0, PENDING: 0, MISSING: 0}
    lines = []
    for entry in project.objects.entries:
        fid, region = values.get(entry.get("row"), (None, None))
        shown_id = _plain_id(fid) if fid not in (None, "") else entry["id"]
        info = states.get(entry["id"], {"state": MISSING, "photos": 0, "dates": [], "notes": []})
        counts[info["state"]] += 1
        lines.append((info["state"], [shown_id, region or "", entry["city"], entry["street"], entry["number"],
                                      STATE_LABELS[info["state"]], ", ".join(info["dates"]), info["photos"],
                                      "; ".join(info.get("notes", [])),
                                      (notes or {}).get(str(shown_id).strip(), "")]))
    return lines, counts


def documentation_target(project):
    """12.5: plik, do którego trafia zakładka (sama lista .xlsx albo „…_dokumentacja.xlsx” obok CSV)."""
    source = Path(project.objects.source)
    return source if source.suffix.lower() == ".xlsx" else source.with_name(source.stem + "_dokumentacja.xlsx")


def documentation_busy(project):
    """12.5: czy plik zakładki jest teraz otwarty w Excelu (szybkie sprawdzenie, bez zapisu)."""
    target = documentation_target(project)
    return target.exists() and _file_is_open(target)


def write_documentation(project, session=None, now=None):
    """Zapisuje zakładkę „Dokumentacja zdjęciowa”. Zwraca (ścieżka pliku, ścieżka kopii, liczniki)."""
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    now = now or datetime.now()
    objects = project.objects
    source = Path(objects.source)
    if not source.is_file():
        raise FileNotFoundError(f"Nie znaleziono pliku listy obiektów: {source}. "
                                "Podłącz listę ponownie albo przywróć plik w tym miejscu.")
    if source.suffix.lower() == ".xlsm":
        raise ValueError("Plik z makrami (.xlsm) nie jest zmieniany. Zapisz listę jako zwykły plik .xlsx.")
    excel = source.suffix.lower() == ".xlsx"
    target = source if excel else source.with_name(source.stem + "_dokumentacja.xlsx")
    if target.exists() and _file_is_open(target):
        raise ExcelBusy(f"Plik „{target.name}” jest otwarty w Excelu. Zamknij go — program zapisze zmiany sam.")

    backup = _backup(target, project.folder / "Kopie_Excela", now) if target.exists() else None

    book = load_workbook(target) if target.exists() else Workbook()
    if not target.exists():
        book.remove(book.active)
    notes = {}
    position = None
    if DOCUMENTATION_SHEET in book.sheetnames:
        old = book[DOCUMENTATION_SHEET]
        notes = _old_notes(old)
        position = book.sheetnames.index(DOCUMENTATION_SHEET)
        book.remove(old)
    sheet = book.create_sheet(DOCUMENTATION_SHEET, position if position is not None else len(book.sheetnames))

    # 12.3: plik otwiera się w Excelu od razu na tej zakładce (dane pozostałych zakładek bez zmian).
    for other in book.worksheets:
        other.sheet_view.tabSelected = False
    book.active = book.sheetnames.index(DOCUMENTATION_SHEET)
    sheet.sheet_view.tabSelected = True
    sheet["A1"] = f"Stan na: {now:%Y-%m-%d, godz. %H:%M}"
    sheet["A1"].font = Font(bold=True, size=12)
    sheet["A2"] = " · ".join(f"{STATE_LABELS[s]} — {STATE_DESCRIPTIONS[s]}" for s in (DONE, PENDING, MISSING))
    sheet["A2"].font = Font(italic=True, color="555555")
    for column, title in enumerate(HEADERS, 1):
        cell = sheet.cell(HEADER_ROW, column, title)
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="DDEBF7")
    lines, counts = documentation_rows(project, session, notes)
    for row_number, (state, line) in enumerate(lines, HEADER_ROW + 1):
        for column, value in enumerate(line, 1):
            sheet.cell(row_number, column, value)
        state_cell = sheet.cell(row_number, 6)
        state_cell.fill = PatternFill("solid", fgColor=FILLS[state])
        state_cell.font = Font(color=FONTS[state], bold=True)
    last = HEADER_ROW + len(objects.entries)
    sheet.auto_filter.ref = f"A{HEADER_ROW}:{get_column_letter(len(HEADERS))}{max(last, HEADER_ROW)}"
    sheet.freeze_panes = f"A{HEADER_ROW + 1}"
    for column, width in enumerate((12, 16, 16, 26, 9, 28, 24, 12, 32, 40), 1):
        sheet.column_dimensions[get_column_letter(column)].width = width
    for row in sheet.iter_rows(min_row=HEADER_ROW + 1, min_col=9, max_col=10):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    tmp = target.with_name(target.stem + ".zapis_tmp" + target.suffix)
    book.save(tmp)
    try:
        os.replace(tmp, target)
    except PermissionError as exc:
        tmp.unlink(missing_ok=True)
        raise ExcelBusy(f"Nie można zapisać „{target.name}” — plik jest prawdopodobnie otwarty w Excelu. "
                        "Zamknij go i spróbuj ponownie.") from exc
    return target, backup, counts
