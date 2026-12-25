# GPS Renamer 19.01

**Od planu wycieczki do porządku w zdjęciach.** Od wersji 18.0 GPS Renamer to nie tylko narzędzie do inwentaryzacji w terenie, ale program dla każdego, kto chodzi, jeździ na rowerze i planuje trasy w serwisach mapowych. Dwa tryby:

- **Wycieczki** — **planujesz trasę** jak w Mapy.com (pieszo, rowerem; profil wysokości, nawierzchnie, pogoda, godzina powrotu przed zmrokiem, ciekawe miejsca, GPX na zegarek, PDF), a po powrocie importujesz wycieczkę (Strava ZIP, Polar, Intervals.icu, Garmin/Google, GPX/FIT/TCX albo same zdjęcia z telefonu). Program sam znajduje zdjęcia z tego dnia, ustawia je na trasie, porównuje plan z przejściem i nadaje zdjęciom nazwy w rodzaju `2026-08-14 - Wetlina - Połonina Wetlińska - 001.jpg`.
- **Teren** — inwentaryzacja: nazwy zdjęć z adresem budynku (baza punktów adresowych PRG, GUGiK), lista budynków, Excel, QGIS.

Do tras po drogach potrzebny jest własny, darmowy klucz Mapy.com — instrukcja krok po kroku jest w programie (F1 w oknie planowania) i w [pomocy](docs/POMOC_PLANOWANIE.md).

Nazwy zmieniają się dopiero po zatwierdzeniu i wszystko można cofnąć. Twoje zdjęcia, trasy i notatki zostają na Twoim dysku.

**[Pełny przegląd funkcji](docs/FUNKCJE.md)** · [Instrukcja obsługi](docs/POMOC.md) · [Zmiany w wersji 19](docs/ZMIANY_19.md) · [Zmiany w wersji 18](docs/ZMIANY_18.md) · [Zmiany w wersji 17](docs/ZMIANY_17.md) · [Zmiany w wersji 16](docs/ZMIANY_16.md) · [Zmiany w wersji 15](docs/ZMIANY_15.md) · [Zmiany w wersji 14](docs/ZMIANY_14.md) · [Zmiany w wersji 12](docs/ZMIANY_12.md)

## Nowe w wersji 19.01

- **Aktualizacja z programu:** okno z opisem zmian i przycisk **Pobierz i zainstaluj**. Program sprawdza sumę kontrolną pliku i sam uruchamia instalator.
- **Adresy w Polsce:** raz w miesiącu program sprawdza, czy GUGiK ma nowsze dane pobranych województw. Odświeżasz je jednym przyciskiem.

## Nowe w wersji 19.0

- **Zdjęcia z zagranicy:** adresy z rejestrów państwowych i nazwy ulic, jezior i szczytów w Europie. Program pobiera tylko okolice zdjęć i je zapamiętuje.
- **Okno „Dane zagraniczne”:** co można pobrać, ile to zajmie na dysku, gdzie leży i jak to usunąć.
- **Pisownia:** Kaunas, Kowno albo obie. Przycisk **Mapy.com ↗** otwiera miejsce zdjęcia w przeglądarce.

## Najważniejsze w wersji 18.1

- **Uruchamianie z QGIS-a i innych programów** z gotowym folderem i listą (`--folder`, `--lista`, `--wynik`).
- **Zdjęcia bez GPS i obiekty bez numeru** są widoczne w pliku QGIS i liczą się w stanie listy.

## Najważniejsze w wersji 18.0

- **🗺 Zaplanuj wycieczkę** (jak w Mapy.com): pieszo, szybki marsz, rower górski i szosowy; klik = punkt, przeciąganie punktów i linii, odcinki prostą linią, szukanie miejsca po nazwie.
- **Podsumowanie planu:** długość, czas, podejścia, profil wysokości, nawierzchnie, godzina powrotu i zachód słońca, **pogoda na dzień wycieczki i na mapie** (temperatura, opady, wiatr w twarz / w plecy), **co warto zobaczyć** po drodze (zabytki, stacje, pomniki przyrody), **przebieg trasy** z miejscowościami i godzinami, PDF jako checklista.
- **Zapis na liście wycieczek, GPX na zegarek, PDF planu, poprawianie gotowego GPX** i **porównanie planu z przejściem**.
- Trasy: Mapy.com albo openrouteservice — darmowy klucz wpisuje każdy użytkownik.

