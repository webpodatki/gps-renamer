# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""17.0: dwa tryby programu — jedna tabela, jedna funkcja przełączania.

- „Wycieczki” (domyślny dla nowej instalacji): lista wycieczek, zdjęcia na trasie, ulubione,
  nazwy „Data - Miejscowość - Miejsce - 001”. Proste słowa, bez list obiektów, fid, EPSG.
- „Teren” (zawodowy, wszystko jak w 16.1): zdjęcia → adresy PRG, lista budynków, Excel, QGIS.
Aktualizacja z 16.x (są już ustawienia) zostaje w trybie Teren. Tryb zmienia tylko to, co widać:
ustawienia nazwy w trybie Teren (szablon użytkownika) nie są ruszane."""

MODES = {
    "trips": {"title": "Wycieczki", "accent": "#2f7a5a", "soft": "#eef7f2",
              "subtitle": "zdjęcia, trasy i wspomnienia z wycieczek",
              "hint": "Twoje zdjęcia, trasy i notatki zostają na Twoim dysku.",
              "example": "2026-08-14 - Wetlina - Połonina Wetlińska - 001.jpg"},
    "terrain": {"title": "Teren", "accent": "#1f4f82", "soft": "#e6eef6",
                "subtitle": "zdjęcia, adresy, lista obiektów, QGIS",
                "hint": "Inwentaryzacja w terenie: adresy PRG, lista budynków, Excel, QGIS.",
                "example": "Gdańsk - Ogarna - 128 - 2026-11-26 - 10-15 - 001.jpg"},
}
DEFAULT_NEW = "trips"
DEFAULT_UPGRADE = "terrain"


def initial_mode(settings):
    """Tryb przy starcie: zapisany; gdy go brak — nowa instalacja (puste ustawienia) = Wycieczki,
    aktualizacja z 16.x (są ustawienia) = Teren."""
    settings = settings if isinstance(settings, dict) else {}
    mode = settings.get("app_mode")
    if mode in MODES:
        return mode
    return DEFAULT_UPGRADE if settings else DEFAULT_NEW


def switch(settings, mode):
    """Nowe ustawienia po przełączeniu (kopia; tylko klucz app_mode)."""
    if mode not in MODES:
        raise ValueError(mode)
    return {**(settings or {}), "app_mode": mode}
