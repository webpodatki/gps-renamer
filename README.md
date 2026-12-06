# GPS Renamer

GPS Renamer to aplikacja Windows do analizy zdjęć JPG/JPEG na podstawie danych EXIF i współrzędnych GPS, przygotowywania propozycji nazw oraz zmiany nazw po zatwierdzeniu przez użytkownika.

## Wersja źródłowa

Najnowsze wydanie źródłowe to **v11.0**. [Kod źródłowy, Pomoc i instrukcja budowania](releases/v11.0/README.md).

Wcześniejsza wersja źródłowa: **v9.3.6** w katalogu [`releases/v9.3.6`](releases/v9.3.6). Autor projektu potwierdził uruchomienie i przetestowanie tej wersji w rzeczywistym środowisku Windows.

Wersje v9.0.0, v9.1.0 i v9.2.0 są zachowane jako osobne wersje archiwalne. Nie przypisujemy im statusu pełnego testowania praktycznego. [Historia wydań 9.x](docs/HISTORIA_WYDAN_9x.md) opisuje udokumentowane różnice i status testów.

Poprzednią wersją źródłową i kliencką jest v8.2.4. Jej kod i konfiguracja budowania pozostają w repozytorium; [wydanie Windows v8.2.4](https://github.com/webpodatki/gps-renamer/releases/tag/v8.2.4) zawiera gotowy program.

Format proponowanej nazwy w v8.2.4:

`Miejscowość - Ulica - NrBudynku - Aparat - RRRR-MM-DD - Nr-kolejny.jpg`

Wersja wykorzystuje producenta i model z EXIF (bez technicznego ID aparatu), zachowuje polskie znaki i rozszerzenie pliku, a numer kolejny jest przypisywany deterministycznie dla każdego prefiksu.

## Pobieranie

Instalator Windows x64 i plik z sumami SHA-256 są dostępne w [wydaniu GPS Renamera 11.0](https://github.com/webpodatki/gps-renamer/releases/tag/v11.0). Do uruchomienia gotowego programu nie trzeba instalować Pythona.

Źródła wersji 11.0 znajdują się w [`releases/v11.0`](releases/v11.0). Archiwalne wydania z gotowym EXE są dostępne w sekcji [Releases](https://github.com/webpodatki/gps-renamer/releases).

## Bezpieczeństwo

- Wykonaj kopię folderu zdjęć przed zmianą nazw.
- Sprawdź propozycje, walidację i kolizje; nazwy są zmieniane dopiero po świadomym zatwierdzeniu.
- Program nie modyfikuje zawartości ani metadanych zdjęć.
- Pliki pobieraj wyłącznie z oficjalnych wydań tego repozytorium.
- EXE nie jest podpisane cyfrowo; Windows SmartScreen może wyświetlić ostrzeżenie.

## Wersje i testy

- Źródła i instrukcje dla v9.0.0, v9.1.0, v9.2.0 i v9.3.6 znajdują się w [`releases/`](releases/); sumy źródeł zawiera [MANIFEST.json](MANIFEST.json).
- Dodatkowe materiały pakietu v9.3.6: [README pakietu](docs/README_PAKIETU_v9_3_6.md) i [instrukcja archiwizacji](docs/PROMPT_DLA_AI_GITHUB_v9_3_6.md).
- Budowanie EXE v9.3.6 i użycie ikony F2: [instrukcja budowania](docs/BUILD_GPS_Renamer_v9.3.6.md).
- Szczegóły zmian v8.2.4: [CHANGELOG.md](CHANGELOG.md).
- Raport budowania i testów: [BUILD_REPORT.md](BUILD_REPORT.md).
- Testy regresyjne: `python -m unittest discover -s tests -v`.
