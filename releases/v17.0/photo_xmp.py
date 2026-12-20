# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""17.0: ocena (ulubione = 5 gwiazdek) i oryginalna nazwa pliku zapisane w zdjęciu JPG.

- XMP: xmp:Rating (Eksplorator Windows, Lightroom, digiKam, Zdjęcia Google przy imporcie) i
  xmpMM:PreservedFileName (oryginalna nazwa sprzed pierwszej zmiany nazwy — standard Adobe, czyta ExifTool).
- EXIF: Rating i RatingPercent (Eksplorator Windows › Właściwości › Szczegóły › Ocena).
Istniejący pakiet XMP zostaje (np. „zdjęcia ruchome” telefonów): dopisujemy osobny opis rdf:Description,
usuwając wcześniej tylko nasze dwa pola. Obraz nie jest ponownie kompresowany; data pliku zostaje.
"""
import io
import os
import re
from pathlib import Path
from xml.sax.saxutils import quoteattr

from photo_note_write import XMP_HEADER, _segment, _segments

NS_XMP = "http://ns.adobe.com/xap/1.0/"
NS_MM = "http://ns.adobe.com/xap/1.0/mm/"
_OURS = re.compile(r'<rdf:Description rdf:about="" xmlns:gpsr="urn:gps-renamer"[^>]*/>')
_ATTR = re.compile(r'\s(?:xmp:Rating|xmpMM:PreservedFileName)="[^"]*"')
_ELEMENT = re.compile(r"<(xmp:Rating|xmpMM:PreservedFileName)>[^<]*</\1>")
EMPTY_PACKET = ('<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?><x:xmpmeta xmlns:x="adobe:ns:meta/">'
                '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"></rdf:RDF></x:xmpmeta>'
                '<?xpacket end="w"?>')


def _description(rating, original):
    attrs = ' xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmlns:xmpMM="http://ns.adobe.com/xap/1.0/mm/"'
    if rating is not None:
        attrs += f' xmp:Rating="{int(rating)}"'
    if original:
        attrs += f" xmpMM:PreservedFileName={quoteattr(original)}"
    return f'<rdf:Description rdf:about="" xmlns:gpsr="urn:gps-renamer"{attrs}/>'


def read_tags(path):
    """{"rating": int | None, "original": str} z XMP zdjęcia."""
    try:
        segments, _image = _segments(Path(path).read_bytes())
    except (OSError, ValueError):
        return {"rating": None, "original": ""}
    out = {"rating": None, "original": ""}
    for marker, payload in segments:
        if marker == 0xE1 and payload.startswith(XMP_HEADER):
            text = payload[len(XMP_HEADER):].decode("utf-8", "replace")
            rating = re.search(r'xmp:Rating(?:="|>)(-?\d+)', text)
            original = re.search(r'xmpMM:PreservedFileName(?:="([^"]*)"|>([^<]*)<)', text)
            if rating:
                out["rating"] = int(rating.group(1))
            if original:
                from xml.sax.saxutils import unescape
                out["original"] = unescape(original.group(1) or original.group(2) or "", {"&quot;": '"'})
    return out


class XmpSkipped(Exception):
    """Zdjęcie pominięte — zapis mógłby uszkodzić jego dane (plik bez zmian)."""


def _exif_rating(data, rating):
    try:
        import piexif
        exif = piexif.load(data)
    except Exception:
        return data
    zeroth = exif.setdefault("0th", {})
    if rating:
        zeroth[piexif.ImageIFD.Rating] = int(rating)
        zeroth[piexif.ImageIFD.RatingPercent] = {1: 1, 2: 25, 3: 50, 4: 75, 5: 99}.get(int(rating), 0)
    else:
        zeroth.pop(piexif.ImageIFD.Rating, None)
        zeroth.pop(piexif.ImageIFD.RatingPercent, None)
    try:
        dumped = piexif.dump(exif)
    except Exception as exc:  # nie usuwamy miniatury ani innych danych tylko po to, żeby zapisać gwiazdki
        raise XmpSkipped("nietypowe dane EXIF w zdjęciu") from exc
    out = io.BytesIO()
    piexif.insert(dumped, data, out)
    return out.getvalue()


def write_tags(path, rating=None, original=None):
    """Zapisuje ocenę (0 = bez oceny) i/lub oryginalną nazwę. Oryginalnej nazwy zapisanej wcześniej nie nadpisuje.
    Zwraca True, gdy plik się zmienił."""
    path = Path(path)
    if path.suffix.casefold() not in (".jpg", ".jpeg"):
        return False
    old = read_tags(path)
    if old["original"]:
        original = old["original"]  # pierwsza nazwa zostaje na zawsze
    if rating is None:
        rating = old["rating"]
    if old["rating"] == rating and old["original"] == (original or ""):
        return False
    data = path.read_bytes()
    if rating is not None and (rating or old["rating"]):
        data = _exif_rating(data, rating)
    segments, image = _segments(data)
    index = next((i for i, (m, p) in enumerate(segments) if m == 0xE1 and p.startswith(XMP_HEADER)), None)
    packet = segments[index][1][len(XMP_HEADER):].decode("utf-8", "replace") if index is not None else EMPTY_PACKET
    packet = _OURS.sub("", packet)
    packet = _ELEMENT.sub("", _ATTR.sub("", packet))
    description = _description(rating if rating else None, original)
    match = re.search(r"<rdf:RDF\b[^>]*>", packet)
    if match is None and index is not None:  # inny zapis (np. inny przedrostek) — nie ruszamy cudzych danych
        raise XmpSkipped("nietypowy zapis danych XMP w zdjęciu")
    if match is None:
        packet, match = EMPTY_PACKET, re.search(r"<rdf:RDF\b[^>]*>", EMPTY_PACKET)
    packet = packet[:match.end()] + description + packet[match.end():]
    payload = XMP_HEADER + packet.encode("utf-8")
    if len(payload) > 65533:
        raise XmpSkipped("dane w zdjęciu przekraczają 64 KB")  # jeden segment — nie ryzykujemy
    try:  # dopisujemy tekstowo (cudze dane zostają bajt w bajt), ale wynik musi być poprawnym XML
        import xml.etree.ElementTree as ET
        ET.fromstring(re.sub(r"<\?xpacket[^>]*\?>", "", packet).strip())
    except ET.ParseError as exc:
        raise XmpSkipped("nietypowy zapis danych XMP w zdjęciu") from exc
    if index is not None:
        segments[index] = (0xE1, payload)
    else:
        at = 0
        while at < len(segments) and 0xE0 <= segments[at][0] <= 0xE1:
            at += 1
        segments.insert(at, (0xE1, payload))
    result = b"\xff\xd8" + b"".join(_segment(m, p) for m, p in segments) + image
    stat = path.stat()
    import uuid
    temporary = path.with_name(f"{path.name}.gpsr_{uuid.uuid4().hex[:8]}.tmp")
    with open(temporary, "xb") as handle:  # „x” — nigdy nie nadpisuje istniejącego pliku
        handle.write(result)
    os.utime(temporary, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    os.replace(temporary, path)
    return True
