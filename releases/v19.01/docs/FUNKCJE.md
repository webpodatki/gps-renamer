# GPS Renamer 19.01 — przegląd funkcji

## 0a. Aktualizacje (19.01)

- **Nowa wersja programu**: okno z opisem zmian, pobranie instalatora po zgodzie, sprawdzenie sumy SHA-256 i uruchomienie instalatora z dotychczasowym folderem i skrótami. **O programie › Sprawdź aktualizacje**.
- **Adresy w Polsce (PRG)**: data danych każdego województwa, sprawdzenie raz w miesiącu, czy są nowsze, i odświeżenie po kliknięciu.

## 0. Zdjęcia z zagranicy (19.0)
- Adresy z rejestrów państwowych (zbiór Overture Maps) i nazwy ulic, miejscowości, jezior, szczytów w 43 krajach i terytoriach Europy.
- Automatyczne pobieranie okolic zdjęć, zapamiętywane na dysku; cały kraj na życzenie, z podanym rozmiarem pobierania i zajętością dysku.
- Okno „Dane zagraniczne”: lista krajów, wolne miejsce, katalog, usuwanie, pisownia miejscowa / polska / obie.
- Za granicą przycisk Mapy.com zamiast Geoportalu i bez polskich warstw mapy.

## 0. Współpraca z innymi programami (18.1)
- Uruchamianie z gotowym folderem i listą (`--folder`, `--lista`, `--wynik`), sygnał o zakończeniu pracy w pliku JSON.
- Zdjęcia bez GPS i obiekty bez numeru w pliku QGIS i w stanie listy; stały identyfikator zdjęcia i obiektu.

## 0a. Planowanie wycieczek (18.0)

- **Okno „Zaplanuj wycieczkę”** (jak Mapy.com): sposób podróży pieszo / szybki marsz / rower górski / rower szosowy; klik = punkt, przeciąganie punktów, klik na linii = punkt pośredni, zmiana kolejności na liście, odwróć, wróć do startu, cofnij.
- **Własny skrót** (ścieżka, kładka) i **prom** w środku trasy, **odcinki prostą linią** (bez drogi), **szukanie miejsca po nazwie** (Mapy.com albo OpenStreetMap).
- **Podsumowanie:** długość, czas (DIN 33466 / średnia rowerowa), podejścia i zejścia, profil wysokości z podglądem na mapie, najbardziej strome miejsce, nawierzchnie.
- **Dzień wycieczki:** godzina powrotu, wschód i zachód słońca (bez internetu), ostrzeżenie o zmroku, **pogoda Open-Meteo** z radami.
- **Pogoda na mapie** (przycisk 🌦): temperatura, opady i wiatr w punktach trasy na godzinę przejścia; trasa w kolorach wiatru: w twarz, z boku, w plecy.
- **Co warto zobaczyć** (przycisk 📍): zamki, pałace, dwory, zabytkowe kościoły i stacje kolejowe, muzea, ruiny, pomniki przyrody, punkty widokowe do 1 km od trasy; usługi na życzenie. Klik = dodaj do trasy.
- **Przebieg trasy dwustopniowo:** główne miejscowości z kilometrem i godziną oraz 3 najciekawszymi miejscami; po rozwinięciu mniejsze miejscowości, podjazdy i skręty (openrouteservice). Kopiowanie do schowka.
- **PDF planu:** checklista do odhaczania albo wersja ze szczegółami.
- **Kiedy najlepiej wyjść** (deszcz, wiatr pod koniec, zmrok) i kierunek pętli; **stacje kolejowe** przy starcie, mecie i po drodze; **link do trasy w Mapy.com**; kalorie w batonikach.
- **Ciekawe miejsca przy trasie** (300 m, OpenStreetMap).
- **Zapis:** planowana wycieczka na liście (edycja), GPX na zegarek, PDF planu, poprawianie wczytanego GPX, **porównanie planu z przejściem** (zgodność %, zboczenia).
- **Silniki tras:** Mapy.com i openrouteservice — darmowe klucze użytkownika, zaszyfrowane na komputerze.