## Najważniejsze w wersji 17.0

- **Dwa tryby: Wycieczki | Teren** — przełącznik na górnym pasku. Nowa instalacja startuje w Wycieczkach, aktualizacja z 16.x zostaje w Terenie.
- **Lista wycieczek** z okładkami (ulubione zdjęcia), import jednym przyciskiem, wycieczka ze zdjęć bez zegarka, łączenie dni w wycieczkę wielodniową.
- **Zdjęcia na trasie** — foldery ze zdjęciami wskazujesz raz; „Dodaj zdjęcia z tej wycieczki” bierze zdjęcia z czasu wycieczki ±2 h. Mapa z kropkami zdjęć, pasek miniatur, **przesuwanie zdjęcia myszką po trasie**, zegar aparatu, oznaczenie niepewnych miejsc.
- **Zdjęcia z aparatu bez GPS** (np. z lustrzanki): program łączy godzinę zrobienia zdjęcia z trasą nagraną telefonem albo zegarkiem i sam ustawia zdjęcie na trasie, a potem nadaje mu nazwę z miejscem. Gdy zegar aparatu się mylił, przeciągasz jedno zdjęcie i przesuwasz tak samo wszystkie z tego aparatu.
- **Ulubione** (gwiazdka) jako okładka; ocena zapisana w zdjęciu (XMP Rating = 5).
- **Nazwy `Data - Miejscowość - Miejsce - 001`** z Państwowego Rejestru Nazw Geograficznych (szczyty, przełęcze, jeziora…), potem OpenStreetMap; podgląd przed zmianą, cofanie; oryginalna nazwa pliku zapisana w zdjęciu.
- **Eksport KML i GPX** (trasa + pinezki zdjęć) i **opis wycieczki do Intervals.icu**.
- **Kreator „Pierwsze kroki”** na start, **ekran powitalny** i okno **O programie**.

## Instalacja i ostrzeżenie SmartScreen

Instalator nie ma (jeszcze) płatnego podpisu cyfrowego, więc Windows może pokazać okno „System Windows ochronił ten komputer”. Wtedy:

1. Kliknij **Więcej informacji**.
2. Kliknij **Uruchom mimo to**.

Sumy kontrolne plików (SHA256SUMS.txt) są przy każdym wydaniu na GitHubie.

## Autor, licencja i prośba o kontakt

Autor i kierownik projektu: **Rafał Kotyła** · © 2026 Rafał Kotyła, prawa autorskie należą do autora. Programowanie i konsultacje: Claude (Anthropic), ChatGPT (OpenAI), Gemini (Google). Licencja **GNU GPL v3**.

