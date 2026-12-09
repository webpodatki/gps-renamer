# GPS Renamer

GPS Renamer to aplikacja Windows do analizy zdjęć JPG/JPEG na podstawie danych EXIF i współrzędnych GPS, przygotowywania propozycji nazw oraz zmiany nazw po zatwierdzeniu przez użytkownika.

## Wersja źródłowa

Najnowsze wydanie to **v12.1**: [kod źródłowy, Pomoc i instrukcja budowania](releases/v12.1/README.md) · [przegląd funkcji](releases/v12.1/docs/FUNKCJE.md) · [zmiany w wersji 12](releases/v12.1/docs/ZMIANY_12.md).

Najważniejsze w wersji 12: kierunek zdjęcia z kompasu i mapa kierunków, lista obiektów z Excela/CSV z kontrolą kompletności, zdjęcia z wnętrz (wykrywanie zamrożonego GPS, podpowiedzi z sąsiednich zdjęć i z trasy GPX), mapa trasy z budynkami pominiętymi przy obchodzie, statystyki aparatów, sortowanie według czasu, obsługa z klawiatury i jedna instalacja „GPS Renamer” aktualizowana przez kolejne wersje.

Poprzednie wydanie źródłowe: **v11.0** w katalogu [`releases/v11.0`](releases/v11.0/README.md).

Wcześniejsza wersja źródłowa: **v9.3.6** w katalogu [`releases/v9.3.6`](releases/v9.3.6). Autor projektu potwierdził uruchomienie i przetestowanie tej wersji w rzeczywistym środowisku Windows.

Wersje v9.0.0, v9.1.0 i v9.2.0 są zachowane jako osobne wersje archiwalne. Nie przypisujemy im statusu pełnego testowania praktycznego. [Historia wydań 9.x](docs/HISTORIA_WYDAN_9x.md) opisuje udokumentowane różnice i status testów.

Poprzednią wersją źródłową i kliencką jest v8.2.4. Jej kod i konfiguracja budowania pozostają w repozytorium; [wydanie Windows v8.2.4](https://github.com/webpodatki/gps-renamer/releases/tag/v8.2.4) zawiera gotowy program.

Format proponowanej nazwy w v8.2.4:

`Miejscowość - Ulica - NrBudynku - Aparat - RRRR-MM-DD - Nr-kolejny.jpg`

Wersja wykorzystuje producenta i model z EXIF (bez technicznego ID aparatu), zachowuje polskie znaki i rozszerzenie pliku, a numer kolejny jest przypisywany deterministycznie dla każdego prefiksu.

## Pobieranie

Instalator Windows x64 (`GPS_Renamer_12.1_Setup.exe`) jest dostępny w [wydaniu GPS Renamera 12.1](https://github.com/webpodatki/gps-renamer/releases/tag/v12.1). Do uruchomienia gotowego programu nie trzeba instalować Pythona. Program instaluje się w jednym folderze „GPS Renamer”; starsze instalacje „GPS Renamer 11.0” odinstaluj raz ręcznie.

Źródła wersji 12.4 (przygotowanej do wydania) znajdują się w [`releases/v12.4`](releases/v12.4), wersji 12.3 w [`releases/v12.3`](releases/v12.3), wersji 12.1 w [`releases/v12.1`](releases/v12.1), a wersji 11.0 w [`releases/v11.0`](releases/v11.0). Archiwalne wydania z gotowym EXE są dostępne w sekcji [Releases](https://github.com/webpodatki/gps-renamer/releases).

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

## Autorzy

- **Rafał Kotyła** — kierownik projektu: pomysł, wymagania, testy w terenie i decyzje o kierunku rozwoju.
- **Programiści — sztuczna inteligencja:**
  - **ChatGPT (OpenAI)** napisał pierwsze wersje programu; obecnie kompiluje program i instalator dla Windows.
  - **Claude (Anthropic)** — od wersji 12 główny programista: istotny rozwój programu.

## Licencja

Od wersji 12 kod programu jest udostępniony na licencji [GNU General Public License v3](LICENSE) lub (według wyboru) dowolnej późniejszej wersji. Wydania do 11.0 włącznie (katalogi `releases/v8…v11.0` i pliki w głównym katalogu z tamtych wersji) pozostają na licencji MIT, zgodnie z plikami LICENSE w ich katalogach. Dane i biblioteki podlegają własnym licencjom — zobacz [źródła i zależności](releases/v12.1/docs/ZRODLA_I_ZALEZNOSCI.md).

Copyright © 2026 Rafał Kotyła
