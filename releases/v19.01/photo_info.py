# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""12.5: „Informacje o pliku” — EXIF, IPTC i XMP jednego zdjęcia w czytelnych sekcjach (tylko odczyt).

Zwraca listę sekcji [(tytuł, [(nazwa, wartość), ...]), ...]; puste pola są pomijane.
"""

import re
from datetime import datetime
from fractions import Fraction
from pathlib import Path

from PIL import ExifTags, Image, IptcImagePlugin

EXIF_IFD, GPS_IFD = 0x8769, 0x8825

EXPOSURE_PROGRAMS = {0: "nieokreślony", 1: "ręczny", 2: "automatyczny", 3: "priorytet przysłony",
                     4: "priorytet migawki", 5: "kreatywny", 6: "sport", 7: "portret", 8: "krajobraz"}
METERING = {0: "nieznany", 1: "uśredniony", 2: "centralnie ważony", 3: "punktowy", 4: "wielopunktowy",
            5: "matrycowy", 6: "częściowy"}
WHITE_BALANCE = {0: "automatyczny", 1: "ręczny"}
EXPOSURE_MODES = {0: "automatyczna", 1: "ręczna", 2: "bracketing"}
SCENE_TYPES = {0: "standardowa", 1: "krajobraz", 2: "portret", 3: "noc"}

IPTC_FIELDS = {(2, 80): "Autor", (2, 116): "Prawa autorskie", (2, 120): "Opis", (2, 105): "Nagłówek",
               (2, 25): "Słowa kluczowe", (2, 90): "Miasto", (2, 101): "Kraj", (2, 5): "Tytuł"}
XMP_FIELDS = (("dc:creator", "Autor"), ("dc:rights", "Prawa autorskie"), ("dc:description", "Opis"),
              ("dc:title", "Tytuł"), ("dc:subject", "Słowa kluczowe"), ("xmp:CreatorTool", "Program"),
              ("xmp:Rating", "Ocena"), ("photoshop:City", "Miasto"), ("Iptc4xmpCore:Location", "Miejsce"))


def _text(value):
    if value is None:
        return ""
    if isinstance(value, bytes):
        for encoding in ("utf-8", "cp1250", "latin-1"):
            try:
                value = value.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
    if isinstance(value, (list, tuple)):
        return ", ".join(t for t in (_text(v) for v in value) if t)
    return str(value).replace("\x00", "").strip()


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _fmt(value, digits=1):
    number = _number(value)
    if number is None:
        return ""
    return f"{number:.{digits}f}".rstrip("0").rstrip(".") if digits else str(round(number))


def _exposure(value):
    number = _number(value)
    if not number:
        return ""
    if number >= 1:
        return f"{_fmt(number)} s"
    return f"1/{round(1 / number)} s"


def _dms(values, ref):
    try:
        deg, minutes, seconds = (float(v) for v in values)
    except (TypeError, ValueError, ZeroDivisionError):
        return None, ""
    decimal = deg + minutes / 60 + seconds / 3600
    ref = _text(ref)
    if ref in ("S", "W"):
        decimal = -decimal
    return decimal, f"{int(deg)}° {int(minutes)}′ {seconds:.2f}″ {ref}"


def software(path):
    """Aplikacja (program aparatu), w której zrobiono zdjęcie — EXIF „Software” albo XMP „CreatorTool”."""
    try:
        with Image.open(path) as image:
            value = _text(image.getexif().get(0x0131))
            if not value:
                value = _xmp_value(_xmp_text(image), "xmp:CreatorTool")
            return value
    except (OSError, ValueError, SyntaxError):
        return ""


def _xmp_text(image):
    raw = image.info.get("xmp") or image.info.get("XML:com.adobe.xmp") or b""
    return _text(raw) if raw else ""


def _xmp_value(xmp, tag):
    if not xmp:
        return ""
    attribute = re.search(rf'{re.escape(tag)}="([^"]*)"', xmp)
    if attribute:
        return attribute.group(1).strip()
    element = re.search(rf"<{re.escape(tag)}[^>]*>(.*?)</{re.escape(tag)}>", xmp, re.S)
    if not element:
        return ""
    items = re.findall(r"<rdf:li[^>]*>(.*?)</rdf:li>", element.group(1), re.S)
    values = items or [element.group(1)]
    return ", ".join(re.sub(r"<[^>]+>", "", v).strip() for v in values if re.sub(r"<[^>]+>", "", v).strip())


def read_info(path):
    """Sekcje informacji o pliku. Błąd odczytu → jedna sekcja z opisem błędu."""
    path = Path(path)
    sections = []
    stat = path.stat() if path.exists() else None
    file_rows = [("Nazwa", path.name), ("Folder", str(path.parent))]
    if stat is not None:
        file_rows.append(("Rozmiar", f"{stat.st_size / 1048576:.2f} MB".replace(".", ",") if stat.st_size >= 1048576
                          else f"{stat.st_size / 1024:.0f} kB"))
        file_rows.append(("Zmodyfikowano", datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")))
    try:
        image = Image.open(path)
    except (OSError, ValueError, SyntaxError) as exc:
        return [("Plik", file_rows), ("Błąd", [("Odczyt", str(exc))])]
    with image:
        file_rows.append(("Wymiary", f"{image.width} × {image.height} px"))
        file_rows.append(("Format", image.format or ""))
        exif = image.getexif()
        detail = exif.get_ifd(EXIF_IFD) if exif else {}
        gps = exif.get_ifd(GPS_IFD) if exif else {}
        sections.append(("Plik", file_rows))

        camera = [("Producent", _text(exif.get(0x010F))), ("Model", _text(exif.get(0x0110))),
                  ("Aplikacja", _text(exif.get(0x0131))),
                  ("Obiektyw", _text(detail.get(0xA434))),
                  ("Data zdjęcia", _text(detail.get(0x9003) or exif.get(0x0132)).replace(":", "-", 2)),
                  ("Strefa czasowa", _text(detail.get(0x9011)))]
        sections.append(("Aparat", camera))

        focal = _number(detail.get(0x920A))
        focal35 = detail.get(0xA405)
        params = [("Czas naświetlania", _exposure(detail.get(0x829A))),
                  ("Przysłona", f"f/{_fmt(detail.get(0x829D))}" if _number(detail.get(0x829D)) else ""),
                  ("ISO", _text(detail.get(0x8827))),
                  ("Ogniskowa", (f"{_fmt(focal)} mm" if focal else "") +
                   (f" (35 mm: {focal35} mm)" if focal35 else "")),
                  ("Korekta ekspozycji", f"{Fraction(_number(detail.get(0x9204))).limit_denominator(6)} EV"
                   if _number(detail.get(0x9204)) else ""),
                  ("Program", EXPOSURE_PROGRAMS.get(detail.get(0x8822), "")),
                  ("Pomiar światła", METERING.get(detail.get(0x9207), "")),
                  ("Lampa błyskowa", ("" if detail.get(0x9209) is None else
                                      "błysnęła" if int(detail.get(0x9209)) & 1 else "nie błysnęła")),
                  ("Balans bieli", WHITE_BALANCE.get(detail.get(0xA403), "")),
                  ("Tryb ekspozycji", EXPOSURE_MODES.get(detail.get(0xA402), "")),
                  ("Scena", SCENE_TYPES.get(detail.get(0xA406), ""))]
        sections.append(("Parametry zdjęcia", params))

        location = []
        if gps:
            lat, lat_text = _dms(gps.get(2), gps.get(1))
            lon, lon_text = _dms(gps.get(4), gps.get(3))
            if lat is not None and lon is not None:
                location += [("Szerokość", lat_text), ("Długość", lon_text),
                             ("Współrzędne", f"{lat:.6f}, {lon:.6f}")]
            altitude = _number(gps.get(6))
            if altitude is not None:
                below = gps.get(5) in (1, b"\x01")
                location.append(("Wysokość", f"{'-' if below else ''}{altitude:.1f}".replace(".", ",") + " m n.p.m."))
            direction = _number(gps.get(17))
            if direction is not None:
                ref = {"T": "geograficzny", "M": "magnetyczny"}.get(_text(gps.get(16)), "")
                location.append(("Kierunek zdjęcia", f"{direction:.0f}°" + (f" ({ref})" if ref else "")))
            error = _number(gps.get(31))
            if error:
                location.append(("Dokładność GPS", f"{error:.0f} m"))
            stamp = gps.get(7)
            if stamp and gps.get(29):
                try:
                    hours, minutes, seconds = (float(v) for v in stamp)
                    location.append(("Czas GPS (UTC)", f"{_text(gps.get(29)).replace(':', '-')} "
                                                       f"{int(hours):02d}:{int(minutes):02d}:{int(seconds):02d}"))
                except (TypeError, ValueError, ZeroDivisionError):
                    pass
        sections.append(("Lokalizacja", location or [("GPS", "brak danych GPS w zdjęciu")]))

        author = [("Autor", _text(exif.get(0x013B))), ("Prawa autorskie", _text(exif.get(0x8298))),
                  ("Opis", _text(exif.get(0x010E)))]
        try:
            iptc = IptcImagePlugin.getiptcinfo(image) or {}
        except (OSError, ValueError, SyntaxError):
            iptc = {}
        for key, label in IPTC_FIELDS.items():
            value = _text(iptc.get(key))
            if value:
                author.append((f"{label} (IPTC)", value))
        xmp = _xmp_text(image)
        for tag, label in XMP_FIELDS:
            value = _xmp_value(xmp, tag)
            if value:
                author.append((f"{label} (XMP)", value))
        sections.append(("Autor i opis", author))

        known = {0x010F, 0x0110, 0x0131, 0x0132, 0x013B, 0x8298, 0x010E, EXIF_IFD, GPS_IFD}
        other = []
        for tag, value in list(exif.items()) + list(detail.items()):
            if tag in known or tag in {0x9003, 0x9011, 0xA434, 0x829A, 0x829D, 0x8827, 0x920A, 0xA405, 0x9204,
                                       0x8822, 0x9207, 0x9209, 0xA403, 0xA402, 0xA406, 0x927C, 0x9286, 0xA005}:
                continue
            text = _text(value)
            if text and len(text) <= 80:
                other.append((ExifTags.TAGS.get(tag, f"Tag 0x{tag:04X}"), text))
        sections.append(("Pozostałe EXIF", other))
    return [(title, [(name, value) for name, value in rows if value]) for title, rows in sections]


def as_text(sections):
    """Wszystkie informacje jako zwykły tekst (do schowka)."""
    lines = []
    for title, rows in sections:
        if not rows:
            continue
        lines.append(f"[{title}]")
        lines += [f"{name}: {value}" for name, value in rows]
        lines.append("")
    return "\n".join(lines).strip()
