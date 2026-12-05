# GPS Renamer

GPS Renamer to aplikacja Windows do analizy zdjęć JPG/JPEG na podstawie danych EXIF i współrzędnych GPS, przygotowywania propozycji nazw oraz zmiany nazw po zatwierdzeniu przez użytkownika.

## Wersja źródłowa

Najnowsze zachowane źródło: **v9.3.6** w katalogu [`releases/v9.3.6`](releases/v9.3.6). Autor projektu potwierdził uruchomienie i przetestowanie tej wersji w rzeczywistym środowisku Windows.

Wersje v9.0.0, v9.1.0 i v9.2.0 są zachowane jako osobne wersje archiwalne. Nie przypisujemy im statusu pełnego testowania praktycznego. [Historia wydań 9.x](docs/HISTORIA_WYDAN_9x.md) opisuje udokumentowane różnice i status testów.

Poprzednią wersją źródłową i kliencką jest v8.2.4. Jej kod i konfiguracja budowania pozostają w repozytorium; [wydanie Windows v8.2.4](https://github.com/webpodatki/gps-renamer/releases/tag/v8.2.4) zawiera gotowy program.

Format proponowanej nazwy w v8.2.4:

`Miejscowość - Ulica - NrBudynku - Aparat - RRRR-MM-DD - Nr-kolejny.jpg`

Wersja wykorzystuje producenta i model z EXIF (bez technicznego ID aparatu), zachowuje polskie znaki i rozszerzenie pliku, a numer kolejny jest przypisywany deterministycznie dla każdego prefiksu.

## Pobieranie

Po opublikowaniu wydania pobierz ZIP z sekcji [Releases](https://github.com/webpodatki/gps-renamer/releases), rozpakuj go i uruchom EXE. Python nie jest potrzebny do uruchomienia gotowego EXE.

## Code signing policy

- [Polityka podpisywania kodu](CODE_SIGNING_POLICY.md) opisuje zasady i planowany proces SignPath.
- **Planowane oznaczenie po przyjęciu projektu i uruchomieniu usługi:** “Free code signing provided by SignPath.io, certificate by SignPath Foundation”. Obecnie podpisywanie nie jest aktywne, a wydanie v9.3.6 pozostaje niepodpisane.
- **Authors:** [webpodatki](https://github.com/webpodatki).
- **Reviewers:** [webpodatki](https://github.com/webpodatki) — przegląd zmian od osób spoza grona committerów.
- **Approvers:** [webpodatki](https://github.com/webpodatki) — ręczna akceptacja każdego żądania podpisania.

## Prywatność

[Polityka prywatności](PRIVACY.md) opisuje lokalne przetwarzanie metadanych oraz wysyłanie współrzędnych GPS do usług Nominatim i Overpass. Wyszukiwanie adresów wymaga uruchomienia analizy przez użytkownika.

## Bezpieczeństwo

- Wykonaj kopię folderu zdjęć przed zmianą nazw.
- Sprawdź propozycje, walidację i kolizje; nazwy są zmieniane dopiero po świadomym zatwierdzeniu.
- Program nie modyfikuje zawartości ani metadanych zdjęć.
- Pliki pobieraj wyłącznie z oficjalnych wydań tego repozytorium.
- EXE nie jest podpisane cyfrowo; Windows SmartScreen może wyświetlić ostrzeżenie.

## Wersje i testy

- Źródła i instrukcje dla v9.0.0, v9.1.0, v9.2.0 i v9.3.6 znajdują się w [`releases/`](releases/); sumy źródeł zawiera [MANIFEST.json](MANIFEST.json).
- Dodatkowe materiały pakietu v9.3.6: [README pakietu](docs/README_PAKIETU_v9_3_6.md) i [instrukcja archiwizacji](docs/PROMPT_DLA_AI_GITHUB_v9_3_6.md).
- Szczegóły zmian v8.2.4: [CHANGELOG.md](CHANGELOG.md).
- Raport budowania i testów: [BUILD_REPORT.md](BUILD_REPORT.md).
- Testy regresyjne: `python -m unittest discover -s tests -v`.


## Licencja

GPS Renamer jest udostępniany na warunkach **GNU GPL-3.0**. Pełny tekst licencji znajduje się w pliku [LICENSE](LICENSE). Zasady GPLv3 mają zastosowanie do dalszego przekazywania programu i jego wersji zmodyfikowanych. Przed wykorzystaniem lub redystrybucją sprawdź również licencje zależności i dołączonych zasobów.