## 0. Tryb Wycieczki (17.0)

- **Dwa tryby** Wycieczki | Teren (przełącznik na górnym pasku; nowa instalacja = Wycieczki, aktualizacja z 16.x = Teren; ustawienia nazwy z Terenu zostają).
- **Import wycieczek**: Strava (archiwum ZIP), Polar i Intervals.icu (konto), Garmin / Google Takeout (ZIP), pliki GPX/FIT/TCX, wycieczka ze zdjęć z GPS (bez zegarka), wybór z Historii; łączenie w wycieczki wielodniowe, ręczny zakres dat, automatyczna nazwa „14.08.2026 · Miejsce”.
- **Foldery ze zdjęciami** wskazane raz, spis zdjęć w tle; „Dodaj zdjęcia z tej wycieczki” (±2 h).
- **Zdjęcia z aparatu bez GPS** (np. z lustrzanki): program łączy godzinę zrobienia zdjęcia z trasą nagraną telefonem albo zegarkiem i sam ustawia zdjęcie na trasie, a potem nadaje mu nazwę z miejscem. Gdy zegar aparatu się mylił, przeciągasz jedno zdjęcie i przesuwasz tak samo wszystkie z tego aparatu.
- **Mapa w oknie** z kropkami zdjęć (OSM, mapa turystyczna, zdjęcie lotnicze, ortofotomapa), pasek miniatur, **przeciąganie zdjęcia po trasie** z „Przesuń wszystkie z tego aparatu” i „Cofnij”, zegar aparatu, oznaczenie niepewnych miejsc.
- **Ulubione** (okładka 1 + 4), zapis XMP/EXIF Rating = 5 przy nadawaniu nazw.
- **Nazwy** `Data - Miejscowość - Miejsce - 001` z PRNG (GUGiK) → OpenStreetMap → miejscowość; opcja „+ aparat”; podgląd przed zmianą; cofanie; oryginalna nazwa pliku w XMP (`xmpMM:PreservedFileName`).
- **Eksport KML + GPX**, **opis wycieczki do Intervals.icu** (także automatycznie), notatka do zdjęcia.
- **Ekran powitalny** i **O programie** (autor, prawa autorskie, współtwórcy, licencja, prośba o kontakt).


GPS Renamer to program dla Windows, który zmienia nazwy zdjęć JPG/JPEG na adres sfotografowanego budynku, np. `Braniewo - 700-lecia - 21 - fid 4127 - OnePlus 12 - 2026-11-26 - 10-20 - 001.jpg`. Współrzędne odczytuje z EXIF, adresy szuka w bazie punktów adresowych PRG (GUGiK), a opcjonalnie także w OpenStreetMap. Nazwę zmienia dopiero po zatwierdzeniu przez użytkownika. Zdjęć ani ich EXIF nie modyfikuje.

## 1. Analiza zdjęć

- **Wybór zdjęć**: pliki JPG/JPEG z jednego folderu, z dowolnych miejsc w Polsce (i za granicą — wtedy bez adresu z PRG).
- **Odczyt EXIF bez internetu**: data i godzina, GPS, producent i model aparatu, numer seryjny. Od 12.0 także:
  - **kierunek zdjęcia** (kompas, z poprawką na deklinację magnetyczną),
  - **nachylenie aparatu** (Open Camera),
  - **wiek pozycji GPS** — ostrzeżenie, gdy telefon wpisał pozycję starszą niż 15 s,
  - **dokładność GPS** podana przez telefon.
