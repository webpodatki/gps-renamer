# Źródła i zależności

Publiczny instalator Windows zawiera granice 16 województw z kolekcji `GranicaWojewodztwa` pobrane 6 grudnia 2026 r. Wersje obiektów w odpowiedzi GUGiK pochodzą z okresu 1 października – 4 grudnia 2026 r. Geometrie przepisano do JSON według kodów TERYT oraz skompresowano gzip. Punkty adresowe program pobiera do lokalnych baz według potrzeb. Poniższe wpisy o historycznym instalatorze dokumentują starsze pliki wejściowe. [Źródło granic](https://ogcapi.geoportal.gov.pl/res/ims/maps/PRG/apiFeatures/collections/GranicaWojewodztwa/items?f=json&limit=16)

## Państwowy Rejestr Granic

Dostawca to **Główny Urząd Geodezji i Kartografii (GUGiK)**. PRG jest udostępniany nieodpłatnie. Przy braku odrębnych warunków GUGiK wymaga informacji o źródle, czasie wytworzenia i pozyskania oraz o przetworzeniu danych. W odpowiednich przypadkach podaje się także znanego twórcę. [PRG w Geoportalu](https://www.geoportal.gov.pl/pl/dane/panstwowy-rejestr-granic-prg/) · [Warunki GUGiK](https://www.gov.pl/web/gugik/ponowne-wykorzystanie-informacji-sektora-publicznego).

| Zbiór | Pochodzenie i przetworzenie | Stan dokumentacji |
| --- | --- | --- |
| Granice 16 województw | [Kolekcja GranicaWojewodztwa](https://ogcapi.geoportal.gov.pl/res/ims/maps/PRG/apiFeatures/collections/GranicaWojewodztwa). Geometrie przepisano do JSON uporządkowanego według TERYT, skompresowano gzip. | Materiały potwierdzają kolekcję. Brakuje dat wytworzenia i pozyskania oryginalnego zrzutu. |
| Punkty warmińsko-mazurskie | [Paczka 28 GUGiK](https://opendata.geoportal.gov.pl/prg/adresy/28_Punkty_Adresowe.zip). Punkty przetworzono do SQLite z polami współrzędnych, miejscowości, ulicy i numeru. | Wcześniejsza dokumentacja wskazuje stan zbioru 04.12.2026. Data pozyskania i metadane źródłowej paczki wymagają potwierdzenia. |
| Paczki pobierane przez program | Regionalne paczki GUGiK. Aplikacja przelicza współrzędne z EPSG:2180 na EPSG:4326 i indeksuje adresy w SQLite. | Przy redystrybucji konkretnej kopii zapisz adres źródła, daty według metadanych i pobrania oraz opis przetworzenia. |

## Zależności i dystrybucja

| Element | Licencja lub warunki |
| --- | --- |
| PySide6 Essentials, Shiboken6 i Qt 6.12.1 | Wariant LGPL-3.0 dla używanych modułów po potwierdzeniu wykazu zbudowanej paczki. Dołącz informacje o prawach i licencjach oraz zapewnij dostęp do odpowiadających źródeł i możliwość podmiany kompatybilnych bibliotek zgodnie z LGPL. [Qt LGPL](https://doc.qt.io/qt-6/lgpl.html) · [Qt 6.12.1](https://download.qt.io/official_releases/qt/6.12/6.12.1/) · [Qt for Python](https://code.qt.io/cgit/pyside/pyside-setup.git/) |
| Pillow 13.0.0 | MIT-CMU. Koła binarne zawierają też biblioteki obrazów z własnymi informacjami licencyjnymi. [Metadane wydania](https://pypi.org/project/pillow/13.0.0/) |
| pyproj 3.8.0 i PROJ | MIT oraz dodatkowe informacje dla składników i danych dostarczonych w kole PROJ. [pyproj](https://github.com/pyproj4/pyproj) · [PROJ](https://proj.org/) |
| openpyxl 3.1.5 i et-xmlfile 2.0.0 | MIT, obsługa raportów XLSX. [openpyxl](https://pypi.org/project/openpyxl/3.1.5/) · [et-xmlfile](https://pypi.org/project/et-xmlfile/2.0.0/) |
| certifi 2026.11.20 | MPL-2.0 dla pakietu certyfikatów. [certifi](https://github.com/certifi/python-certifi) |
| CPython, SQLite i OpenSSL | CPython pod licencjami wymienionymi w dokumentacji PSF, SQLite public domain, OpenSSL 3 pod Apache-2.0. [CPython](https://docs.python.org/3/license.html) · [SQLite](https://sqlite.org/copyright.html) · [OpenSSL](https://openssl-library.org/source/license/) |
| PyInstaller 6.22.3 | GPL z wyjątkiem dotyczącym bundli oraz Apache-2.0 dla wybranych plików. [Warunki PyInstallera](https://pyinstaller.org/en/stable/license.html) |
| Dane OpenStreetMap | © OpenStreetMap contributors, ODbL. [Atrybucja i licencja](https://www.openstreetmap.org/copyright) |

W istniejącym EXE są pliki GPL/LGPL, licencje pyproj i PROJ oraz krótki wykaz źródeł. Przed udostępnieniem binariów uzupełnij pełny wykaz składników włącznie z DLL i danymi z kół, teksty licencji, informacje o źródłach w dokładnych wersjach oraz warunki redystrybucji bibliotek Microsoft. Dla LGPL sprawdź rzeczywistą podmianę bibliotek i dostęp do odpowiadających źródeł wszystkich dostarczanych składników.
