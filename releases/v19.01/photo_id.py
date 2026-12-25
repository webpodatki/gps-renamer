# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""18.1: stały identyfikator zdjęcia JPG — skrót początku danych obrazu (za nagłówkami).

Nie zmienia się po zmianie nazwy, przeniesieniu pliku ani po zapisaniu notatki w nagłówkach (EXIF, IPTC, XMP),
więc inne programy mogą odnaleźć zdjęcie, gdy ścieżka przestała być aktualna. Moduł bez Qt i bez bibliotek."""
import hashlib
import struct

SAMPLE = 256 * 1024  # wystarcza, by odróżnić zdjęcia z serii, a nie czyta całego pliku


def photo_id(path):
    """20 znaków szesnastkowych albo "" (plik nie jest JPG lub nie da się go odczytać)."""
    try:
        with open(path, "rb") as stream:
            if stream.read(2) != b"\xff\xd8":
                return ""
            while True:
                head = stream.read(2)
                if len(head) < 2 or head[0] != 0xFF:
                    return ""
                if head[1] == 0xFF:  # bajt wypełnienia przed znacznikiem
                    stream.seek(-1, 1)
                    continue
                size = stream.read(2)
                if len(size) < 2:
                    return ""
                length = struct.unpack(">H", size)[0]
                if head[1] == 0xDA:  # SOS — dalej dane obrazu
                    return hashlib.sha256(stream.read(length - 2 + SAMPLE)).hexdigest()[:20]
                stream.seek(length - 2, 1)
    except OSError:
        return ""