- **Promień wyszukiwania**: 25, 35, 50, 100 lub 200 m.
- **Baza PRG offline**: program sam ustala potrzebne województwa, pobiera brakujące paczki z GUGiK i zapisuje je jako bazy SQLite do ponownego użycia. Przy granicy województw korzysta z obu baz.
- **Geokodowanie online** (domyślnie wyłączone, wymaga potwierdzenia): Nominatim i Overpass (OpenStreetMap) jako dodatkowe źródło i kontrola konkurencyjnych numerów. Od 12.0 Overpass działa „po obszarach”:
  - jedno zapytanie na kafelek ok. 1 km zamiast zapytania na każdą lokalizację,
  - zapasowy serwer przy błędach 502/503/504,
  - przy błędzie 429 czekanie według `/api/status`, przy 406 zapasowy serwer, a gdy obszar się nie uda — zapytanie wokół punktu,
  - pobrane kafelki zapamiętane na 30 dni.
- **Wstrzymaj / Zatrzymaj / Szukaj ponownie** oraz pamięć podręczna wyników (przycisk **Wyczyść cache**).
- **Podsumowanie analizy i komunikaty programu** na bieżąco.

## 2. Jak program wybiera adres

- **Najbliższy pełny adres** w promieniu wyszukiwania z porównaniem z konkurencją:
  - numer musi leżeć najwyżej 18 m od punktu GPS,
  - drugi adres musi być wyraźnie dalej (próg 8 m),
  - przy małej przewadze zdjęcie zostaje do sprawdzenia.
- **Kierunek zdjęcia** (12.0) może tylko obniżyć pewność, nigdy jej podnieść. Gdy aparat patrzył na inny budynek niż najbliższy, propozycja trafia do sprawdzenia, a przyciski pokazują „◎ w kadrze”, „✖ za aparatem” lub „– obok kadru”.
- **Brak adresu w promieniu** (12.0): program pokazuje najbliższe adresy do 60 m. Punkt adresowy PRG leży zwykle przy wejściu albo w środku budynku, czyli dalej niż ściana, przy której stał fotograf.
- **Zamrożony GPS** (12.0): identyczne współrzędne na zdjęciach z kilku minut, typowe dla telefonu w budynku.
  - Takie zdjęcia są oznaczone „Pozycja GPS zamrożona — adres niepewny” i nie dostają adresu automatycznie.
  - Podpowiedzią jest adres zdjęcia zrobionego tuż przed wejściem i tuż po wyjściu (ten sam aparat, do 15 min, do 500 m).
  - Grupy zdjęć zrobionych w trakcie zamrożonej serii są oznaczone „⚠ w trakcie serii”, a ich adresy pokazane w grupie zamrożonej jako „◷ w trakcie serii”.
- **Lista obiektów** (12.0, opcja):
  - Excel lub CSV z adresami budynków do udokumentowania; kolumny są rozpoznawane automatycznie, także TERYT i współrzędne.
  - Adres z listy dostaje „✔ lista”, adres spoza listy „✖ spoza listy”.
  - Adres z listy, w który celował aparat, dostaje „★ zalecany”.
  - Postęp jest zapisywany między dniami pracy, a raport `kontrola_kompletnosci.csv` pokazuje, czego jeszcze brakuje.
- **Kraj** (12.0): rozpoznawany offline (granice PRG i Natural Earth).

## 3. Sprawdzanie i zatwierdzanie (okno „Sprawdź i zmień nazwy”)

- **Grupy zdjęć według adresu albo czasu** (przełącznik „Sortuj: Adres / Czas”; w trybie czasu godziny i nagłówki dni) z podziałem na: wymaga decyzji, propozycja pewna, gotowe do zmiany nazwy, pominięte. Dostępne są wyszukiwarka i filtr „Tylko wymagające decyzji”.
- **Propozycje adresów, najwyżej 5**:
  - u góry do 2 szerokich przycisków z najmocniejszymi wskazówkami (sąsiednie zdjęcia, ★ zalecany, z listy i w kadrze),
  - u dołu 3 adresy według GPS.
  - Zielona ramka oznacza najlepszą propozycję.
  - „4/6 zdj.” znaczy, że dla 4 z 6 zaznaczonych zdjęć grupy ten adres jest najlepszy.
- **Zaznaczanie zdjęć**:
  - pole wyboru przy zdjęciu,
  - Shift + kliknięcie zaznacza zakres,
  - Ctrl + kliknięcie dodaje pojedyncze zdjęcie,
  - Ctrl + A zaznacza wszystkie zdjęcia grupy.
