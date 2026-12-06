# GPS Renamer 11.0

GPS Renamer to aplikacja Windows, która odczytuje EXIF zdjęć JPG/JPEG, proponuje adresy według współrzędnych GPS i zmienia nazwy plików po zatwierdzeniu przez użytkownika.

## Instalacja

Wydanie 11.0 udostępnia kod źródłowy. Instrukcja uruchomienia z kodu i zbudowania instalatora Windows x64 znajduje się w [docs/BUDOWANIE.md](docs/BUDOWANIE.md).

## Obsługa

Przycisk **Pomoc** i klawisz **F1** otwierają [instrukcję obsługi](docs/POMOC.md), dostępną także bez internetu.

1. Wskaż folder zdjęć JPG/JPEG i rozpocznij analizę. Przed zmianą nazw wykonaj kopię folderu.
2. W obszarze roboczym kliknij **Wybierz najbliższe adresy**, sprawdź propozycje i kliknij **Zatwierdź wszystkie wybory**. Do ręcznego przypisania adresu partii użyj Shift i zaznacz odpowiedni zakres. Przycisk **Wykonaj** znajduje się za pionową kreską.
3. Po potwierdzeniu **Wykonaj** program zmienia nazwy plików bez edycji zdjęć ani ich EXIF.
4. Przycisk **Cofnij zmianę** może najpierw cofnąć decyzję adresową. Przy cofnięciu zmiany nazw przywraca poprzednie nazwy z ostatniej transakcji po potwierdzeniu. Zachowaj plik `GPS_Renamer_dziennik_zmian.json` w folderze zdjęć. W razie kolizji lub ręcznego przeniesienia zdjęć sprawdź komunikaty o plikach, których program nie mógł przywrócić.

Folder `GPS_Renamer_Dane` zawiera dane robocze, m.in. wyniki i pamięć podręczną. Raport XLSX oraz dziennik mogą ujawniać nazwy zdjęć, lokalizacje i adresy. Aplikacja zapamiętuje ostatni folder w `%APPDATA%\GPS_Renamer\settings.json`.

## PRG i połączenia sieciowe

- Do analizy offline aplikacja używa dostępnych baz PRG. Wspólne bazy `prg-<TERYT>.sqlite` trafiają do `%ProgramData%\GPS Renamer\PRG`, gdy katalog istnieje. Bez niego aplikacja używa `%LOCALAPPDATA%\GPS Renamer\PRG`. Wspólne bazy pozostają po deinstalacji.
- Przy braku bazy dla rozpoznanego regionu aplikacja może automatycznie pobrać paczkę z GUGiK i utworzyć SQLite. Dzieje się to także przy wyłączonym geokodowaniu online. Pobieranie paczki ujawnia serwerowi kod regionu, a lokalne dopasowanie wykorzystuje współrzędne na komputerze. Po przygotowaniu baz analiza PRG może działać bez sieci. Historyczna paczka zawiera także lokalną bazę startową woj. warmińsko-mazurskiego.
- Aplikacja dobiera bazy według położenia zdjęć i zasięgu wyszukiwania. Jeżeli cały obszar mieści się w jednym województwie, pobiera najwyżej jego brakującą paczkę. Dla zdjęć z różnych części Polski pobiera brakujące paczki potrzebnych województw. Przy granicy województw może użyć obu baz. Przy następnych analizach używa zapisanych baz.
- **Geokodowanie online** jest domyślnie wyłączone. Użytkownik może wskazać usługi zgodne z Nominatim lub Overpass w **Ustawieniach online** i zdecydować, czy wysłać do nich współrzędne lub obszar zapytania. Ręczne otwarcie mapy OSM przekazuje mapie współrzędne lub szukany adres. Ręczne sprawdzenie w Geoportalu wysyła obszar wokół punktu do GUGiK. Te ręczne akcje działają niezależnie od przełącznika. W żadnym z tych zapytań aplikacja nie wysyła plików zdjęć.
- Publiczny Nominatim ma ograniczenia dla ruchu całej aplikacji i geokodowania wsadowego. Nie używaj go do regularnego geokodowania partii ani do wysyłania danych osobowych lub poufnych. © OpenStreetMap contributors, ODbL. [Polityka Nominatim](https://operations.osmfoundation.org/policies/nominatim/) · [Atrybucja OSM](https://www.openstreetmap.org/copyright).

[Źródła PRG i licencje zależności](docs/ZRODLA_I_ZALEZNOSCI.md) · [Opis wydania i zakres testów](docs/WYDANIE_11.0.md)

[Licencja MIT](LICENSE) obejmuje kod własny tej wersji. Biblioteki i dane podlegają warunkom opisanym w dokumentacji źródeł i zależności.

Copyright Rafał Kotyła & AI
