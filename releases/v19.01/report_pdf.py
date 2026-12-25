# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""15.0: raport PDF — podsumowanie pracy i kontrola kompletności dokumentacji.

Raport powstaje z tych samych danych co GeoPackage (geopackage.write): zdjęcia (●/✔) i obiekty z listy.
Kontrola kompletności: obiekty bez zdjęcia, obiekty z jednym zdjęciem (warto dorobić drugie ujęcie),
zdjęcia bez GPS i zdjęcia przypisane do obiektu spoza listy. Rysuje Qt (QTextDocument → QPdfWriter)."""
import html
from collections import Counter
from datetime import datetime
from pathlib import Path

MIN_PHOTOS = 2  # obiekt z mniejszą liczbą zdjęć trafia do listy „warto uzupełnić”


def completeness(photos, objects, min_photos=MIN_PHOTOS):
    """Wyniki kontroli kompletności (bez Qt — używane też w testach i w oknie programu)."""
    missing = [item for item in objects if item.get("stan") == "brak zdjęcia"]
    few = [item for item in objects if item.get("stan") != "brak zdjęcia"
           and 0 < int(item.get("liczba_zdjec") or 0) < min_photos]
    no_gps = [item for item in photos if item.get("lat") is None]
    off_list = [item for item in photos if objects and not item.get("fid_obiektu")]
    done = sum(1 for item in objects if item.get("stan") == "udokumentowany")
    return {"missing": missing, "few": few, "no_gps": no_gps, "off_list": off_list, "done": done,
            "total": len(objects), "percent": round(100 * done / len(objects)) if objects else None}


def _label(item):
    parts = [item.get("ulica", ""), item.get("numer", "")]
    text = " ".join(part for part in parts if part) or item.get("miejscowosc", "")
    city = item.get("miejscowosc", "")
    return f"{city}, {text}" if city and text != city else text


def build_html(*, folder, photos, objects, list_name="", version="", now=None):
    now = now or datetime.now()
    check = completeness(photos, objects)
    e = html.escape
    out = [f"<h1>GPS Renamer — raport z dokumentacji zdjęciowej</h1>",
           f"<p class='muted'>Folder: {e(str(folder))}<br>Utworzono: {now:%Y-%m-%d %H:%M}"
           + (f" · GPS Renamer {e(version)}" if version else "") + "</p>"]
    states = Counter(item.get("stan", "") for item in photos)
    out.append("<h2>Podsumowanie</h2><table width='100%' cellspacing='0'>")
    out.append(f"<tr><td>Zdjęcia z nową nazwą (●)</td><td class='n'>{states.get('zapisane', 0)}</td></tr>")
    out.append(f"<tr><td>Zdjęcia zatwierdzone, nazwa jeszcze niezmieniona (✔)</td>"
               f"<td class='n'>{states.get('zatwierdzony', 0)}</td></tr>")
    if objects:
        out.append(f"<tr><td>Lista obiektów</td><td class='n'>{e(list_name)}</td></tr>")
        out.append(f"<tr><td>Obiekty udokumentowane</td><td class='n'>{check['done']} z {check['total']}"
                   f" ({check['percent']}%)</td></tr>")
        kinds = Counter(item.get("typ") or "budynek" for item in objects)
        if len(kinds) > 1:
            out.append("<tr><td>Typy obiektów</td><td class='n'>"
                       + e(", ".join(f"{kind}: {count}" for kind, count in sorted(kinds.items()))) + "</td></tr>")
    out.append("</table>")
    out.append("<h2>Kontrola kompletności</h2>")
    if not objects:
        out.append("<p>Bez listy obiektów — sprawdzono tylko zdjęcia.</p>")
    sections = [
        ("Obiekty bez zdjęcia", check["missing"], lambda i: f"{e(str(i.get('fid_obiektu', '')))} · {e(_label(i))}"),
        (f"Obiekty z mniej niż {MIN_PHOTOS} zdjęciami", check["few"],
         lambda i: f"{e(str(i.get('fid_obiektu', '')))} · {e(_label(i))} · {i.get('liczba_zdjec')} zdj."),
        ("Zdjęcia bez GPS", check["no_gps"], lambda i: e(i.get("nazwa", ""))),
        ("Zdjęcia przypisane do adresu spoza listy", check["off_list"],
         lambda i: f"{e(i.get('nazwa', ''))} · {e(_label(i))}"),
    ]
    walk = [item for item in objects if item.get("obchod") in ("trasa obok — brak zdjęcia", "poza trasą")]
    if any(item.get("obchod") for item in objects):  # 16.0: kontrola obchodu (gdy wczytano trasy)
        sections.append(("Kontrola obchodu: obiekty bez zdjęcia (trasa obok / poza trasą)", walk,
                         lambda i: f"{e(str(i.get('fid_obiektu', '')))} · {e(_label(i))} · {e(i.get('obchod', ''))}"
                                   f" · {i.get('odl_trasa_m')} m od śladu"))
    for title, items, line in sections:
        if title.startswith("Zdjęcia przypisane") and not objects:
            continue
        mark = "✔" if not items else "!"
        out.append(f"<h3>{mark} {e(title)}: {len(items)}</h3>")
        if items:
            out.append("<ul>" + "".join(f"<li>{line(item)}</li>" for item in items[:400]) + "</ul>")
            if len(items) > 400:
                out.append(f"<p class='muted'>… oraz {len(items) - 400} kolejnych.</p>")
    events = [item for item in photos if item.get("notatka")]
    if events:  # 16.0: usterki i uwagi — notatki ze zdjęć, z miniaturą (oznaczonej kopii, jeśli jest)
        order = {"Usterka": 0, "Uwaga": 1, "Do zrobienia": 2, "Informacja": 3}
        events.sort(key=lambda i: (order.get(i.get("rodzaj"), 4), i.get("data", ""), i.get("godzina", "")))
        out.append(f"<h2>Usterki i uwagi: {len(events)}</h2><table width='100%' cellspacing='0'>")
        for item in events[:80]:
            image = item.get("oznaczone") or item.get("sciezka") or ""
            picture = (f"<img src='{e(Path(image).as_uri())}' width='150'>" if image and Path(image).is_file()
                       else "")
            out.append(f"<tr><td width='160'>{picture}</td><td><b>{e(item.get('rodzaj') or 'Notatka')}</b>: "
                       f"{e(item.get('notatka', ''))}<br><span class='muted'>{e(_label(item))} · "
                       f"{e(item.get('data', ''))} {e(item.get('godzina', ''))} · {e(item.get('nazwa', ''))}</span>"
                       "</td></tr>")
        out.append("</table>")
        if len(events) > 80:
            out.append(f"<p class='muted'>… oraz {len(events) - 80} kolejnych.</p>")
    if objects:
        out.append("<h2>Obiekty z listy</h2><table width='100%' cellspacing='0'><tr><th>ID</th><th>Typ</th><th>Adres / opis</th>"
                   "<th>Stan</th><th>Zdjęć</th><th>Daty</th></tr>")
        for item in objects:
            out.append(f"<tr><td>{e(str(item.get('fid_obiektu', '')))}</td><td>{e(item.get('typ', ''))}</td>"
                       f"<td>{e(_label(item))}</td><td>{e(item.get('stan', ''))}</td>"
                       f"<td class='n'>{item.get('liczba_zdjec', 0)}</td><td>{e(item.get('data_zdjec', ''))}</td></tr>")
        out.append("</table>")
    if photos:
        out.append("<h2>Zdjęcia</h2><table width='100%' cellspacing='0'><tr><th>Nazwa pliku</th><th>Data</th><th>Stan</th></tr>")
        for item in sorted(photos, key=lambda i: (i.get("data", ""), i.get("godzina", ""), i.get("nazwa", ""))):
            out.append(f"<tr><td>{e(item.get('nazwa', ''))}</td><td>{e(item.get('data', ''))} "
                       f"{e(item.get('godzina', ''))}</td><td>{e(item.get('stan', ''))}</td></tr>")
        out.append("</table>")
    style = ("<style>body{font-family:'Segoe UI',Arial,sans-serif;font-size:9pt;color:#24292f}"
             "h1{font-size:15pt;font-weight:600;margin:0}h2{font-size:12pt;font-weight:600;margin-top:14pt;"
             "color:#2f6db5}h3{font-size:10pt;font-weight:600;margin:6pt 0 2pt 0}.muted{color:#6e7781}"
             "table{border-collapse:collapse}td,th{border:1px solid #d0d7de;padding:3px 6px}"
             "th{background:#f3f6f9;text-align:left}.n{text-align:right}</style>")
    return "<html><head>" + style + "</head><body>" + "".join(out) + "</body></html>"


def write_report(path, **values):
    from PySide6.QtCore import QMarginsF
    from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(15, 15, 15, 15), QPageLayout.Unit.Millimeter)
    writer.setTitle("GPS Renamer — raport")
    writer.setCreator("GPS Renamer")
    document = QTextDocument()
    document.setHtml(build_html(**values))
    document.print_(writer)
    return path