- **Klawiatura** (mysz działa jak zawsze):
  - 1–5 wybiera propozycję,
  - Enter zatwierdza (w polach adresu przechodzi do następnego pola),
  - strzałki góra/dół przełączają grupy,
  - Ctrl + Enter zatwierdza adres.
- **Przy polach adresu** (12.4, zdjęcia na ekranie): Zatwierdź adres / Zmień adres (także w zatwierdzonej grupie, dla kilku grup zaznaczonych Ctrl/Shift albo podświetlonych zdjęć), Użyj nazwy obszaru (sama miejscowość); pasek „Adres dla grupy” ze źródłem adresu i nową nazwą; ptaszek do zdjęcia także w zatwierdzonej grupie (zdjęcie wraca do sprawdzenia).
- **Nazwy na liście** (12.4): przy zatwierdzonych zdjęciach od razu nowa nazwa (obecna pod spodem); po zmianie nazw zdjęcia zostają widoczne w sekcji „Zmienione nazwy”.
- **Notatka** (12.4): dla grupy, kilku grup lub podświetlonych zdjęć; widoczna przy zdjęciu, w kolumnie „Notatka” w Excelu listy i opcjonalnie w nazwie pliku (za adresem, do 40 znaków); zostaje po zmianie nazwy.
- **Dolna belka** (12.4): pod listą grup Wybierz najbliższe adresy i Zatwierdź pewne (szerokość listy, kreska pod jej granicą), za kreską Zatwierdź zapisane wybory, w ramce Zmień nazwy plików i Cofnij ostatnie, w rogu Zapisz Excel, Otwórz Excel (12.4: zapisuje i otwiera plik) i Mapa trasy — trzy przyciski tej samej szerokości.
- **Po zatwierdzeniu** program przechodzi do następnej grupy wymagającej decyzji.
- **Zdjęcia bez GPS**: podpowiedź z sąsiedniego zdjęcia i przeniesienie do wybranej grupy.
- **Podgląd zdjęcia** w oknie dopasowanym do zdjęcia, z powiększaniem (przycisk, kółko myszy) i przechodzeniem strzałkami.
- **📂 Pokaż w folderze**: Eksplorator Windows z podświetlonymi zdjęciami. Jest w nagłówku grupy i w menu pod prawym przyciskiem myszy.
- **Licznik listy obiektów**, np. „Lista: 27/698”.

## 4. Mapy

- **Mapa OSM** i **Geoportal**: punkt zdjęcia w przeglądarce.
- **Wybierz na mapie / zobacz kierunki** (12.0 jako „Mapa kierunków”, nazwa od 12.3): mapa w przeglądarce ze zdjęciami grupy (podświetlonymi, a bez podświetlenia — zaznaczonymi ✔).
  - Każde zdjęcie ma swój kolor i klin pola widzenia (±35°). Od 12.3 ten sam kolor ma pasek przy zdjęciu na liście w oknie sprawdzania (kolor stały dla miejsca zdjęcia w grupie).
  - Przy wspólnej pozycji kilku zdjęć kropka ma liczbę, a dymek listę zdjęć.
  - Na mapie są też kandydaci adresowi z oznaczeniami.
  - Warstwy: mapa ulic i zdjęcie lotnicze (Esri), ortofotomapa (Geoportal), punkty adresowe PRG i budynki EGiB (włączone od razu).