Jeśli rozwijasz ten kod albo bierzesz z niego moduły do własnego projektu — licencja Ci na to pozwala — **autor prosi o krótką wiadomość** przez stronę [gps-renamer.kotel.net.pl](https://gps-renamer.kotel.net.pl) albo zgłoszenie (issue) na GitHubie. To nie jest warunek licencji, tylko prośba o szacunek dla tej pracy. Dziękuję!

## Najważniejsze w wersji 16.0

- **Projekt QGIS z podkładami** — obok `GPS_Renamer_QGIS.gpkg` powstaje `GPS_Renamer_QGIS.qgz`: dwuklik otwiera QGIS z warstwami zdjęć, obiektów i tras oraz podkładami OSM, ortofotomapą Geoportalu (standardową i wysokiej rozdzielczości), działkami KIEG, mapą wód i lasami BDL — w układzie z Ustawień › QGIS.
- **Moduł Notatka** — rodzaje notatek (Usterka, Uwaga, Do zrobienia, Informacja), widok **Wydarzenia**, **Oznacz na zdjęciu** (strzałka, kółko, podpis na kopii), notatka zapisana w pliku zdjęcia (IPTC, EXIF, XMP — widać ją w IrfanView i Eksploratorze), w Excelu, raporcie PDF i QGIS.
- **Postoje i dziury w śladzie** — na mapie trasy i w QGIS (postój zwykle oznacza budynek, przy którym się zatrzymałeś).
- **Oś czasu i kontrola obchodu w QGIS** — zdjęcia i ślady odtwarzasz suwakiem „Kontroler czasu”; obiekty bez zdjęcia: przy trasie (pomarańczowe) albo poza nią (czerwone), także w raporcie PDF.
- **Historia wycieczek** — wszystkie trasy (Strava, Google, zegarek) po miesiącach, z sumami km i godzin, wyszukiwaniem i mapą.
- **Połącz konto** (16.1) — trasy prosto z Intervals.icu (Garmin, Polar, Suunto, Coros, Huawei, Amazfit…) i Polar Flow, za darmo, z okresem od–do; trasy dochodzą same przy analizie, a „Opis → Intervals” dopisuje do aktywności adresy i notatki ze zdjęć.
- **Import archiwum tras** — „Wybierz trasy…” › „Archiwum ZIP…”: eksport konta ze Stravy, Google Takeout (Fit) albo Garmin Connect staje się kolekcją tras, bez logowania i bez API.

## Najważniejsze w wersji 15.2

- **Układ dla QGIS do wyboru** (Ustawienia › QGIS): EPSG:2180 (PL-1992), **EPSG:2176–2179 (PL-2000)** ze strefą dobieraną automatycznie albo wybraną ręcznie, albo dowolny inny kod EPSG.
- **Wybierz trasy…** — kolekcje tras (np. cały eksport ze Stravy, folder zegarka), lista tras z ✔ (domyślnie tylko z dni zdjęć).
- **Kolor śladu** każdej trasy z zegarka / Stravy (paleta, linia ciągła lub przerywana); kolor na start według źródła. Ślady w tych kolorach na mapie trasy i w nowej warstwie **„trasy”** pliku dla QGIS (z gotowym stylem).
- **Jeden, spokojny styl wszystkich okien** (przyciski, pola, zakładki, tabele, pola wyboru).

## Najważniejsze w wersji 15.1

- **⇄ Zmień kolejność w nazwach** — przycisk na ekranie głównym przestawia części nazw, które program już nadał, np. `2026-12-13 - 12-57 - Elbląg - Królewiecka - 160 - … - 001.jpg` zamiast `Elbląg - Królewiecka - 160 - … - 2026-12-13 - 12-57 - 001.jpg`. Bez ponownej analizy, z podglądem i cofaniem; plik QGIS i Excel listy dostają nowe nazwy.

## Najważniejsze w wersji 15.0

- **Zdjęcia z lasu i pól** — gdy w pobliżu nie ma adresu: propozycje **Działka** (GUGiK), **Las** (oddział z Banku Danych o Lasach), **Obszar** (nazwa z mapy) i najbliższy adres; nakładka „Lasy – oddziały” na mapie.
- **Obiekty terenowe** — kolumna „Typ” na liście (słup, szafka, studnia…), nazwa pliku np. `Elbląg - słup S-123 - … - 001.jpg`.
- **QGIS** — przycisk „QGIS” zapisuje GeoPackage (EPSG:2180): zdjęcia jako załączniki punktów, osobne kolumny działki i lasu, obiekty ze stanem i gotowym stylem; lista obiektów także z pliku `.gpkg`.
- **Raport PDF z kontrolą kompletności**, **szablony nazw** (m.in. „fid na początku”), trasy **TCX** i **plan trasy** z KML/GPX.
- **Moduł `gps_renamer_core`** (bez okien) dla innych programów, np. wtyczek QGIS.

## Najważniejsze w wersji 14.0

- **Nowy ekran główny** — trzy kafelki (Zdjęcia | Trasy | Lista budynków) i jeden duży „Uruchom analizę”; po analizie samo otwiera się okno „Sprawdź i zmień nazwy”.
- **Okno „Ustawienia nazwy i wyszukiwania”** — kolejność i pola nazwy (Kraj, Aparat, **fid budynku**, Notatka) z podglądem na żywo, promień i geokodowanie online, folder z trasami.
- **fid budynku w nazwie pliku**, np. `Braniewo - 700-lecia - 39 - fid 4127 - Canon EOS R6 - 2026-11-26 - 10-00 - 001.jpg`.
- **Ostatnie prace i „Kontynuuj”** — jeden klik wczytuje folder, listę, trasy i ustawienia, uruchamia analizę i otwiera okno Sprawdź tam, gdzie przerwano pracę (z niezatwierdzonymi wyborami ✎).
- **Okno Sprawdź: lista · zdjęcia · mapa ok. 45%**, pasek etapów „Dane › Sprawdź › Gotowe”, zgodny licznik postępu, filtry Decyzja / Pewne / Gotowe / Pominięte, bloki trasy (skok ≥ 300 m), Geoportal w przeglądarce.
- **Jedna paleta kolorów** w całym programie i w Excelu; **trasy FIT** z zegarków; bezpieczniejsza zmiana nazw; **nowa Pomoc**.

## Najważniejsze w wersji 12.7

- **Bez ptaszków — podświetlanie** zdjęć (klik, Ctrl, Shift, Ctrl+A); bez podświetlenia wybór dotyczy całej grupy. Nad propozycjami widać, kogo dotyczy klik.
- **Klik w propozycję od razu przypisuje adres** podświetlonym zdjęciom (✎): pod zdjęciem adres z kolorowym paskiem i nowa nazwa. Grupę można podzielić na kilka adresów.
- **„Zatwierdź grupę”** przenosi zdjęcia z adresem do „Gotowe do zmiany nazwy”, a lista przechodzi do następnej grupy (nie skacze na górę). **„Pomiń”** przy zdjęciu (albo Delete).
- **Mapa do samego dołu okna**; klik w klin zdjęcia podświetla je na liście, „Wybierz ten budynek” przypisuje adres podświetlonym; mapa sama przybliża się do podświetlonych zdjęć (min. 100 m dookoła).
- **Zwijana legenda trasy** (sekcje Trasa i Budynki z listy), **„Otwórz w nowym oknie ↗”** zamiast „Przeglądarka ↗”, „Otwórz Excel” obok „Cofnij”, bez osobnego przycisku „Mapa trasy”.
- **Skróty klawiszowe** (Enter, 1–5, Delete, Esc, strzałki), **licznik postępu** nad listą grup, **zapis błędów** do pliku bledy.log z komunikatem w oknie.

## Najważniejsze w wersji 12.6

- **Równe, czytelne okno sprawdzania** — pola Miejscowość/Ulica/Numer tej samej wysokości co przyciski obok; ramka „✔ Zatwierdź i zmień nazwy” + „Cofnij ostatnie” na całą szerokość dolnej belki, przyciski obok siebie, po równo.
- **Wyraźne, kolorowe znaczki stanu** przy grupach i w legendzie: szary pierścień (bez adresu), bursztynowy ołówek (wybrany), zielony ptaszek (zatwierdzony), niebieska kropka (nazwy zmienione).
- **Dwuklik w górną belkę** okna „Sprawdź i zmień nazwy” powiększa je na cały ekran i przywraca (są też przyciski minimalizacji i maksymalizacji).
- **Model aparatu pod datą zdjęcia** (np. „Apple iPhone 13”); sam numer wersji systemu telefonu (np. „18.0.1”) nie jest już pokazywany jako aplikacja.
- **Nazwy ulic jak w PRG** — „700-lecia” zostaje „700-lecia” (nie „700-Lecia”), „gen. Grota Roweckiego” bez zmian.
- **Zdjęcia z zagranicy** — adres orientacyjny z OpenStreetMap (najbliższa ulica z numerem albo nazwa miejsca, np. jeziora, z odległością); nazwy miejscowe („Kaunas”, nie „Kowno”); za granicą bez przycisku Geoportal i licznika listy budynków.
- **Folder z trasami** — „Wczytaj… → Folder z trasami…” w bloku GPX: przy każdej analizie program sam bierze z folderu (np. eksportu ze Stravy) trasy z dni, w których zrobiono zdjęcia.

## Najważniejsze w wersji 12.5

- **Mapa w oknie programu** — mapa kierunków (kliny i stopnie, numery PRG, budynki) w prawym panelu okna „Sprawdź i zmień nazwy”, zamiast w przeglądarce. Podkład: mapa ulic Esri (domyślnie), OpenStreetMap, zdjęcie lotnicze, ortofotomapa i mapa topograficzna z Geoportalu; nakładki: numery PRG, budynki i działki EGiB. Przełącznik „Grupa / Trasa”.
- **Prawy panel z zakładkami** Podgląd | Mapa | Informacje | Tabela — zwija się jednym kliknięciem i sam, gdy okno jest węższe niż ok. 1280 punktów.
- **Informacje o pliku** — EXIF, IPTC i XMP w zwijanych sekcjach (Plik, Aparat, Parametry zdjęcia, Lokalizacja, Autor i opis), „Kopiuj wszystko”.
- **Tabela** — podgląd zakładki „Dokumentacja zdjęciowa” na żywo, bez otwierania Excela.
- **Jeden przycisk „✔ Zatwierdź i zmień nazwy”** — zatwierdza wybrane adresy, zmienia nazwy i zapisuje Excela. Gdy Excel blokuje plik, pojawia się ostrzeżenie, a zapis ponawia się sam po zamknięciu pliku.
- **Symbole stanu przy grupach**: ○ bez adresu, ✎ wybrany, ✔ zatwierdzony, ● nazwy zmienione. Pod datą zdjęcia — aplikacja aparatu (jeśli telefon ją zapisał).
- **Mapa trasy po dniach** — zdjęcia z kilku dni w jednym folderze nie plączą się: każdy dzień to osobna trasa, domyślnie widać ostatni, inne włącza się w legendzie. **Podsumowanie dnia**: czas w terenie, km pieszo i tempo, zdjęcia na godzinę, udokumentowane budynki.
- **Przejazdy** (szybciej niż marsz, np. samochodem w drugi rejon) rysowane kropkami i nie liczone do km pieszo.
- **Trasa GPX z zegarka mądrzej pomaga w adresach** — program sam wyrównuje różnicę zegarów zegarka i telefonu, a gdy pozycja z telefonu jest stara albo różni się od zegarka o ponad 30 m, podsuwa adres z trasy GPX i zostawia grupę do sprawdzenia.
- Czytelne nagłówki w oknie „Statystyki aparatów”.

## Najważniejsze w wersji 12.4

- **Uporządkowane okno sprawdzania** — „Zatwierdź adres” i „Użyj nazwy obszaru” stoją przy polach adresu i działają zawsze tak samo (adres z propozycji, z mapy czy wpisany); pasek „Adres dla grupy” pokazuje, skąd jest adres, i nową nazwę.
- **Poprawianie zatwierdzonych adresów** — „Zmień adres” dla pojedynczych zdjęć albo kilku grup naraz (Ctrl/Shift, także nie obok siebie); ptaszek można zdjąć także w zatwierdzonej grupie.
- **Nowe nazwy widać od razu** — po zatwierdzeniu zdjęcie pokazuje nową nazwę, a po „Zmień nazwy plików” zostaje widoczne w sekcji „Zmienione nazwy”.
- **Notatka** do zdjęć — widoczna przy zdjęciu, w kolumnie „Notatka” w Excelu listy i opcjonalnie w nazwie pliku.
- **Czytelna dolna belka** — pod listą grup to, co dotyczy wszystkich grup; w ramce „Zmień nazwy plików” (dawniej „Wykonaj”) i „Cofnij ostatnie”; w rogu „Zapisz Excel”, „Otwórz Excel” (zapisuje i od razu otwiera plik) i „Mapa trasy”.
- **Trasa z zegarka lub telefonu (GPX)** w osobnym bloku — kilka tras na liście wyboru („Wszystkie trasy” albo jeden plik); pod blokami stan listy budynków („✔ 12 · ◐ 3 · ✖ 25 z 40”) i tras („2 pliki · 14,2 km · 08:05–13:40”).

## Najważniejsze w wersji 12.3

- **Zakładka „Dokumentacja zdjęciowa” w Excelu listy** — zapisuje się sama po każdej zmianie nazw: stan każdego budynku (✔ / ◐ / ✖), data i liczba zdjęć, Twoje uwagi. Pierwsza zakładka (dla QGIS-a) zostaje bez zmian, przed zapisem powstaje kopia pliku. Przycisk „Otwórz listę” otwiera plik w Excelu.
- **Podpowiedzi adresu przy wpisywaniu** (najpierw budynki z listy z ✔ i ID, potem PRG) i **wybór adresu kliknięciem na mapie (przycisk „Wybierz na mapie / zobacz kierunki”)** — przydatne w piwnicach i klatkach, gdzie GPS się myli.
- **Kilka list obiektów naraz** (np. Braniewo i Olsztyn) — program sam wybiera listę według miejscowości ze zdjęć.
- **Filtr aparatów** przy sortowaniu według czasu (każdy telefon ma swoją trasę) i wygodniejszy układ okna: mieści się na ekranie 1280 × 720, zwykłe okna wyboru plików Windows.
- **Kolory stanów budynków na mapie trasy** — ✔ zielona kulka (udokumentowany), ◐ czerwona z zieloną obwódką (zdjęcia czekają na zapis), ✖ czerwona (brak zdjęcia); legenda, dymek po kliknięciu i przełącznik „przy trasie / wszystkie z listy”.
- **Kolorowy pasek przy zdjęciu** w oknie sprawdzania — ten sam kolor co wiązka i kropka zdjęcia na mapie wyboru adresu.
- **Informacja o nowej wersji** — raz na dobę program sprawdza na GitHubie, czy jest nowsze wydanie, i pokazuje link (niczego nie pobiera sam).

## Najważniejsze w wersji 12.1

- **Mapa trasy** — trasa każdego telefonu w kolejności czasu oraz **„co pominąłem”**: budynki z listy obiektów leżące przy trasie, które nie mają jeszcze zdjęcia.
- **Trasa GPX** (z telefonu lub zegarka) — podpowiedź pozycji dla zdjęć bez GPS albo z zamrożonym GPS.
- **Statystyki aparatów** — porównanie telefonów (celność GPS, wiek pozycji, zamrożony GPS, kompas), zbierane ze wszystkich analiz.
- **Jedna instalacja „GPS Renamer”** — kolejne wersje aktualizują program w tym samym folderze.

## Najważniejsze w wersji 12.0

- **Kierunek zdjęcia** z EXIF (kompas) — program wie, na który budynek patrzył aparat; mapa wyboru adresu z polem widzenia każdego zdjęcia.
- **Lista obiektów** z Excela lub CSV — oznaczenia „✔ lista”, „★ zalecany”, postęp prac między dniami i raport kompletności.
- **Zdjęcia z wnętrz** — wykrywanie zamrożonej pozycji GPS, podpowiedź z adresów zdjęć zrobionych tuż przed wejściem i tuż po wyjściu oraz ostrzeżenie dla zdjęć zrobionych w trakcie takiej serii.
- **Wygodniejsze zatwierdzanie** — sortowanie grup według adresu albo czasu (kolejność chodzenia po terenie), głosowanie zdjęć grupy, najwyżej 5 propozycji, obsługa z klawiatury, Ctrl/Shift przy zaznaczaniu, „Pokaż w folderze”.
- **Kraj w nazwie pliku** (opcja) i **Overpass „po obszarach”** z zapasowym serwerem i zapytaniem punktowym jako planem awaryjnym — mniej błędów 406/429/502.

## Instalacja

Wydanie udostępnia kod źródłowy. Instrukcja uruchomienia z kodu i zbudowania instalatora Windows x64 znajduje się w [docs/BUDOWANIE.md](docs/BUDOWANIE.md).

## Obsługa

Przycisk **Pomoc** i klawisz **F1** otwierają [instrukcję obsługi](docs/POMOC.md), dostępną także bez internetu.

1. Wskaż zdjęcia JPG/JPEG i rozpocznij analizę. Przed zmianą nazw wykonaj kopię folderu.
2. W oknie **Sprawdź i zmień nazwy** wybierz propozycje adresów (myszą, klawiszami 1–5 i Enter albo kliknięciem na mapie w prawym panelu).
3. Kliknij **✔ Zatwierdź i zmień nazwy** (w ramce po prawej stronie dolnej belki). Po jednym potwierdzeniu program zatwierdza wybrane adresy, zmienia nazwy plików i zapisuje Excela listy.
4. **Cofnij ostatnie** cofa decyzję adresową albo przywraca poprzednie nazwy z ostatniej transakcji. Zachowaj plik `GPS_Renamer_dziennik_zmian.json` w folderze zdjęć.

Folder `GPS_Renamer_Dane` zawiera dane robocze, m.in. wyniki i pamięć podręczną. Raport XLSX oraz dziennik mogą ujawniać nazwy zdjęć, lokalizacje i adresy. Aplikacja zapamiętuje ustawienia w `%APPDATA%\GPS_Renamer\settings.json`, a projekty list obiektów w `%LOCALAPPDATA%\GPS_Renamer\Projekty`.

## PRG i połączenia sieciowe

- Do analizy offline aplikacja używa baz PRG. Wspólne bazy `prg-<TERYT>.sqlite` trafiają do `%ProgramData%\GPS Renamer\PRG`, gdy katalog istnieje; w przeciwnym razie do `%LOCALAPPDATA%\GPS Renamer\PRG`. Wspólne bazy pozostają po deinstalacji.
- Przy braku bazy dla potrzebnego województwa aplikacja może pobrać paczkę z GUGiK, także przy wyłączonym geokodowaniu online. Pobieranie ujawnia serwerowi kod regionu; dopasowanie adresów odbywa się na komputerze.
- **Geokodowanie online** jest domyślnie wyłączone. Po potwierdzeniu aplikacja wysyła współrzędne lub obszar zapytania do Nominatim i Overpass. Mapy (OSM, Geoportal, mapa wyboru adresu) otwierane ręcznie przekazują współrzędne lub obszar niezależnie od przełącznika. Pliki zdjęć nie są nigdzie wysyłane.
- Publiczny Nominatim ma ograniczenia dla geokodowania wsadowego. © OpenStreetMap contributors, ODbL. [Polityka Nominatim](https://operations.osmfoundation.org/policies/nominatim/) · [Atrybucja OSM](https://www.openstreetmap.org/copyright).

[Źródła danych i licencje zależności](docs/ZRODLA_I_ZALEZNOSCI.md) · [Opis poprzedniego wydania 11.0](docs/WYDANIE_11.0.md)

## Autorzy

- **Rafał Kotyła** — kierownik projektu: pomysł, wymagania, testy w terenie i decyzje o kierunku rozwoju.
- **Programiści — sztuczna inteligencja:**
  - **ChatGPT (OpenAI)** napisał pierwsze wersje programu; obecnie kompiluje program i instalator dla Windows.
  - **Claude (Anthropic)** — od wersji 12 główny programista: istotny rozwój programu (kierunek zdjęcia, lista obiektów, zdjęcia z wnętrz, trasy, statystyki aparatów, nowa obsługa okna sprawdzania).

## Licencja

Kod własny programu jest udostępniony na [licencji GNU GPL v3](LICENSE) lub (według wyboru) dowolnej późniejszej wersji. Wersje do 11.0 włącznie zostały wydane na licencji MIT i ta licencja nadal ich dotyczy. Biblioteki i dane podlegają warunkom opisanym w dokumentacji źródeł i zależności.

Copyright © 2026 Rafał Kotyła
