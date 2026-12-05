# GPS Renamer v9.0.0 — testy w PyCharm

## Uruchomienie
1. Otwórz projekt w PyCharm.
2. Użyj interpretera Python 3.10 lub nowszego.
3. W terminalu projektu wykonaj: `pip install -r requirements_GPS_Renamer_v9_0_0.txt`
4. Uruchom `GPS_Renamer_v9_0_0.py`.

## Zmiany v9.0.0
- Nazwa aparatu w propozycji pochodzi z EXIF Make/Model, np. `OnePlus 12`, zamiast identyfikatora `APARAT01`.
- Domyślna kolejność: `Miejscowość - Ulica - NrBudynku - Aparat - RRRR-MM-DD - Nr-kolejny.jpg`.
- Alternatywna kolejność: `RRRR-MM-DD - Miejscowość - Ulica - NrBudynku - Aparat - Nr-kolejny.jpg`.
- Gdy nie ma wiarygodnej ulicy i numeru budynku, stosowany jest człon `BN`.
- Dodano wybór promienia 20/50/100/200 m nad paskiem postępu.
- Wybrany promień jest stosowany do wyników Nominatim i zapytań Overpass; stare wpisy cache bez informacji o odległości nie są uznawane za potwierdzone w wybranym promieniu.
- Zachowano dotychczasowe mechanizmy podglądu, zatwierdzania, dziennika i cofania.

## Zalecany test
Najpierw skopiuj kilka zdjęć do osobnego folderu testowego. Sprawdź:
- zdjęcie OnePlus 12: czy nazwa aparatu to `OnePlus 12`;
- oba przyciski kolejności nazw;
- promienie 20, 50, 100 i 200 m;
- zdjęcie z adresem i zdjęcie z miejscowością bez ulicy/numeru (BN);
- zdjęcie bez GPS — nie powinno być automatycznie przemianowane;
- podgląd, kolizje, zmianę nazw i cofnięcie transakcji.

Program był testowany i działał w poprzedniej wersji. Ta wersja zawiera nowe zmiany i wymaga sprawdzenia przez użytkownika w jego środowisku PyCharm przed przygotowaniem wydania EXE.