- **Mapa trasy** (12.1): trasa każdego telefonu w kolejności czasu (zdjęcia z zamrożonym GPS poza linią), trasa GPX, godziny i długość tras oraz **„co pominąłem”** — budynki z listy obiektów do 30 m od trasy, które nie mają jeszcze zdjęcia (czerwone znaczniki).
- **Stany budynków na mapie trasy** (12.3): ✔ zielona kulka — udokumentowany (nazwy zmienione), ◐ czerwona z zieloną obwódką — zdjęcia czekają na zapis, ✖ czerwona — brak zdjęcia; legenda z liczbami, dymek po kliknięciu, przełącznik „Pokaż: przy trasie / wszystkie z listy”.
- **Zakładka „Dokumentacja zdjęciowa”** (12.3, zapis sam po zmianie nazw i cofnięciu, przycisk „Otwórz w Excelu” (dawniej „Otwórz listę”), „Zapisz Excel” gdy plik był otwarty, „Otwórz Excel” w oknie sprawdzania): w pliku Excela listy — ID (`fid`), województwo, miasto, ulica, numer, stan (kolorowa komórka ze znakiem), data i liczba zdjęć, notatki zdjęć (12.4), uwagi użytkownika (nigdy nienadpisywane); linijka „Stan na”, filtry, kopia zapasowa przed zapisem, pierwsza zakładka bez zmian.
- **Podpowiedzi adresu** (12.3): pola Ulica i Numer podpowiadają najpierw budynki z listy obiektów (✔, ID), potem PRG w okolicy zdjęcia (z odległością).
- **Wybór adresu z mapy (przycisk „Wybierz na mapie / zobacz kierunki”)** (12.3): klik w mapę → „Użyj adresu w tym miejscu” → najbliższy adres z listy (do 25 m) lub PRG wpisany w pola; budynki z listy w kolorach stanu.
- **Kilka list obiektów** (12.3): rozwijana lista wczytanych list, tryb „Automatycznie” według miejscowości ze zdjęć; ponowne wczytanie listy zachowuje postęp.
- **Filtr aparatów** (12.3): przy sortowaniu według czasu — „Wszystkie aparaty” i przycisk każdego aparatu (marka/model, kolor trasy).
- **Układ okna** (12.3): zwykłe okna wyboru plików Windows; okno mieści się na 1280 × 720 (12.4: drugi rząd — „Lista budynków” i „Trasa z zegarka lub telefonu (GPX)”, pod nimi statystyki listy i tras); węższe podsumowanie; „Kolejność w nazwie pliku”: [Od miejsca][Od daty] | [✔ Kraj][✔ Aparat].
- **Informacja o nowej wersji** (12.3): raz na dobę sprawdzenie najnowszego wydania na GitHubie; od 19.01 z pobraniem i instalacją po zgodzie.

## 5. Nazwy plików

- **Kolejność w nazwie**: „Od miejsca” albo „Od daty”.
- **Nazwa aparatu** w nazwie (włącz/wyłącz), z czytelnymi nazwami modeli, np. „CPH2581” → „OnePlus 12”.
- **Kraj** w nazwie (12.0):
  - wyłączony: kraj tylko przy zdjęciach spoza Polski,
  - włączony: kraj zawsze.
- **Numeracja** 001, 002… przy wielu zdjęciach z tej samej minuty i adresu. Kolizje nazw są wykrywane przed zmianą.
- **Przykładowa nazwa** jest podglądana na bieżąco.
- **Zmień kolejność w nazwach** (15.1): przestawia części nazw już nadanych przez program (Od miejsca / Od daty / fid na początku) z podglądem stara → nowa nazwa, z dziennikiem i cofaniem; plik QGIS i Excel listy dostają nowe nazwy.

## 6. Zmiana nazw, cofanie i raporty

