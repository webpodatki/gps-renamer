# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""16.0: notatka zapisana w pliku JPG — bez ponownej kompresji obrazu (zmieniają się tylko nagłówki).

- EXIF: ImageDescription (opis; IrfanView, wiele programów), XPComment (Eksplorator Windows › Komentarze),
  XPKeywords (Tagi = rodzaj notatki). GPS i dane aparatu zostają.
- IPTC (APP13): 2:120 Caption/Abstract (opis) i 2:25 Keywords (rodzaj) — inne pola IPTC i bloki Photoshopa zostają.
- Komentarz JPG (COM) — IrfanView „Comment”.
- XMP: dc:description i dc:subject — TYLKO gdy plik nie ma jeszcze XMP (np. „zdjęcia ruchome” telefonów mają
  w XMP dane, których nie wolno zepsuć).
Plik zapisywany atomowo (plik tymczasowy i podmiana); daty pliku zostają jak były.
"""
import os
import struct
from pathlib import Path

PS_HEADER = b"Photoshop 3.0\x00"
XMP_HEADER = b"http://ns.adobe.com/xap/1.0/\x00"
MARK = "GPS Renamer"


def note_line(text, kind=""):
    text = " ".join(str(text or "").split())
    return f"{kind}: {text}" if kind and text else text


def _segments(data):
    """[(marker, payload)] aż do SOS; reszta pliku (od SOS) osobno."""
    if data[:2] != b"\xff\xd8":
        raise ValueError("To nie jest plik JPEG.")
    pos, out = 2, []
    while pos < len(data):
        if data[pos] != 0xFF:
            raise ValueError("Uszkodzony nagłówek JPEG.")
        marker = data[pos + 1]
        if marker == 0xDA:  # SOS — dalej obraz
            return out, data[pos:]
        length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        out.append((marker, data[pos + 4:pos + 2 + length]))
        pos += 2 + length
    raise ValueError("Brak danych obrazu w pliku JPEG.")


def _segment(marker, payload):
    if len(payload) + 2 > 0xFFFF:
        raise ValueError("Za długi opis do nagłówka JPEG.")
    return b"\xff" + bytes([marker]) + struct.pack(">H", len(payload) + 2) + payload


def _iptc_records(block):
    """Zestawy danych IPTC (rekord, pole, wartość)."""
    out, pos = [], 0
    while pos + 5 <= len(block) and block[pos] == 0x1C:
        record, field = block[pos + 1], block[pos + 2]
        size = struct.unpack(">H", block[pos + 3:pos + 5])[0]
        out.append((record, field, block[pos + 5:pos + 5 + size]))
        pos += 5 + size
    return out


def _iptc_block(old, caption, keywords):
    keep = [(r, f, v) for r, f, v in _iptc_records(old) if not (r == 2 and f in (0, 25, 90, 120))]
    new = [(1, 90, b"\x1b%G")]  # zestaw znaków: UTF-8
    new = [(r, f, v) for r, f, v in keep if r == 1 and f != 90] + new
    new += [(2, 0, b"\x00\x04")]
    if caption:
        new.append((2, 120, caption.encode("utf-8")[:2000]))
    new += [(2, 25, word.encode("utf-8")[:64]) for word in keywords]
    new += [(r, f, v) for r, f, v in keep if r != 1]
    return b"".join(b"\x1c" + bytes([r, f]) + struct.pack(">H", len(v)) + v for r, f, v in new)


def _irb_blocks(payload):
    """Bloki Photoshop IRB: [(id, nazwa, dane)]."""
    out, pos = [], len(PS_HEADER)
    while pos + 12 <= len(payload) and payload[pos:pos + 4] == b"8BIM":
        ident = struct.unpack(">H", payload[pos + 4:pos + 6])[0]
        name_len = payload[pos + 6]
        name_size = name_len + 1 + ((name_len + 1) % 2)
        name = payload[pos + 6:pos + 6 + name_size]
        size_at = pos + 6 + name_size
        size = struct.unpack(">I", payload[size_at:size_at + 4])[0]
        out.append((ident, name, payload[size_at + 4:size_at + 4 + size]))
        pos = size_at + 4 + size + (size % 2)
    return out


def _app13(old_payload, caption, keywords):
    blocks = _irb_blocks(old_payload) if old_payload else []
    iptc_old = next((data for ident, _n, data in blocks if ident == 0x0404), b"")
    blocks = [b for b in blocks if b[0] != 0x0404] + [(0x0404, b"\x00\x00", _iptc_block(iptc_old, caption, keywords))]
    body = b""
    for ident, name, data in blocks:
        body += b"8BIM" + struct.pack(">H", ident) + name + struct.pack(">I", len(data)) + data
        if len(data) % 2:
            body += b"\x00"
    return PS_HEADER + body


def _xmp(caption, keywords):
    from xml.sax.saxutils import escape
    subject = "".join(f"<rdf:li>{escape(k)}</rdf:li>" for k in keywords)
    packet = ('<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>'
              '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
              '<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">'
              f'<dc:description><rdf:Alt><rdf:li xml:lang="x-default">{escape(caption)}</rdf:li></rdf:Alt>'
              '</dc:description>' + (f"<dc:subject><rdf:Bag>{subject}</rdf:Bag></dc:subject>" if subject else "")
              + '</rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end="w"?>')
    return XMP_HEADER + packet.encode("utf-8")


def _exif(data, caption, keywords):
    """Plik z nowym EXIF (piexif — bezstratnie). Uszkodzony EXIF: plik bez zmian w EXIF."""
    import io

    import piexif
    try:
        exif = piexif.load(data)
    except Exception:
        return data
    zeroth = exif.setdefault("0th", {})
    zeroth[piexif.ImageIFD.ImageDescription] = caption.encode("utf-8")
    zeroth[piexif.ImageIFD.XPComment] = tuple((caption + "\x00").encode("utf-16-le"))
    if keywords:
        zeroth[piexif.ImageIFD.XPKeywords] = tuple((";".join(keywords) + "\x00").encode("utf-16-le"))
    try:
        dumped = piexif.dump(exif)
    except Exception:  # nietypowe pola aparatu — bez „thumbnail” zwykle się udaje
        exif.pop("thumbnail", None)
        exif.pop("1st", None)
        try:
            dumped = piexif.dump(exif)
        except Exception:
            return data
    out = io.BytesIO()
    piexif.insert(dumped, data, out)
    return out.getvalue()


def write_note(path, text, kind=""):
    """Zapisuje notatkę w pliku JPG. Pusty tekst — usuwa opis zapisany wcześniej. Zwraca listę zapisanych miejsc."""
    path = Path(path)
    caption = note_line(text, kind)
    keywords = [kind] if kind and caption else []
    data = path.read_bytes()
    data = _exif(data, caption, keywords)
    segments, image = _segments(data)
    has_xmp = any(m == 0xE1 and p.startswith(XMP_HEADER) for m, p in segments)
    ours_xmp = any(m == 0xE1 and p.startswith(XMP_HEADER) and MARK.encode() in p for m, p in segments)
    old_ps = next((p for m, p in segments if m == 0xED and p.startswith(PS_HEADER)), b"")
    kept = [(m, p) for m, p in segments if not (m == 0xED and p.startswith(PS_HEADER)) and m != 0xFE
            and not (ours_xmp and m == 0xE1 and p.startswith(XMP_HEADER))]
    # nowe segmenty za APP0/APP1 (JFIF, EXIF), przed tablicami obrazu
    at = 0
    while at < len(kept) and 0xE0 <= kept[at][0] <= 0xEF:
        at += 1
    extra = [(0xED, _app13(old_ps, caption, keywords))]
    places = ["EXIF", "IPTC"]
    if caption:
        extra.append((0xFE, f"{caption} ({MARK})".encode("utf-8")))
        places.append("komentarz JPG")
        if not has_xmp or ours_xmp:
            extra.insert(0, (0xE1, _xmp(caption, keywords).replace(b"<x:xmpmeta",
                                                                  f"<!-- {MARK} --><x:xmpmeta".encode(), 1)))
            places.append("XMP")
    result = b"\xff\xd8" + b"".join(_segment(m, p) for m, p in kept[:at] + extra + kept[at:]) + image
    stat = path.stat()
    temporary = path.with_name(path.name + ".gpsr.tmp")
    temporary.write_bytes(result)
    os.utime(temporary, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    os.replace(temporary, path)
    return places


def read_note(path):
    """{"exif", "iptc", "keywords", "comment", "xmp"} — do sprawdzenia (testy, panel Informacje)."""
    import piexif
    data = Path(path).read_bytes()
    out = {}
    try:
        exif = piexif.load(data)
        out["exif"] = exif["0th"].get(piexif.ImageIFD.ImageDescription, b"").decode("utf-8", "replace")
        comment = bytes(exif["0th"].get(piexif.ImageIFD.XPComment, ()))
        out["xp_comment"] = comment.decode("utf-16-le", "replace").rstrip("\x00")
    except Exception:
        pass
    segments, _ = _segments(data)
    for marker, payload in segments:
        if marker == 0xED and payload.startswith(PS_HEADER):
            for ident, _n, block in _irb_blocks(payload):
                if ident == 0x0404:
                    for r, f, v in _iptc_records(block):
                        if (r, f) == (2, 120):
                            out["iptc"] = v.decode("utf-8", "replace")
                        elif (r, f) == (2, 25):
                            out.setdefault("keywords", []).append(v.decode("utf-8", "replace"))
        elif marker == 0xFE:
            out["comment"] = payload.decode("utf-8", "replace")
        elif marker == 0xE1 and payload.startswith(XMP_HEADER):
            out["xmp"] = payload[len(XMP_HEADER):].decode("utf-8", "replace")
    return out
