# GPS Renamer

GPS Renamer to aplikacja Windows do analizy zdjęć JPG/JPEG na podstawie danych EXIF i współrzędnych GPS, przygotowywania propozycji nazw oraz zmiany nazw po zatwierdzeniu przez użytkownika.

## Wersja źródłowa

Aktualizowana wersja: **v8.2.4**. Kod źródłowy, ikonę, testy i konfigurację budowania znajdziesz w tym repozytorium.

Format proponowanej nazwy w v8.2.4:

`Miejscowość - Ulica - NrBudynku - Aparat - RRRR-MM-DD - Nr-kolejny.jpg`

Wersja wykorzystuje producenta i model z EXIF (bez technicznego ID aparatu), zachowuje polskie znaki i rozszerzenie pliku, a numer kolejny jest przypisywany deterministycznie dla każdego prefiksu.

## Pobieranie

Po opublikowaniu wydania pobierz ZIP z sekcji [Releases](https://github.com/webpodatki/gps-renamer/releases), rozpakuj go i uruchom EXE. Python nie jest potrzebny do uruchomienia gotowego EXE.

## Bezpieczeństwo

- Wykonaj kopię folderu zdjęć przed zmianą nazw.
- Sprawdź propozycje, walidację i kolizje; nazwy są zmieniane dopiero po świadomym zatwierdzeniu.
- Program nie modyfikuje zawartości ani metadanych zdjęć.
- Pliki pobieraj wyłącznie z oficjalnych wydań tego repozytorium.
- EXE nie jest podpisane cyfrowo; Windows SmartScreen może wyświetlić ostrzeżenie.

## Wersje i testy

- [GPS Renamer v8.2.3 – wydanie Windows](https://github.com/webpodatki/gps-renamer/releases/tag/v8.2.3) jest poprzednim wydaniem.
- Szczegóły zmian v8.2.4: [CHANGELOG.md](CHANGELOG.md).
- Raport budowania i testów: [BUILD_REPORT.md](BUILD_REPORT.md).
- Testy regresyjne: `python -m unittest discover -s tests -v`.
- Wydanie v8.2.4 zostanie opublikowane po weryfikacji i zgodzie właściciela.
