# GPS Renamer

**Zdjęcia z miejscem i datą w nazwie, a wycieczki od planu do pamiątki.** Darmowy program na Windows (64-bit), po polsku.

GPS Renamer czyta z pliku JPG datę, pozycję GPS i kierunek zdjęcia, proponuje adres albo nazwę miejsca i po Twoim zatwierdzeniu zmienia nazwę pliku. Obraz zdjęcia i zapisana w nim pozycja GPS zostają bez zmian.

**[⬇ Pobierz najnowszą wersję](https://github.com/webpodatki/gps-renamer/releases/latest)** · [Strona programu](https://gps-renamer.kotel.net.pl) · [Pomoc](releases/v19.01/docs/POMOC.md) · [Wszystkie funkcje](releases/v19.01/docs/FUNKCJE.md)

## Nowe w 19.01: aktualizacje
- Gdy jest nowa wersja programu, okno pokazuje opis zmian i przycisk **Pobierz i zainstaluj**.
- Okno **Adresy w Polsce** pokazuje, z kiedy są dane województw, i odświeża je po kliknięciu.

## Nowe w 19.0: zdjęcia z zagranicy
- Adresy i nazwy miejsc w 43 krajach i terytoriach Europy: ulica z numerem domu, a gdzie numerów nie ma, najbliższa ulica, jezioro, szczyt albo park.
- Dane okolicy pobierają się same i zostają na dysku. Przed wyjazdem można pobrać cały kraj.
- Pisownia miejscowości do wyboru: miejscowa, polska albo obie.
- Planer pyta na początku o rodzaj podróży. Nowe rodzaje: cross / gravel i samochód.
- Własny skrót i prom w środku trasy, gdy serwis tras nie zna przejścia i prowadzi dookoła.

Pełny opis: [zmiany w wersji 19](releases/v19.01/docs/ZMIANY_19.md).

## Na wycieczki
- Planowanie trasy po drogach i szlakach, z profilem wysokości, pogodą i wiatrem, godziną powrotu i ciekawymi miejscami po drodze.
- GPX na zegarek, PDF i link do trasy w Mapy.com.
- Trasy ze Stravy (archiwum ZIP), Garmina, Polara i Intervals.icu oraz z plików GPX, FIT i TCX.
- Zdjęcia ustawione na trasie, nazwy z miejscem i porównanie planu z przejściem.
- Zdjęcia z aparatu bez GPS (np. lustrzanki) dopasowane po godzinie do trasy z telefonu albo zegarka.

## W pracy
- Adres budynku, działka ewidencyjna albo oddział leśny w nazwie zdjęcia.
- Lista obiektów z Excela z kontrolą, co ma już zdjęcie, a czego brakuje.
- Notatki na zdjęciach, zdjęcia z wnętrz budynków, mapa kierunków zdjęć.
- Raport PDF, Excel i projekt QGIS z podkładami Geoportalu.

## Instalacja
1. Pobierz `GPS_Renamer_19.01_Setup.exe` z [najnowszego wydania](https://github.com/webpodatki/gps-renamer/releases/latest). Wersja bez instalacji to plik `portable.zip`.
2. Uruchom instalator. Zaktualizuje poprzednią wersję i zachowa ustawienia.
3. Program nie jest podpisany cyfrowo, więc Windows SmartScreen może wyświetlić ostrzeżenie. Pobieraj pliki tylko z tego repozytorium i porównaj je z `SHA256SUMS.txt`.

Przed pierwszą zmianą nazw zrób kopię folderu ze zdjęciami.

## Prywatność
Zdjęcia zostają na Twoim komputerze i nigdzie nie są wysyłane. Program pobiera z internetu dane adresowe i mapy, a usługi, które dostają współrzędne, opisuje [Pomoc](releases/v19.01/docs/POMOC.md).

## Kod źródłowy
Źródła najnowszej wersji są w [`releases/v19.01`](releases/v19.01/README.md), razem z [instrukcją budowania](releases/v19.01/docs/BUDOWANIE.md). Starsze wersje są w katalogu [`releases`](releases), a historia wydań 9.x w [osobnym dokumencie](docs/HISTORIA_WYDAN_9x.md).

## Autorzy
- **Rafał Kotyła**: autor i kierownik projektu. Pomysł, wymagania, testy w terenie i decyzje o kierunku rozwoju.
- **Claude (Anthropic)**: od wersji 12 główny programista.
- **ChatGPT (OpenAI)**: pierwsze wersje programu, kompilacje i konsultacje.
- **Gemini (Google)**: konsultacje.

**Prośba autora:** jeśli rozwijasz ten program albo bierzesz z niego fragmenty, napisz o tym krótko przez [stronę programu](https://gps-renamer.kotel.net.pl) albo w zgłoszeniu (issue). To nie jest warunek licencji, tylko prośba.

## Licencja
Od wersji 12 kod jest udostępniony na licencji [GNU GPL v3](LICENSE) lub dowolnej późniejszej. Wydania do 11.0 włącznie (katalogi `releases/v8…v11.0` i pliki w głównym katalogu z tamtych wersji) pozostają na licencji MIT, zgodnie z plikami LICENSE w ich katalogach. Dane i biblioteki mają własne licencje: zobacz [źródła i zależności](releases/v19.01/docs/ZRODLA_I_ZALEZNOSCI.md).

Copyright © 2026 Rafał Kotyła