- **✔ Zatwierdź i zmień nazwy** (12.5; dawniej „Zatwierdź zapisane wybory” + „Zmień nazwy plików”) zatwierdza wybrane adresy, zmienia nazwy i zapisuje Excela — po jednym potwierdzeniu.
- **Cofnij ostatnie** cofa ostatnią decyzję adresową albo przywraca poprzednie nazwy z ostatniej transakcji. Służy do tego dziennik `GPS_Renamer_dziennik_zmian.json` w folderze zdjęć.
- **Utwórz raport**: raport XLSX dla klienta.
- **Raport CSV** z pełną oceną każdego zdjęcia (kandydaci, kierunek, wiek pozycji GPS, lista obiektów).
- **Kontrola kompletności** listy obiektów (`kontrola_kompletnosci.csv`).
- **Statystyki aparatów** (12.1): dla każdego telefonu — udział zdjęć z GPS i z kierunkiem, wiek pozycji GPS, zamrożony GPS, dokładność podawana przez telefon, **odległość punktu GPS od zatwierdzonego adresu** (rzeczywista celność) i udział zdjęć rozpoznanych pewnie. Dane zbierane ze wszystkich analiz (każde zdjęcie liczone raz), w katalogu programu `%LOCALAPPDATA%\GPS_Renamer\Statystyki` (także `statystyki_aparatow.csv`).
- **Trasa GPX** (12.1, także kilka plików naraz, np. eksport GPX ze Stravy): na pierwszym ekranie osobny blok „Trasa z zegarka lub telefonu (GPX)” (12.4: lista wyboru „Wszystkie trasy” / jeden plik, Wczytaj…, Odłącz, statystyka „Trasy: 2 pliki · km · godziny”); zdjęcia bez GPS lub z zamrożonym GPS dostają podpowiedź adresu z pozycji na trasie w chwili zdjęcia („⌖ trasa GPX”).
- **Instalacja** (12.1): jeden folder „GPS Renamer” i jeden wpis na liście programów; nowa wersja aktualizuje poprzednią w tym samym folderze.

## 7. Prywatność i licencja

- Z gotowymi bazami PRG cała analiza odbywa się na komputerze. Pliki zdjęć nigdy nie są wysyłane.
- Połączenia z usługami internetowymi działają tylko po włączeniu i potwierdzeniu albo po ręcznym otwarciu mapy.
- Autorzy: Rafał Kotyła — kierownik projektu; programiści AI — ChatGPT (pierwsze wersje, kompilacja dla Windows) i Claude (rozwój od wersji 12).
- Licencja: GNU GPL v3 lub późniejsza (wersje do 11.0 — MIT). Dane: PRG © GUGiK, © OpenStreetMap contributors (ODbL), granice krajów Natural Earth (domena publiczna).

Copyright © 2026 Rafał Kotyła

## Wersja 16.0

- Projekt QGIS `GPS_Renamer_QGIS.qgz` obok pliku GPKG: warstwy danych ze stylem + grupa „Podkłady” (OSM, ortofotomapa standardowa i wysokiej rozdzielczości, działki KIEG, mapa hydrograficzna, lasy BDL).
- „Wybierz trasy…” › „Archiwum ZIP…”: import tras z eksportu konta Stravy albo Google Takeout (Fit), bez API.
- Przycisk „QGIS” otwiera projekt z podkładami; dodatkowe podkłady: topografia, budynki EGiB, adresy PRG.
- Oś czasu w QGIS (pola `czas`, `czas_od`, `czas_do`) i kontrola obchodu (warstwa `kontrola_obchodu` + raport PDF).
- Moduł Notatka: rodzaje (Usterka, Uwaga, Do zrobienia, Informacja), widok „Wydarzenia”, „Oznacz na zdjęciu” (kopia z rysunkiem), notatka w pliku JPG (IPTC, EXIF, XMP), w Excelu, PDF i QGIS.
- Trasy: postoje (podpowiedź budynków) i dziury w śladzie — na mapie trasy i w QGIS.
- „Wybierz trasy…” › „Połącz konto…” (16.1): trasy z Intervals.icu i Polar Flow (darmowe łącza), okres od–do; trasy z dni zdjęć same przy analizie; „Opis → Intervals” dopisuje adresy i notatki ze zdjęć do aktywności.
- Historia wycieczek: wszystkie trasy po miesiącach, z sumami, wyszukiwaniem, mapą i wczytaniem do analizy. Szczegóły: [ZMIANY_16.md](ZMIANY_16.md).

## Wersja 15.2

