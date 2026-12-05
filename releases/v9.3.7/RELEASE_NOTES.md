# GPS Renamer v9.3.7 — kandydat rozwojowy

**Status:** nieopublikowany kandydat do testów. Nie zastępuje stabilnego wydania v9.3.6 i nie jest jeszcze podpisany.

## Zmiana

- Geokodowanie online jest domyślnie wyłączone.
- Włączenie wymaga zaznaczenia opcji i potwierdzenia komunikatu o przekazywaniu współrzędnych GPS do Nominatim i Overpass.
- Przy wyłączonej opcji program korzysta wyłącznie z lokalnego cache.
- Lokalizacje bez wpisu w cache pozostają bez ustalonego adresu; program nie próbuje ich wyszukiwać w internecie.
- Zdjęcia nie są wysyłane do usług geokodujących.

## Zachowanie stabilnego wydania

Kod i pliki wydania v9.3.6 nie są zmieniane. Zmiana jest przygotowana jako osobny plik `releases/v9.3.7/GPS_Renamer_v9_3_7.py` na oddzielnej gałęzi.

## Ograniczenia

To kandydat do testów. Nie potwierdzono jeszcze działania GUI, pełnego braku ruchu sieciowego w trybie offline ani poprawności EXE zbudowanego z tego źródła. Nie należy go traktować jako gotowego wydania produkcyjnego.
