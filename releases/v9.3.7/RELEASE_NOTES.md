# GPS Renamer v9.3.7 — kandydat rozwojowy

**Status:** nieopublikowany, niepodpisany kandydat do testów. Nie zastępuje stabilnego wydania v9.3.6.

## Zmiana
- Geokodowanie online jest domyślnie wyłączone.
- Włączenie wymaga świadomego zaznaczenia opcji i potwierdzenia komunikatu o przekazywaniu współrzędnych GPS do Nominatim i Overpass.
- Przy wyłączonej opcji program korzysta wyłącznie z lokalnego cache.
- Lokalizacje bez wpisu w cache pozostają bez ustalonego adresu; program nie próbuje ich wyszukiwać w internecie.
- Zdjęcia nie są wysyłane do usług geokodujących.

## Budowanie kandydata
Dla commita 1691fc80c9fe61a46aa62fd08640615a9c71ce9d GitHub Actions pomyślnie zbudował EXE na Windows Server 2025, Python 3.14.10 i PyInstaller 6.22.3.
- Artefakt testowy: GPS_Renamer_v9.3.7-unsigned-test (ważny do 2026-12-19).
- SHA-256 EXE: 7b98b9d5d67dcd61fdf1f7c6d03c5b7affb360139a7e1a78408d3075870ae10e.
- SHA-256 ZIP artefaktu: e18093c3867de2cbdfe57c7be38b2b399e0e57e9787b34a372db1cf6f19dec7f.

To artefakt CI do testów, nie publiczny release i niepodpisany plik do dystrybucji.

## Zachowanie stabilnego wydania
Kod i pliki wydania v9.3.6 nie są zmieniane. Zmiana jest przygotowana jako osobny plik releases/v9.3.7/GPS_Renamer_v9_3_7.py na oddzielnej gałęzi.

## Ograniczenia
Kompilacja składniowa, istniejący zestaw testów jednostkowych (11/11) i budowanie EXE w CI przeszły. Przegląd statyczny potwierdza, że ścieżki Nominatim i Overpass w workerze są osłonięte flagą zgody. Nie wykonano jednak uruchomienia GUI, monitoringu rzeczywistego ruchu sieciowego ani pełnych testów funkcjonalnych na Windows 10/11. Nie należy traktować kandydata jako gotowego wydania produkcyjnego ani jako potwierdzenia pełnej zgodności z wymaganiami SignPath.