- Układ pliku dla QGIS do wyboru: EPSG:2180, PL-2000 (EPSG:2176–2179, strefa automatycznie lub ręcznie) albo inny kod EPSG; warstwa „trasy” ze stylem.
- „Wybierz trasy…”: kolekcje tras (folder / pliki), lista z ✔ i filtrem dni zdjęć, kolor śladu każdej trasy (wg źródła na start). Szczegóły: [ZMIANY_15.md](ZMIANY_15.md).

## Wersja 15.1

- **⇄ Zmień kolejność w nazwach** na ekranie głównym: np. data na początek w zdjęciach, którym nazwy już zmieniono, bez ponownej analizy; podgląd, cofanie, aktualizacja pliku QGIS i Excela. Szczegóły: [ZMIANY_15.md](ZMIANY_15.md).

## Wersja 15.0

- Zdjęcia z lasu i pól: propozycje **Działka** (ULDK GUGiK), **Las** (oddział z Banku Danych o Lasach), **Obszar** (OpenStreetMap) i najbliższy adres PRG; nakładka „Lasy – oddziały (BDL)”, włączana sama po wyborze propozycji.
- Obiekty terenowe na liście (kolumna „Typ”: słup, szafka, studnia…), nazwa „słup S-123”, propozycja do 40 m.
- GeoPackage dla QGIS (EPSG:2180): warstwy „zdjecia” (załącznik z podglądem, osobne kolumny działki i lasu) i „obiekty”, gotowe style; lista obiektów z pliku .gpkg.
- Raport PDF z kontrolą kompletności; szablony nazw (m.in. fid na początku); trasy TCX; plan trasy z KML/GPX.
- Moduł `gps_renamer_core` bez okien dla innych programów. Szczegóły: [ZMIANY_15.md](ZMIANY_15.md).

## Wersja 12.5

- **Prawy panel** w oknie „Sprawdź i zmień nazwy”: Podgląd | Mapa | Informacje | Tabela; zwijany (⇥ / pasek z symbolami), sam zwija się poniżej ok. 1280 punktów szerokości okna.
- **Mapa w oknie** (Qt WebEngine): ta sama mapa kierunków co w przeglądarce, podawana przez program z 127.0.0.1 (działa wybór adresu kliknięciem). Podkłady: mapa ulic Esri (domyślnie), OpenStreetMap, zdjęcie lotnicze Esri, ortofotomapa i mapa topograficzna Geoportalu; nakładki: numery PRG, budynki EGiB, działki z numerami. Za granicą bez nakładek Geoportalu. Przełącznik Grupa / Trasa; Przeglądarka ↗, OSM, Geoportal.
- **Informacje o pliku** (`photo_info.py`): Plik, Aparat (z aplikacją), Parametry zdjęcia, Lokalizacja (współrzędne, wysokość, kierunek, dokładność), Autor i opis (EXIF, IPTC, XMP), Pozostałe EXIF; „Kopiuj wszystko”.
- **Tabela**: podgląd zakładki „Dokumentacja zdjęciowa” (`excel_status.documentation_rows` — te same wiersze co w Excelu).
- **„✔ Zatwierdź i zmień nazwy”** zastępuje „Zatwierdź zapisane wybory”, „Zmień nazwy plików” i „Zapisz Excel”; ostrzeżenie i samoczynne ponawianie zapisu, gdy Excel blokuje plik.
- **Symbole stanu grup** ○ ✎ ✔ ● (rysowane w programie) z legendą pod listą; aplikacja aparatu (EXIF „Software”) pod datą zdjęcia.
- **Mapa trasy po dniach**: osobna trasa dla każdego dnia, domyślnie ostatni dzień, pozostałe włączane w legendzie; podsumowanie dnia (czas, km, tempo, zdjęcia/h, budynki); przejazdy (> 8 km/h) kropkowane i nie liczone do km pieszo.
- **GPX a adresy**: samoczynne wyrównanie zegarów zegarka i telefonu; rozbieżność telefon–zegarek > 30 m albo pozycja telefonu starsza niż 15 s → podpowiedź z trasy GPX i grupa do sprawdzenia.
- **Statystyki aparatów**: krótkie dwuwierszowe nagłówki, pełna nazwa w podpowiedzi.

## Wersja 14.0

Szczegóły prostym językiem: [ZMIANY_14.md](ZMIANY_14.md).

- **Nowy ekran główny**: kafelki Zdjęcia | Trasy | Lista budynków, jeden „Uruchom analizę” (procent, etap, sześć liczb), samo otwieranie okna Sprawdź, przykładowa nazwa i pasek parametrów, „Szczegóły” zwinięte.
- **Okno „Ustawienia nazwy i wyszukiwania”** z zakładkami Nazwa | Wyszukiwanie | Trasy; podgląd nazwy na żywo, Przywróć domyślne.
- **Model nazwy jako lista pól** (kraj, miejsce, fid, notatka, aparat, data); **fid budynku w nazwie** (tylko adres z listy).
- **Okno Sprawdź 23% | 32% | 45%** z zapamiętanymi proporcjami; pasek etapów „Dane › Sprawdź › Gotowe” i zgodny licznik; filtry Decyzja / Pewne / Gotowe / Pominięte; bloki trasy przy „Czas” (skok ≥ 300 m); propozycje z fid i źródłem; dolna belka równo z kolumnami; Podgląd Dopasuj / 100%; Geoportal ↗ w przeglądarce.
- **Ostatnie prace i „Kontynuuj”** na ekranie głównym (stan pracy i niezatwierdzone wybory ✎ w `praca_gps_renamer.json`); „Następna do decyzji ›” (F3); filtr aparatu dzieli grupy według aparatu.
- **Wspólna paleta**: szary, bursztyn, niebieski (wybrany), zielony (tylko zatwierdzone), fiolet (zapisane) — lista, mapa, legendy, Excel.
- **Trasy FIT** obok GPX (pliki i folder z trasami); mapa trasy bez długich prostych linii przy skoku ≥ 300 m.
- **Bezpieczeństwo**: ponawianie przy zablokowanym pliku, kontrola przy cofaniu, błędy z wątków w `bledy.log`, stan pracy w pliku JSON.
- **Nowa Pomoc** — przewodnik od „Pierwszych 5 minut” po FAQ.

## Wersja 12.7

- **Podświetlanie zamiast ptaszków**; bez podświetlenia — cała grupa; napis „dla całej grupy / dla podświetlonych: x z y”.
- **Przypisywanie adresu (✎) od razu po kliknięciu propozycji**, z kolorowym paskiem adresu i nową nazwą pod zdjęciem; kilka adresów w jednej grupie.
- **„Zatwierdź grupę”** (zdjęcia z adresem → „Gotowe”, przejście do następnej grupy) i **„Pomiń”** przy zdjęciu.
- **Mapa w panelu do dołu okna**: klik w klin = podświetlenie zdjęcia, „Wybierz ten budynek” = adres dla podświetlonych, samoczynne przybliżenie (min. 100 m), pogrubione kliny podświetlonych.
- **Zwijana legenda trasy** z zapamiętanym stanem; „Otwórz w nowym oknie ↗”; „Otwórz Excel” obok „Cofnij”; bez „Mapy trasy” w dolnej belce.
- **Skróty klawiszowe**, **licznik postępu**, **zapis błędów** (bledy.log).

## Wersja 12.6

- **Okno sprawdzania**: dwuklik w belkę = pełny ekran / przywrócenie; pola adresu równe z przyciskami; ramka z głównymi przyciskami na całą szerokość belki.
- **Kolorowe znaczki stanu** grup (pierścień, ołówek, ptaszek, kropka) z legendą.
- **Model aparatu** pod datą zdjęcia.
- **Nazwy ulic jak w PRG** („700-lecia”, „gen. Grota Roweckiego”).
- **Zagranica**: adres orientacyjny z OpenStreetMap (ulica z numerem albo nazwa miejsca, z odległością), nazwy miejscowe, bez Geoportalu i licznika listy.
- **Folder z trasami GPX**: program sam dobiera trasy z dni zdjęć.

