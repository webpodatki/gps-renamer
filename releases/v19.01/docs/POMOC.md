# GPS Renamer 19.01 — przewodnik

**Zdjęcia, trasy i wspomnienia z wycieczek**

Program ma dwa tryby — przełącznik **Wycieczki | Teren** jest na górnym pasku:
- **Wycieczki** — opisany niżej w części „Tryb Wycieczki” (nowość 17.0),
- **Teren** — inwentaryzacja budynków; reszta przewodnika (od „Pierwsze 5 minut”) dotyczy tego trybu.

---

## Planowanie wycieczki (18.0)

1. W trybie **Wycieczki** kliknij u góry **🗺 Zaplanuj wycieczkę**.
2. Za pierwszym razem wpisz darmowy klucz: **Więcej › Klucze serwisów tras…** Bez klucza możesz rysować tylko prostą linią. Klucz Mapy.com zdobędziesz tak:
   1. Otwórz https://developer.mapy.com/ i zaloguj się albo załóż konto.
   2. W **My projects** kliknij **CREATE NEW PROJECT**, wpisz nazwę (np. „GPS Renamer – planowanie”), taryfa **Basic** (darmowa; płatnego zużycia nie włączaj).
   3. Otwórz projekt i w ramce **API keys** kliknij zieloną ikonę kopiowania.
   4. W programie wklej klucz (Ctrl+V) w pole **Klucz Mapy.com** i kliknij **Zapisz**.
   Klucz openrouteservice (nawierzchnie, niewymagany): https://account.heigit.org/manage/key. **Pełna instrukcja krok po kroku jest w pomocy okna planowania (F1 albo przycisk „Pomoc” w tym oknie). Jest tam też przegląd wszystkich kont i kluczy w programie: Mapy.com, openrouteservice, Intervals.icu, Polar Flow oraz Strava bez klucza.**
3. Program zapyta, jaką podróż planujesz: **Pieszo**, **Szybki marsz**, **Rower górski**, **Cross / gravel**, **Rower szosowy** albo **Samochód**.
4. Klikaj na mapie: pierwszy punkt to start (A), ostatni meta (B). Możesz też wpisać nazwę w polu **Szukaj miejsca**.
5. Popraw trasę: przeciągnij punkt; kliknij na linii, by dodać punkt pośredni i go przeciągnąć; prawy klik na punkcie — nazwa, prosta linia, usuń. Kolejność zmienisz przeciągając punkty na liście.
6. Odcinek bez drogi: włącz **Prostą linią** nad mapą (żółta przerywana linia).
7. Ustaw **dzień i godzinę wyjścia** — zobaczysz godzinę powrotu, zachód słońca i pogodę.
8. **📍 Co warto zobaczyć**: zabytki, stacje, pomniki przyrody i punkty widokowe przy trasie. Klik w znaczek dodaje miejsce do trasy. **Przebieg trasy** pokazuje główne miejscowości z godziną, a po zaznaczeniu „Szczegóły” także mniejsze miejscowości, podjazdy i skręty. **🌦 Pogoda** nad mapą pokazuje temperaturę, opady i wiatr (w twarz albo w plecy) na godzinę przejścia. PDF możesz zapisać jako checklistę.
9. **Zapisz jako planowaną** (na listę wycieczek), **GPX na zegarek** albo **Więcej › Zapisz PDF planu**.
10. Po wycieczce: prawy przycisk na prawdziwej wycieczce › **Porównaj z planem**.

Gotowy ślad od znajomego: **Więcej › Otwórz GPX do poprawki**.

## Konta i klucze w programie, krok po kroku (18.0)

| Serwis | Do czego | Czy potrzebny | Gdzie wpisać |
| --- | --- | --- | --- |
| **Mapy.com** | trasy po drogach i szlakach w planowaniu | polecany do planowania | Zaplanuj wycieczkę › Więcej › Klucze serwisów tras |
| **openrouteservice** | nawierzchnie, zapasowy silnik tras | nie | jak wyżej |
| **Intervals.icu** | pobieranie tras z zegarka (Garmin, Polar, Suunto, Coros, Wahoo, Huawei, Amazfit) i opis wycieczki do dziennika | tylko jeśli chcesz trasy z konta | Wycieczki › Polar · Intervals (konto), karta Intervals.icu |
| **Polar Flow** | pobieranie tras prosto z konta Polar | tylko dla zegarków Polar | jak wyżej, karta Polar Flow |
| Strava, Garmin, Google | trasy z archiwum ZIP (eksport konta) | **bez klucza** | Dodaj wycieczkę › Strava / Garmin / Google (ZIP) |
| Pogoda, szukanie miejsc, ciekawe miejsca, nazwy miejsc (PRNG), adresy (PRG), mapy | | **bez klucza** | działa samo |

###  Intervals.icu krok po kroku
1. Załóż konto na **https://intervals.icu/** i połącz w nim swój zegarek (Settings › Connections: Garmin, Polar, Suunto, Coros…). Treningi przesłane do Intervals ze Stravy nie są dostępne dla innych programów.
2. Wejdź w **https://intervals.icu/settings**, przewiń do **Developer Settings**.
3. Skopiuj **Athlete ID** (numer zawodnika, np. `i123456`) i kliknij **Generate** (albo skopiuj) przy **API Key**.
4. W programie: tryb **Wycieczki** › **Polar · Intervals (konto)** › karta **Intervals.icu** › wklej numer zawodnika i klucz API › **Zapisz**.
5. Wybierz okres od–do i kliknij **Pobierz trasy**.

###  Polar Flow krok po kroku
1. Wejdź na **https://admin.polaraccesslink.com/** i zaloguj się kontem Polar Flow.
2. Utwórz nowego klienta (**Create client**). Nazwa dowolna, np. „GPS Renamer”. Jako **adres zwrotny** (redirect URL / callback) wpisz dokładnie: `http://localhost:5000/oauth2_callback`
3. Skopiuj **Client ID** i **Client secret**.
4. W programie: **Polar · Intervals (konto)** › karta **Polar Flow** › wklej oba › **Połącz**. Otworzy się przeglądarka. Zaloguj się do Polar Flow i zezwól na dostęp.
5. **Pobierz trasy.** Polar udostępnia treningi z ostatnich 30 dni, wgrane po połączeniu konta.

###  Strava (bez klucza)
Dostęp Stravy dla programów jest płatny, dlatego program czyta archiwum: na stronie Strava › Ustawienia › Moje konto › **Pobierz lub usuń konto** › **Poproś o archiwum**. Po e-mailu pobierz ZIP i w programie wybierz **Strava (archiwum ZIP)**.

Wszystkie klucze i hasła są zapisane tylko na tym komputerze i zaszyfrowane. **Rozłącz** w oknie konta usuwa je z komputera.

Klucze Mapy.com i openrouteservice (planowanie) krok po kroku: F1 w oknie **Zaplanuj wycieczkę**.

## Tryb Wycieczki (17.0)

### Pierwsza wycieczka krok po kroku
Przy pierwszym uruchomieniu prowadzi Cię kreator **Pierwsze kroki** (można go otworzyć ponownie przyciskiem u góry): wybierasz tryb, wskazujesz foldery ze zdjęciami i źródło tras. Bez kreatora:

1. Kliknij **Foldery ze zdjęciami** (u góry) i wskaż foldery, do których trafiają zdjęcia z aparatu i telefonu. Wystarczy raz.
2. Dodaj wycieczkę jednym z przycisków po lewej:
   - **Strava (archiwum ZIP)** — w Stravie: Ustawienia › Moje konto › Pobierz lub usuń konto › „Poproś o archiwum”; pobrany ZIP wskaż tutaj. Przy dużym archiwum zaznaczasz w oknie Historii wycieczki do dodania.
   - **Polar · Intervals (konto)** — połączenie z kontem jak w 16.1 (pobrane trasy od razu stają się wycieczkami).
   - **Garmin / Google (ZIP)** — eksport konta Garmin Connect albo Google Takeout (Fit).
   - **Plik trasy GPX, FIT, TCX…** — pojedynczy plik z zegarka albo aplikacji.
   - **Wycieczka ze zdjęć…** — gdy nie masz zegarka: wybierz dzień, w którym telefon zrobił zdjęcia z GPS (albo wskaż zdjęcia); linia przerywana pokaże kolejność zdjęć.
3. Zaznacz wycieczkę na liście i kliknij **Dodaj zdjęcia z tej wycieczki**. Program weźmie zdjęcia z czasu wycieczki ±2 godziny.
4. Sprawdź kropki na mapie. Jeśli zdjęcie stoi w złym miejscu, **złap kropkę myszką i upuść na trasie** tam, gdzie je zrobiłeś. Pasek na dole pyta, czy przesunąć tak samo **wszystkie zdjęcia z tego aparatu** (zegar aparatu się spieszył); **Cofnij** wraca do poprzedniego miejsca.
   - **Aparat bez GPS (np. lustrzanka):** wystarczy trasa nagrana telefonem albo zegarkiem w czasie wycieczki, z zapisanymi godzinami. Program łączy ją z godziną zrobienia zdjęcia. Położenie widać w programie, w nazwie pliku i w eksporcie KML/GPX; w samym zdjęciu nie jest zapisywane. Zdjęcia muszą być w formacie JPG (plik RAW obok, o tej samej nazwie, dostanie tę samą nową nazwę).
5. Zaznacz najładniejsze zdjęcia gwiazdką (**☆ Ulubione** albo klawisz **U**) — będą okładką wycieczki.
6. Kliknij **Zatwierdź i nadaj nazwy**. Program poszuka nazw miejsc (chwilę to trwa przy pierwszej wycieczce w nowej okolicy) i pokaże podgląd: stara nazwa → nowa. **Zmień nazwy** — gotowe. **Cofnij nazwy** przywraca poprzednie.

### Zegar aparatu
**Więcej ▾ › Zegar aparatu…** — gdy zegar aparatu spieszył się albo spóźniał, zdjęcia stoją w złych miejscach trasy.

1. Znajdź zdjęcie, o którym wiesz, gdzie powstało, i sprawdź, o ile minut jest za wcześnie albo za późno na trasie.
2. Wpisz tę liczbę przy nazwie aparatu. **Plus** przesuwa zdjęcia dalej na trasie, **minus** wstecz. Zakres to 24 godziny w obie strony, więc poprawisz też złą strefę czasową (np. +60 min).
3. Kliknij **OK** i sprawdź kropki na mapie.

**Wycieczka w innej strefie czasowej** (np. Madera, Litwa): przy dodawaniu zdjęć bez GPS program sam zapyta, czy zegar aparatu pokazywał czas miejsca wycieczki, czy czas z domu. Jeśli nie pamiętasz, wybierz cokolwiek i sprawdź kropki na mapie; poprawisz to tutaj.

Szybciej: przeciągnij jedno zdjęcie na właściwe miejsce i wybierz przesunięcie wszystkich z tego aparatu.

### Ustawienia Wycieczek
**⚙ Ustawienia** w trybie Wycieczki:

- **Źródła tras** — połączenie z Intervals.icu i Polar Flow oraz wczytanie archiwum ZIP (Strava, Garmin, Google) albo pliku trasy.
- **Foldery ze zdjęciami** — tu program szuka zdjęć z wycieczki, także w podfolderach.
- **Nazwy plików i opis** — szukanie nazw miejsc w internecie, aparat w nazwie, zapis ulubionych w zdjęciu, wysyłanie opisu do Intervals.icu.
- **Dane zagraniczne…** — adresy i nazwy miejsc poza Polską (patrz „Zdjęcia z zagranicy”).
- **Pierwsze kroki (kreator)…** — prowadzi przez ustawienia od początku.

### Mapa i szlaki
Przycisk warstw w prawym górnym rogu mapy: podkłady (OpenStreetMap, **Mapa rowerowa CyclOSM**, mapa turystyczna, zdjęcie lotnicze, ortofotomapa) i nakładki **Szlaki rowerowe** oraz **Szlaki piesze** z całej Polski (OpenStreetMap, waymarkedtrails.org). Mapy potrzebują internetu.

### Nazwy
`Data - Miejscowość - Miejsce - 001.jpg`, np. `2026-08-14 - Wetlina - Połonina Wetlińska - 001.jpg`. Miejsce pochodzi z urzędowego rejestru nazw geograficznych (PRNG, Geoportal: szczyty, przełęcze, jeziora, polany…), a gdy go brak — z OpenStreetMap. W górach, z dala od wsi, nazwa ma samo miejsce. Zdjęcie bez miejsca (poza trasą, bez GPS) dostaje „Bez miejsca” — lepiej przeciągnij je na trasę. W podglądzie możesz dodać **aparat** do nazwy (przydaje się, gdy zdjęcia są z telefonu i z aparatu). Pole **Zapisz w zdjęciu ulubione i oryginalną nazwę pliku** zapisuje 5 gwiazdek (widać w Eksploratorze Windows) i pierwotną nazwę pliku w danych XMP zdjęcia.

### Więcej ▾ (przy wycieczce)
- **Dodaj zdjęcia z dysku…** — zdjęcia spoza folderów ze zdjęciami.
- **Zegar aparatu…** — przesuń wszystkie zdjęcia danego aparatu o kilka minut.
- **Zakres dat wycieczki…** — np. wycieczka wielodniowa albo zdjęcia przed włączeniem zegarka.
- **Zmień nazwę wycieczki…** — domyślnie „14.08.2026 · Połonina Wetlińska”.
- **Eksport: KML i GPX** — trasa i pinezki zdjęć do Google Earth, „Moich map” Google, Mapy.com, QGIS.
- **Opis → Intervals.icu** — dopisuje do aktywności liczbę zdjęć, ulubione i miejsca po kolei.
- **Usuń zdjęcie z wycieczki** (plik zostaje na dysku).

Kilka wycieczek (zaznacz z Ctrl) › prawy przycisk › **Połącz w jedną wycieczkę** — np. trzy dni w Bieszczadach. Tam też **Usuń z listy** (pliki zostają).

Kropka z przerywaną czerwoną obwódką i „?” na miniaturze = **niepewne miejsce** (dziura w śladzie albo zdjęcie poza trasą).

---

## Tryb Teren

GPS Renamer zamienia nazwy w rodzaju `IMG_20261126_100015.jpg` na nazwy, które mówią, *gdzie* i *kiedy* zrobiono zdjęcie:

> `Braniewo - 700-lecia - 39 - fid 4127 - Canon EOS R6 - 2026-11-26 - 10-00 - 001.jpg`

Program sam czyta współrzędne GPS ze zdjęć, szuka adresów w urzędowej bazie punktów adresowych (PRG) — bez internetu — i proponuje adres dla każdej grupy zdjęć. Ty tylko sprawdzasz i zatwierdzasz. Wszystko da się cofnąć.

Pełna lista funkcji: [FUNKCJE.md](FUNKCJE.md).

---

## Pierwsze 5 minut

Ekran główny ma trzy kafelki i jeden duży przycisk. Tak wygląda cała praca:

1. **Zdjęcia → Wybierz zdjęcia…** — wskaż pliki JPG albo **Cały folder…**. Kafelek pokaże, ile zdjęć wybrano, a po analizie: ile ma GPS, ile nie ma i z ilu aparatów pochodzą.
2. *(opcjonalnie)* **Trasy** — jeśli nosiłeś zegarek albo nagrywałeś trasę w telefonie, wczytaj plik **GPX lub FIT**. Pomoże przy zdjęciach bez GPS i z „zamrożonym” GPS.
   *(opcjonalnie)* **Lista budynków** — jeśli dokumentujesz konkretne budynki, wczytaj ich listę z Excela. Program będzie podpowiadał budynki z listy, dopisze **fid** do nazwy i sam prowadzi zakładkę z postępem w Excelu.
3. **Uruchom analizę.** Widzisz procent, nazwę etapu i sześć liczb (zdjęcia, z GPS, bez GPS, lokalizacje, z propozycją, do sprawdzenia). Po analizie samo otwiera się okno **Sprawdź i zmień nazwy**.

W oknie Sprawdź przechodzisz grupy po kolei: **klik w propozycję → ✔ Zatwierdź grupę** (albo Enter). Na koniec jeden przycisk **Zmień nazwy i zapisz Excel**. Gotowe.

Pod kafelkami widać **przykładową nazwę** według Twoich ustawień i krótki pasek parametrów, np. „Promień 25 m · PRG offline · Online wyłączone · zmień ⚙”.

> **Dobra rada na początek:** pierwszy raz spróbuj na kopii kilkunastu zdjęć. Zobaczysz, jak program myśli, a w razie czego **↶ Cofnij** przywraca stare nazwy.

---

## Ekran główny

| Element | Do czego służy |
|---|---|
| **⇄ Zmień kolejność w nazwach** (15.1) | Przestawia części nazw, które program już nadał, np. datę na początek — bez ponownej analizy. Patrz niżej. |
| **Ustawienia nazwy i wyszukiwania** | Kolejność i pola nazwy, promień, geokodowanie online, folder z trasami. |
| **Statystyki aparatów** | Porównanie celności GPS Twoich telefonów i aparatów (zbierane ze wszystkich analiz). |
| **Pomoc** (F1) | Ten przewodnik. **F1** albo przycisk **Pomoc** działa też w pozostałych oknach i otwiera od razu właściwy rozdział. |
| Kafelek **Zdjęcia** | Wybierz zdjęcia… (pliki albo cały folder), Otwórz folder (Eksplorator). |
| Kafelek **Trasy** | Wczytaj trasę / plan…, **Wybierz trasy…** (kolekcje, ✔ trasy, kolor śladu), wybór trasy (gdy jest kilka), **×** odłącza. |
| Kafelek **Lista budynków** | Wczytaj…, Otwórz w Excelu, stan ✔ ◐ ✖, wybór listy (gdy jest kilka), **×** odłącza. |
| **Uruchom analizę** | Jeden przycisk na całą analizę. W trakcie: **Wstrzymaj** i **Zatrzymaj**. |
| **Sprawdź i zmień nazwy →** | Pojawia się po analizie (gdy okno nie otworzyło się samo albo zostało zamknięte). |
| **▸ Szczegóły** | Pełne podsumowanie analizy (wąska kolumna) i komunikaty programu. Domyślnie schowane. |
| **Ostatnie prace** | Pod „Szczegółami”: ostatnie foldery (do 10; widać tyle, ile zmieści ekran, co najmniej 3) (data, liczba zdjęć, ile już zapisano, lista budynków). **Kontynuuj** wczytuje folder, listę, trasy i ustawienia nazwy, sam uruchamia analizę (z pamięci podręcznej — chwila) i otwiera okno Sprawdź na grupie, przy której przerwano pracę. **✕** usuwa wpis z listy, a zdjęcia i zapisana praca zostają na dysku. Wybrane, ale jeszcze niezatwierdzone adresy (✎) też wracają. |
| **Utwórz raport** | Raport w Excelu dla klienta (wyniki i kontrola lokalizacji). |
| **Wyczyść cache** | Czyści pamięć podręczną adresów w folderze zdjęć i pobrane obszary OpenStreetMap. |

Przyciski, które nie mają jeszcze danych (np. **Otwórz w Excelu** bez listy), są wyszarzone.

---

## Okno „Sprawdź i zmień nazwy”

Okno ma trzy kolumny: **lista grup** (ok. 23% szerokości), **zdjęcia grupy** (ok. 32%) i **mapa** (ok. 45%). Granice przesuwasz suwakami — program zapamięta Twoje proporcje i zachowa je przy zmianie rozmiaru okna. Na wąskim ekranie prawy panel zwija się do paska z symbolami (▣ ⌖ ⓘ ▦). Dwuklik w belkę okna — pełny ekran.

### Góra okna

- **✔ Dane › ② Sprawdź › ③ Gotowe** — gdzie jesteś. Klik w **Dane** wraca do ekranu głównego, w **Gotowe** — pokazuje gotowe grupy.
- **Lista: 27/698** — ile budynków z listy już udokumentowano.
- **Zatwierdzone 3 z 9 grup · 31 z 48 zdjęć** z paskiem postępu. Te liczby zgadzają się z filtrem **Gotowe** (zatwierdzone ✔ + zapisane ●); pominięte zdjęcia nie są liczone.

### Kolory — jedna paleta w całym programie

| Znak | Kolor | Znaczy |
|---|---|---|
| ○ | szary | bez adresu — jeszcze nic nie wybrano |
| ● | bursztyn | wymaga decyzji (filtr „Decyzja”, żółty baner z powodem) |
| ✎ ● | niebieski | adres **wybrany**, jeszcze niezatwierdzony; niebieska ramka = najlepsza propozycja programu |
| ✔ | zielony | **zatwierdzony** — czeka na zmianę nazwy |
| ● | fiolet | **zapisany** — nazwa pliku już zmieniona |

Te same kolory są na liście grup, na mapie, w legendach i w Excelu. Zieleń zawsze oznacza tylko „zatwierdzone”.

### Lewa kolumna — lista grup

- **Szukaj ulicy lub pliku** — filtruje listę.
- **Sortuj: Adres / Czas.** „Czas” układa grupy w kolejności chodzenia po terenie i dzieli je na **bloki trasy**: nagłówek „Blok 2 · 11:05–11:40 · 0,8 km”. Skok o **300 m lub więcej** między kolejnymi zdjęciami (np. przejazd w inny rejon) zaczyna nowy blok — wtedy nagłówek mówi „skok 1,2 km”.
- Przy „Czas” i kilku aparatach — **filtr aparatów** (marka, model, kropka w kolorze trasy). Wybrany aparat pokazuje tylko swoje zdjęcia: budynek sfotografowany dwoma telefonami ma wtedy dwie osobne grupy.
- **Filtry z liczbami: Decyzja · Pewne · Gotowe · Pominięte.** Klik pokazuje tylko tę sekcję, drugi klik — wszystko.
- Pod listą legenda kolorów.

### Środkowa kolumna — zdjęcia grupy

1. **Baner** (żółty) mówi, dlaczego program nie jest pewny, np. „trzy adresy w podobnej odległości (27–29 m), kierunek kadru wskazuje 39”.
2. **Propozycje adresów** — każda z numerem budynku, fid (gdy budynek jest na liście) i źródłem: „z listy ✔ · 27 m · 4/4 zdj.” albo „PRG · 29 m”. Najlepsza ma **niebieską ramkę**. Nad propozycjami widać, kogo dotyczy klik: „dla całej grupy” albo „dla podświetlonych: 2 z 4 · Esc = cała grupa”.
3. **Zdjęcia** z kolorowym paskiem (ten sam kolor co klin zdjęcia na mapie). Po wybraniu adresu pod nazwą pojawia się niebieskie **✎** z nową nazwą pliku. **Pomiń** odkłada zdjęcie do „Pominięte”.
4. **Pola adresu** Miejscowość / Ulica / Numer z podpowiedziami (najpierw budynki z listy, potem PRG w okolicy), obok **✔ Zatwierdź grupę** i **Nazwa obszaru** (np. „Jezioro Drwęckie” zamiast ulicy).
5. **Notatka** (np. „Szafka uszkodzona”) — trafia do Excela; z zaznaczonym **do nazwy pliku** także do nazwy.
   - **Rodzaj** (16.0): pastylki **Usterka** (czerwona), **Uwaga** (żółta), **Do zrobienia** (niebieska), **Informacja** (szara); drugi klik zdejmuje rodzaj. Kolor widać przy zdjęciu.
   - **Notatka w pliku zdjęcia** (16.0): program wpisuje „Rodzaj: notatka” do nagłówków JPG — **IPTC** (opis i słowa kluczowe; IrfanView: Obraz › Informacje › IPTC), **EXIF** (Eksplorator Windows: Właściwości › Szczegóły › Komentarze), **XMP** (Lightroom, telefony) i komentarz JPG. Obraz, jakość i GPS się nie zmieniają; cofanie zmiany nazw działa dalej. Wyłączysz to w **Ustawienia › Nazwa** („Zapisuj notatki w plikach zdjęć”).
   - **✎ Oznacz na zdjęciu** (16.0): strzałka, kółko, prostokąt i podpis (kolor czerwony, żółty, biały; **↶ Cofnij**). Zapis tworzy kopię `GPS_Renamer_Dane\Oznaczone\<nazwa>_oznaczone.jpg` z GPS oryginału — oryginał zostaje bez zmian. Kopia trafia do raportu PDF i do dymka w QGIS.
   - **Sortuj: Wydarzenia** (16.0): lista tylko grup z notatkami, po kolei w czasie, z rodzajem i treścią notatki (wyszukiwanie obejmuje też notatki).
6. Na dole: **Adres dla grupy … · źródło · fid** i **Nowa nazwa**.

**Jak pracować z grupą:**

- **Podświetl** zdjęcia, których dotyczy wybór: klik, Ctrl + klik (dokłada), Shift + klik (zakres), Ctrl + A (wszystkie). Bez podświetlenia wybór dotyczy całej grupy.
- **Kliknij propozycję** — adres dostają podświetlone zdjęcia (✎), a podświetlenie od razu się zwalnia, więc kolejny klik nie zmieni ich przez pomyłkę. Następny klik bez podświetlenia trafia tylko do zdjęć, które jeszcze nie mają adresu. Grupę można podzielić na kilka adresów: każdy dostaje inny kolor paska. Żeby zmienić adres już przypisanego zdjęcia, podświetl je ponownie.
- **✔ Zatwierdź grupę** (Enter) — zdjęcia z adresem przechodzą do „Gotowe”, lista idzie do **następnej** grupy.
- Prawy przycisk myszy na zdjęciu: Pokaż w folderze, Usuń przypisany adres, Wróć do sprawdzenia.

### Oznacz na zdjęciu
1. Wybierz narzędzie: strzałka, kółko, prostokąt albo **T Podpis**, i kolor.
2. Przeciągnij myszą po zdjęciu. Podpis wstawiasz kliknięciem w wybranym miejscu.
3. **↶ Cofnij** usuwa ostatni znak.
4. **Zapisz oznaczone zdjęcie** tworzy kopię w `GPS_Renamer_Dane\Oznaczone`. Oryginał zostaje bez zmian.

### Prawy panel — Podgląd · Mapa · Informacje · Tabela

- **Podgląd** — duże zdjęcie; przełącznik **Dopasuj / 100%** (przy 100% przewijasz zdjęcie). Klik — powiększenie w osobnym oknie.
- **Mapa** — zdjęcia grupy (kropka = miejsce, klin = kierunek aparatu), propozycje i budynki z listy z **fid na etykiecie**. Mapa sama przybliża się do podświetlonych zdjęć (ok. 40 m dookoła). Klik w klin podświetla zdjęcie na liście, klik w budynek → **Wybierz ten budynek**. Pod mapą: **Grupa**, **Trasa** (cała trasa każdego aparatu, trasy GPX/FIT i budynki z listy; przy włączonej Trasie klik w grupę na liście przybliża mapę do jej zdjęć), **Duża ↗** (ta sama mapa na cały ekran przeglądarki), **OSM ↗** i **Geoportal ↗** — otwiera mapy.geoportal.gov.pl w przeglądarce dokładnie w miejscu zdjęcia.
- **Informacje** — dane zapisane w zdjęciu (EXIF, IPTC, XMP); **Kopiuj wszystko**.
- **Tabela** — zakładka „Dokumentacja zdjęciowa” tak, jak będzie w Excelu.

### Dolna belka

Przyciski stoją równo z kolumnami:

- pod listą grup: **Wybierz najbliższe** (każde zdjęcie dostaje najbliższy adres ✎ — zostaje tylko przejrzeć) i **Zatwierdź pewne · N**;
- pod zdjęciami: **Zmień nazwy i zapisz Excel · N zdjęć**, **↶ Cofnij · N**, **Otwórz Excel**, **QGIS** i **Raport PDF** (opis niżej: „QGIS i raport PDF”).

„Zmień nazwy i zapisz Excel” pokazuje jedną listę do potwierdzenia, zatwierdza wybrane adresy (✎) we wszystkich grupach, zmienia nazwy i od razu zapisuje Excel listy (gdy lista jest wczytana).

### Klawisze

| Klawisz | Działanie |
|---|---|
| **Enter** | ✔ Zatwierdź grupę (poza polami tekstowymi) |
| **1–5** | wybór propozycji adresu |
| **↑ ↓** | poprzednia / następna grupa |
| **← →** | poprzednie / następne zdjęcie |
| **Ctrl + A** | podświetl wszystkie zdjęcia grupy |
| **Esc** | bez podświetlenia (cała grupa) |
| **F3** | następna grupa, która wymaga decyzji (też link „Następna do decyzji ›” nad listą) |
| **Delete** | Pomiń |
| **Ctrl + Enter** | zatwierdź także z pola tekstowego |
| **F1** | Pomoc |

---

## Zdjęcia z zagranicy

Wrzucasz zdjęcia jak zwykle i klikasz **Uruchom analizę**. Program sam rozpoznaje kraj i pobiera dane tylko dla okolic zdjęć. Pierwszy raz może to potrwać 1–2 minuty, bo program pobiera też spis zbioru. Dane zostają na dysku, więc następnym razem internet nie jest potrzebny.

**Co zobaczysz w propozycjach**
- **REJESTR** — adres z numerem z rejestru państwowego.
- **ULICA**, **JEZIORO**, **SZCZYT**, **PARK**… — najbliższa nazwa z odległością, gdy w pobliżu nie ma numeru domu.
- **OSM ≈** — adres z OpenStreetMap, tylko przy włączonym „Geokodowaniu online” i braku adresu w rejestrze.

**Wybierz najbliższe** wybiera za granicą także samą nazwę ulicy albo miejsca, gdy nie ma numeru domu. Przed zatwierdzeniem możesz ją zmienić.

Przycisk **Mapy.com ↗** otwiera miejsce zdjęcia w przeglądarce. Możesz tam sprawdzić numer domu i wpisać go ręcznie.

**Okno „Dane zagraniczne”** otworzysz w Ustawieniach (zakładka **Wyszukiwanie**) albo w ustawieniach Wycieczek.
1. Zaznacz kraj: **adresy**, **nazwy** albo jedno i drugie.
2. Na dole zobaczysz, ile program pobierze, ile to zajmie na dysku i ile masz wolnego miejsca.
3. Kliknij **Pobierz**. Cały kraj przydaje się do pracy bez internetu; zwykle wystarczą same okolice zdjęć.
4. **Otwórz katalog** pokazuje pobrane pliki. **Usuń** zwalnia miejsce.

**Pisownia** miejscowości: miejscowa (Kaunas), polska (Kowno) albo obie. Działa od następnej analizy.

**Kraje bez rejestru adresów** (nazwy ulic i miejsc są, numerów domów nie ma): m.in. Szwecja, Wielka Brytania, Irlandia, Węgry, Rumunia, Bułgaria, Grecja, Ukraina oraz niemiecka Bawaria.

## Adresy w Polsce: odświeżanie danych (19.01)

Adresy w Polsce pochodzą z rejestru PRG. Program pobiera całe województwo, gdy pierwszy raz analizujesz zdjęcia z jego terenu. Nowe ulice i budynki pojawią się w programie dopiero po odświeżeniu danych.

1. Otwórz **Ustawienia › Wyszukiwanie › Adresy w Polsce…** (w Wycieczkach: **Ustawienia › Adresy w Polsce…**).
2. Kliknij **Sprawdź teraz**. Przy każdym województwie zobaczysz, z kiedy są dane i czy są nowsze.
3. Kliknij **Odśwież** przy województwie albo **Odśwież wszystkie nowsze**.
4. Uruchom analizę jeszcze raz, żeby użyć nowych adresów.

Stare dane działają, dopóki nowe nie są gotowe. Gdy przerwiesz pobieranie, nic się nie zmieni. Raz w miesiącu program sam sprawdza daty i informuje, że są nowsze dane. Niczego przy tym nie pobiera.

---

## Zdjęcia z lasu, pola i łąki

Gdy w pobliżu zdjęcia nie ma żadnego adresu (las, pole, nad jeziorem), program nie zostawia Cię z pustym oknem. W bloku „Propozycje adresów” pojawiają się **propozycje terenowe**:

| Propozycja | Skąd | Przykład w nazwie pliku |
|---|---|---|
| **Działka** | GUGiK (usługa ULDK), cała Polska | `Elbląg - obr. 12 - dz. 45-3 - …` albo na wsi `Nowina - dz. 17 - …` |
| **Las** | Bank Danych o Lasach (lasy państwowe i objęte planem) | `Elbląg - leśn. Bażyny - oddz. 123a - …` |
| **Obszar** | OpenStreetMap — nazwa lasu, parku, jeziora | `Elbląg - Lasy Komunalne Bażantarnia - …` |
| **Najbliższy adres** | PRG na Twoim dysku, z odległością | `Elbląg - Królewiecka - 160 - …` |

1. Przy włączonym **Geokodowaniu online** propozycje pojawiają się same. Bez niego kliknij **„Propozycje terenowe: działka, las, obszar (online)”**. Wysyłane są tylko współrzędne.
2. Kliknij propozycję — działa jak każdy adres (✎, potem „Zatwierdź grupę”). Pola mają podpisy **„Ulica / obręb / las”** i **„Nr / działka”**, więc możesz też wpisać działkę ręcznie, np. `obr. 12` i `dz. 45/3`.
3. Po wyborze Działki albo Lasu mapa sama włącza nakładkę **działek** albo **lasów** (oddziały i wydzielenia). W menu warstw mapy możesz je włączać też ręcznie.
4. Las miejski albo prywatny bez planu urządzenia może nie mieć oddziału — wtedy zostaje Działka i Obszar.

---

## Obiekty terenowe: słupy, szafki, studnie

Lista obiektów nie musi zawierać tylko budynków. Dodaj kolumnę **„Typ”** (budynek, słup, szafka, studnia, maszt, złącze…) i współrzędne:

| ID | Typ | Miejscowość | lat | lon |
|---|---|---|---|---|
| S-123 | słup | Elbląg | 54.18176 | 19.45489 |

1. Wiersz bez numeru budynku, ale z typem i współrzędnymi, to **obiekt terenowy**. W programie nazywa się np. **„słup S-123”**.
2. Obiekt terenowy do **40 m** od zdjęcia jest zawsze w propozycjach, także w lesie i bez kierunku zdjęcia.
3. Nazwa pliku: `Elbląg - słup S-123 - OnePlus 12 - 2026-12-13 - 12-44 - 001.jpg`. Stan obiektu (✔ ◐ ✖) liczy się tak samo jak dla budynków — w Excelu, na mapie, w QGIS i w raporcie PDF.
4. Listę możesz wczytać także z **QGIS** — plik GeoPackage (`.gpkg`) z warstwą punktów albo obrysów.

---

## QGIS i raport PDF

**QGIS** — przycisk w dolnej belce okna Sprawdź:

1. Program zapisuje plik **`GPS_Renamer_Dane\GPS_Renamer_QGIS.gpkg`** w folderze zdjęć (układ z **Ustawień › QGIS**, domyślnie **PL-1992, EPSG:2180**) i otwiera go (w QGIS, jeśli jest zainstalowany).
2. Warstwa **„zdjecia”** — punkt i strzałka kierunku, nazwa i ścieżka pliku (w QGIS kliknij punkt: **podgląd zdjęcia** w formularzu i w dymku), adres, fid i typ obiektu, stan, data, aparat.
3. **Działka i las w osobnych kolumnach**: `dzialka_id` (pełny identyfikator, np. `286101_1.0012.45/3`), `dzialka_nr`, `obreb`, `gmina`, `las_adres`, `nadlesnictwo`, `lesnictwo`, `oddzial`, `obszar`. Przy Geokodowaniu online program uzupełnia je przed zapisem dla wszystkich zdjęć (w tle, z licznikiem).
4. Warstwa **„obiekty”** — Twoja lista ze stanem dokumentacji, liczbą i datami zdjęć. Kolory jak w programie.
5. Warstwa **„trasy”** (15.2) — ślady z zegarka / Stravy jako linie, w kolorach z programu (styl zapisany w pliku), z datą, godzinami i dystansem.
6. Plik odświeża się sam po każdej zmianie nazw — w QGIS wystarczy odświeżyć mapę.
6a. **Oś czasu (16.0)** — w QGIS włącz **Widok › Panele › Kontroler czasu** i kliknij ▶: zdjęcia (pole `czas`) i ślady tras (`czas_od`–`czas_do`) pojawiają się w kolejności obchodu.
6c. **Wydarzenia, postoje i dziury (16.0)** — warstwa **„wydarzenia”** (zdjęcia z notatką; gwiazdki w kolorze rodzaju, w dymku notatka i zdjęcie — oznaczone, jeśli jest), **„postoje”** (≥ 2 min w jednym miejscu na trasie, z najbliższym obiektem listy do 30 m) i **„dziury_w_sladzie”** (czerwone kropki: brak punktów ≥ 3 min i skok ≥ 50 m).
6b. **Kontrola obchodu (16.0)** — gdy wczytano trasy, warstwa **„kontrola_obchodu”** pokazuje obiekty bez zdjęcia: **pomarańczowe** — trasa przeszła obok (do 50 m), **czerwone** — poza trasą. Ta sama lista jest w raporcie PDF.
7. **Projekt QGIS z podkładami (16.0)** — obok powstaje **`GPS_Renamer_QGIS.qgz`**. Otwórz go dwuklikiem: QGIS pokaże warstwy zdjęć, obiektów i tras (z gotowym stylem), a pod nimi grupę **„Podkłady”**:
   - **OpenStreetMap** i **Ortofotomapa standardowa** (Geoportal, cała Polska) — włączone;
   - **Ortofotomapa wysokiej rozdzielczości** (Geoportal, tylko część kraju), **Działki ewidencyjne** (KIEG), **Wody — mapa hydrograficzna** (Geoportal), **Lasy — oddziały** (Bank Danych o Lasach) — wyłączone, włączysz je ✔ w panelu warstw.
   - dodatkowo (wyłączone): **Mapa topograficzna**, **Budynki z ewidencji**, **Punkty adresowe i ulice (PRG)**.
   Przycisk **QGIS** otwiera od razu ten projekt.
   Projekt powstaje raz — Twoje zmiany w QGIS (np. nowe warstwy) zostają. Aby utworzyć go od nowa: **Ustawienia › QGIS › „Utwórz projekt QGIS od nowa przy następnym zapisie”** (zmiana układu robi to sama). Podkłady wymagają internetu.

**Uruchamianie z innego programu (18.1)** — np. ze skrótu albo z QGIS-a:

1. Polecenie: `GPS_Renamer.exe --folder "D:\Zdjęcia\2026-12-22" --lista "D:\lista.gpkg" --wynik "D:\wynik.json"`. Każdy parametr można pominąć.
2. Program otwiera się w trybie Teren z tym folderem i listą. Dalej pracujesz jak zwykle.
3. Po zamknięciu okna plik wyniku ma stan `zakonczono` i ścieżkę pliku dla QGIS.
4. Zdjęcie bez GPS dostaje w QGIS punkt przypisanego obiektu (pole `polozenie` = `obiekt`).

**Układ współrzędnych (15.2)** — **Ustawienia › QGIS**:

1. **EPSG:2180** — PL-1992, jeden układ na całą Polskę (domyślnie).
2. **EPSG:2176–2179** — PL-2000 (mapa zasadnicza, ewidencja gruntów). Strefa **automatycznie** wg położenia zdjęć albo wybrana z listy: 2176 = strefa 5 (do 16,5°E), 2177 = strefa 6 (16,5–19,5°), 2178 = strefa 7 (19,5–22,5°), 2179 = strefa 8 (od 22,5°).
3. **Inny kod EPSG** — wpisz liczbę, np. 4326; obok pojawi się nazwa układu (albo „nieznany kod”).

Nowy układ obowiązuje od następnego zapisu pliku (przycisk **QGIS** albo zmiana nazw). Dziennik podaje, jakiego układu użyto.

**Raport PDF** — `GPS_Renamer_Dane\GPS_Renamer_raport.pdf`: podsumowanie, ile obiektów udokumentowano (%), **kontrola kompletności** (obiekty bez zdjęcia, obiekty z jednym zdjęciem, zdjęcia bez GPS, zdjęcia z adresem spoza listy), tabela obiektów i lista zdjęć. Dobry do wysłania zleceniodawcy.

---

## Trasy: GPX, FIT i Strava

Trasa z zegarka albo telefonu pomaga, gdy telefon nie zapisał dobrej pozycji. Program **nigdy sam nie zatwierdza** adresu z trasy — podpowiada („⌖ trasa”) albo kieruje zdjęcie do sprawdzenia.

- **Wczytaj trasę / plan…** — pliki **GPX, FIT i TCX** z dowolnego źródła (Garmin, Coros, Suunto, Strava, OsmAnd, Geo Tracker…). Można dodać kilka plików.
- **Plan trasy** — w tym samym oknie wybierz plik **KML** (np. trasa narysowana w Google My Maps) albo GPX bez czasu. Plan rysuje się na mapie trasy **zieloną kropkowaną linią**, punkty planu (np. słupy do obejścia jutro) — zielonymi pierścieniami. Plan nie zmienia dopasowania zdjęć. × na kafelku odłącza plan.
- **Wybierz trasy…** (15.2) — okno z kolekcjami tras:
  1. **Kolekcja** — folder (np. cały eksport ze Stravy albo folder zegarka; także podfoldery, jeden poziom) albo zestaw pojedynczych plików. **+ Dodaj folder…**, **Dodaj pliki…**, **Archiwum ZIP…** (16.0), **Połącz konto…** (16.1), **Usuń z listy** (pliki na dysku zostają).
     **Archiwum ZIP…** — wybierz plik eksportu konta: ze **Stravy** (Ustawienia › Moje konto › „Pobierz lub usuń konto” › „Poproś o archiwum”) albo z **Google Takeout** (Fit), albo z **Garmin Connect** (Konto › Eksport danych). Program wyjmie same trasy (także spakowane `.fit.gz`, `.gpx.gz`) do folderu obok archiwum, nazwie je datą, rodzajem i nazwą aktywności (Strava) i doda folder jako kolekcję. Ponowny import tego samego archiwum dopisze tylko nowe trasy. Bez logowania i bez internetu.
  2. **Lista tras** — data, nazwa, źródło (Strava, zegarek, Garmin…), godziny i dystans. Zaznacz ✔ trasy do wczytania. **„tylko z dni zdjęć”** ukrywa inne dni (działa po analizie).
  3. **Kolor śladu** — kliknij pasek koloru: paleta, **Linia przerywana**, **Inny kolor…**. Na start Strava jest pomarańczowa, zegarek niebieski. Kolory widać na mapie trasy i w warstwie „trasy” pliku dla QGIS.
  4. **„Przy każdej analizie dobieraj z tej kolekcji trasy z dni zdjęć”** — program sam weźmie trasy z dni zdjęć (jak dawny „Folder z trasami”).
  5. **Wczytaj zaznaczone · N** — kolekcje, wybór i kolory są pamiętane.
     **Połącz konto…** (16.1) — trasy prosto z konta, bez eksportu: karta **Intervals.icu** (numer zawodnika i klucz API z Intervals › Settings › Developer Settings; Intervals zbiera treningi z Garmina, Polara, Suunto, Coros, Wahoo, Huawei, Amazfit; treningi ze Stravy nie są dostępne) albo **Polar Flow** (darmowy klient z admin.polaraccesslink.com, adres zwrotny `http://localhost:5000/oauth2_callback`; **Połącz** otwiera logowanie w przeglądarce; Polar daje ostatnie 30 dni). Wybierz okres od–do i **Pobierz trasy** — trafią do folderu `Dokumenty\GPS Renamer - trasy\<serwis>` jako kolekcja, zaznaczone ✔. **Rozłącz** usuwa zapisany klucz. Pole **„Przy analizie zdjęć pobieraj same trasy z dni zdjęć”** sprawia, że przy każdej analizie trasy z tego konta dochodzą same. W oknie Sprawdź przycisk **Opis → Intervals** dopisuje do aktywności w Intervals.icu adresy i notatki ze zdjęć z czasu treningu (z podglądem przed wysłaniem).
  6. **Historia wycieczek…** (16.0) — wszystkie trasy ze wszystkich kolekcji, po miesiącach, z sumami (liczba, km, godziny) i rodzajem (spacer, rower, bieg…). Szukaj po nazwie lub dacie, filtruj rodzaj, źródło, rok i **okres od–do**. Zaznacz jedną lub kilka tras (Ctrl): ślady na **mapie w oknie**, **Mapa w przeglądarce ↗** albo **Wczytaj zaznaczone do analizy** (wrócą na listę z ✔). Pierwsze otwarcie dużego archiwum liczy trasy w tle; potem okno otwiera się od razu.
- Program wyrównuje różnicę zegarów zegarka i telefonu (do 3 min) i ostrzega, gdy pozycje z telefonu i zegarka różnią się o ponad 30 m.
- **Postoje i dziury w śladzie** (16.0) — na mapie trasy białe kółka to postoje (≥ 2 min w jednym miejscu — zwykle budynek, słup, szafka), czerwona kropkowana linia to dziura w śladzie (aplikacja nie zapisywała punktów); dymek podaje godziny i ile zdjęć zrobiono w tym czasie (ich pozycja z trasy jest niepewna).
- **Mapa trasy** pokazuje trasę każdego aparatu osobnym kolorem, ślady z zegarka / Stravy w ich kolorach (15.2), dzieli dni i rysuje przejazdy kropkowaną linią. Skok ≥ 300 m między zdjęciami nie jest łączony prostą linią.

**Strava bez subskrypcji (działa dziś, za darmo):** na stronie strava.com otwórz trening → menu **⋯** → **Eksportuj GPX** i zapisz plik w folderze z trasami. Na zegarku uruchom trening (np. „Spacer”) na początku obchodu — samo liczenie kroków nie zapisuje trasy.

**Pobieranie prosto ze Stravy** może przyjść w jednej z kolejnych wersji jako opcja. Strava wymaga od każdej aplikacji korzystającej z jej API **płatnej subskrypcji** — użytkownik z subskrypcją zakłada własną „aplikację API” w Stravie i wpisuje jej klucz w Ustawieniach. Trasy będą zapisywane na Twoim dysku jako GPX.

---

### Historia wycieczek
Wszystkie trasy ze wszystkich kolekcji, z sumami kilometrów i godzin.

1. Szukaj po nazwie albo dacie. Możesz też wybrać rodzaj, źródło, rok albo **Okres od–do**.
2. Zaznacz jedną lub kilka tras (Ctrl), a zobaczysz je na mapie.
3. **Wczytaj zaznaczone do analizy** dodaje je do wczytanych tras, a **Mapa w przeglądarce ↗** otwiera dużą mapę.

Pierwsze otwarcie dużego archiwum trwa dłużej, bo program liczy trasy w tle.

---

## Lista budynków i fid

1. **Wczytaj…** — Excel (.xlsx), CSV albo **GeoPackage (.gpkg) z QGIS**. Program sam rozpoznaje kolumny (miejscowość, ulica, numer, **fid**/ID, TERYT, współrzędne, liczba lokali) i pokazuje je do potwierdzenia. Wystarczy też jedna kolumna z adresem („Braniewo, Elbląska 18B”). Numery zamienione przez Excela na daty są naprawiane.
2. Budynki z listy są **pierwsze w propozycjach** („z listy ✔”), a budynek, na który był skierowany aparat, dostaje ★.
3. **fid w nazwie pliku** — dopisywany tylko wtedy, gdy adres pochodzi z listy budynków (można go wyłączyć w Ustawieniach).
4. Każdy budynek ma jeden stan — ten sam na mapie, w Excelu i w raporcie:

| Znak | Stan | Kolor |
|---|---|---|
| ✔ | **Udokumentowany** — zdjęcia mają już zmienione nazwy | fiolet |
| ◐ | **Czeka na zapis** — zdjęcia dopasowane, nazwy jeszcze niezmienione | bursztyn |
| ✖ | **Brak zdjęcia** | czerwony |

5. **Zakładka „Dokumentacja zdjęciowa”** w pliku listy zapisuje się sama po każdej zmianie nazw i po cofnięciu (fid, województwo, adres, stan, daty, liczba zdjęć, notatki). Własne uwagi w kolumnie **Uwagi** nie są nadpisywane. Przed każdym zapisem program robi kopię pliku (ostatnie 20). Gdy plik jest otwarty w Excelu, program pokaże żółte ostrzeżenie i zapisze zmiany sam po zamknięciu pliku.
6. **Kilka list** (np. Braniewo, Olsztyn) — program je pamięta; „Automatycznie” wybiera listę według miejscowości ze zdjęć. **×** odłącza listę — postęp zostaje.
7. Na mapie trasy czerwone znaczniki pokazują budynki z listy do 30 m od trasy, które nie mają jeszcze zdjęcia — **„co pominąłem”** przed kolejnym wyjazdem.

---

## Ustawienia nazwy i wyszukiwania

**Zakładka Nazwa**

- **Szablon** — gotowe ustawienia jednym kliknięciem: **Standard**, **Od daty**, **Inwentaryzacja (fid na początku)** — `fid 4127 - Gdańsk - Ogarna - 128 - … - data`, wygodne do sortowania po obiekcie — i **Krótka** (bez aparatu i fid). Ręczna zmiana pól = „Własny”.
- **◉ Od miejsca** (`Gdańsk - Ogarna - 128 - … - data`), **○ Od daty** (`data - godzina - Gdańsk - …`) albo **○ Od fid obiektu** (`fid 4127 - Gdańsk - …`).
- Pola: **☐ Kraj** (wyłączony — kraj tylko przy zdjęciach spoza Polski), **☑ Aparat**, **☑ fid budynku**, **☐ Notatka** (włączona — każda notatka trafia do nazwy, skracana do 40 znaków; wyłączona — tylko notatki z zaznaczonym „do nazwy pliku”).
- **Podgląd na żywo** pokazuje nazwę przy każdej zmianie. **Przywróć domyślne** wraca do ustawień fabrycznych.
- **☑ Po analizie sam otwórz „Sprawdź i zmień nazwy”.**

**Zakładka Wyszukiwanie** — promień **25 / 35 / 50 / 100 / 200 m** i **☐ Geokodowanie online** (wysyła tylko współrzędne, nie zdjęcia).

**Zakładka Trasy** — folder z trasami i informacja o Stravie.

Nowe ustawienia obowiązują od następnej analizy.

---

## Zmień kolejność w nazwach (15.1)

Gdy zdjęcia mają już nazwy z programu, a wolisz inną kolejność (np. data na początku):

1. Na ekranie głównym kliknij **⇄ Zmień kolejność w nazwach**.
2. Sprawdź folder (domyślnie ostatni folder zdjęć) albo kliknij **Wybierz folder…**.
3. Wybierz nową kolejność: **Od miejsca**, **Od daty** albo **fid na początku**.
4. Sprawdź tabelę: obecna nazwa po lewej, nowa po prawej. Pliki o innych nazwach są pomijane.
5. Kliknij **Zmień kolejność · N**.

Przykład: `Elbląg - Królewiecka - 160 - OnePlus 12 - 2026-12-13 - 12-57 - 001.jpg` → `2026-12-13 - 12-57 - Elbląg - Królewiecka - 160 - OnePlus 12 - 001.jpg`.

Program nie pobiera niczego ponownie — przestawia tylko części nazwy (rozpoznaje je po układzie, także w nazwach ze starszych wersji). Zmiana trafia do dziennika zmian: **Cofnij ostatnie** w tym samym oknie przywraca poprzednie nazwy. Plik QGIS (`GPS_Renamer_QGIS.gpkg`) i Excel wczytanej listy dostają nowe nazwy same. Żeby kolejne zdjęcia od razu dostawały datę na początku, wybierz szablon **„Od daty”** w **Ustawieniach nazwy i wyszukiwania**.

## Statystyki aparatów
Tabela porównuje celność GPS Twoich telefonów i aparatów. Zbiera dane ze wszystkich analiz, a każde zdjęcie liczy raz. Najważniejsza kolumna to **odległość od zatwierdzonego adresu**: im mniejsza, tym lepiej aparat zapisuje położenie. Pełną nazwę kolumny zobaczysz po najechaniu na nagłówek.

---

## Bezpieczeństwo i cofanie

Program jest zbudowany tak, żeby **żadne zdjęcie nie mogło zginąć**:

1. **Przed pierwszą zmianą nazwy** zapisuje plan całej operacji w dzienniku `GPS_Renamer_dziennik_zmian.json` w folderze zdjęć.
2. **Nigdy nie nadpisuje** pliku. Kolizje nazw (dwa zdjęcia o tej samej nowej nazwie albo istniejący plik) są wykrywane, zanim cokolwiek się zmieni.
3. Gdy plik jest **zablokowany** (otwarty w innym programie, chwilowo trzymany przez antywirus), program kilka razy ponawia próbę, a potem **pomija to zdjęcie, zmienia nazwy pozostałych** i pokazuje, które pominął. Po zamknięciu tamtego programu kliknij **Zatwierdź i zmień nazwy** jeszcze raz.
4. **Przerwanie w połowie** (np. wyłączony prąd) niczego nie gubi: dziennik wie, które zdjęcia już zmieniono, a **↶ Cofnij** przywraca ich poprzednie nazwy.
5. **↶ Cofnij** cofa najpierw ostatnią decyzję adresową w oknie, a następnym kliknięciem — ostatnią zmianę nazw. Excel listy aktualizuje się przy tym sam (tylko gdy lista jest wczytana).
6. Stan pracy (folder, trasy, lista, ustawienia, liczniki, wybrane adresy ✎ i pominięte zdjęcia) program zapisuje w pliku `GPS_Renamer_Dane\praca_gps_renamer.json` — z niego korzysta przycisk **Kontynuuj** na liście „Ostatnie prace”.
7. Nieprzewidziany błąd nie znika po cichu: krótki komunikat pojawia się w oknie, a szczegóły w pliku **bledy.log** w folderze ustawień programu. Ten plik warto dołączyć do zgłoszenia.

---

## Prywatność

- Z gotowymi bazami PRG **wszystko dzieje się na Twoim komputerze**. Zdjęcia nigdy nie są nigdzie wysyłane.
- Baza PRG dla nowego województwa jest pobierana z GUGiK (zapytanie zawiera tylko kod województwa) i zapisywana w `%ProgramData%\GPS Renamer\PRG`. Raz w miesiącu program pyta GUGiK o datę paczek pobranych województw. Wyłączysz to w oknie „Adresy w Polsce”.
- Sprawdzanie i pobieranie nowej wersji programu łączy się z GitHubem.
- **Dane zagraniczne** (19.0): dla zdjęć spoza Polski program pobiera fragmenty zbioru Overture Maps z serwera Amazon. Nie wysyła zdjęć ani współrzędnych, ale serwer widzi, o które fragmenty zbioru (duże obszary) prosi. Pobieranie wyłączysz w oknie „Dane zagraniczne”.
- **Geokodowanie online** (Nominatim, Overpass, punkty adresowe GUGiK) jest domyślnie wyłączone i wymaga świadomej zgody. Wysyła tylko współrzędne. Bez niego możesz doraźnie kliknąć „Dociągnij punkty adresowe GUGiK” albo „Szukaj adresu orientacyjnie w OpenStreetMap” (zdjęcia z zagranicy).
- Przyciski **OSM ↗** i **Geoportal ↗** otwierają mapę w Twojej przeglądarce — wtedy współrzędne trafiają do tych serwisów.
- Raport, dziennik i Excel zawierają nazwy plików, adresy i współrzędne — sprawdź je przed udostępnieniem.

---

## FAQ

**Program nie znalazł adresu dla zdjęcia. Co robić?**
Spójrz na mapę (zakładka Mapa) i kliknij budynek albo wpisz adres w pola — podpowiedzi pokażą ulice i numery z okolicy. Możesz też zwiększyć promień w Ustawieniach, kliknąć „Dociągnij punkty adresowe GUGiK” albo użyć **Nazwy obszaru**.

**Zdjęcia z wnętrza budynku mają tę samą pozycję.**
To „zamrożony GPS” — telefon w budynku nie widzi satelitów. Program to wykrywa i podpowiada adres zdjęcia zrobionego tuż przed wejściem („⇠ zdjęcie z 10:13”) i tuż po wyjściu. Rada: przed wejściem do klatki zrób jedno zdjęcie budynku z zewnątrz.

**Skąd program wie, w którą stronę patrzył aparat?**
Z kompasu zapisanego w zdjęciu. Robi to m.in. darmowa aplikacja **Open Camera** (Android) po włączeniu „Zapisuj kierunek kompasu”. Kierunek może tylko obniżyć pewność — nigdy sam nie zatwierdza adresu. Kompas warto skalibrować ruchem telefonu w kształcie ósemki.

**Zdjęcia z zagranicy?**
Od wersji 19.0 program podaje za granicą adresy z tamtejszego rejestru („REJESTR”) albo najbliższą ulicę, jezioro czy szczyt. Kraj („Litwa”) stoi na początku nazwy pliku. Zobacz rozdział **Zdjęcia z zagranicy**.

**Zmieniłem ustawienia nazwy, a nazwy w oknie Sprawdź są stare.**
Ustawienia działają od następnej analizy — kliknij **Uruchom analizę** jeszcze raz. Zatwierdzone adresy zostają.

**Czy mogę pracować kilka dni nad jedną listą budynków?**
Tak. Postęp listy jest zapisywany w projekcie (`%LOCALAPPDATA%\GPS_Renamer\Projekty`), a mapa trasy pokazuje kolejne dni osobno, z podsumowaniem: czas w terenie, km pieszo, zdjęcia na godzinę, udokumentowane budynki.

**Jak zaktualizować program?**
Raz na dobę program sprawdza na GitHubie, czy jest nowa wersja. Gdy jest, pokazuje okno z opisem zmian. Bez Twojej zgody niczego nie pobiera.

1. Kliknij **Pobierz i zainstaluj**. Podczas pobierania możesz dalej pracować.
2. Program sprawdza sumę kontrolną pliku. Potem kliknij **Zamknij program i zainstaluj**.
3. Windows zapyta o zgodę na uruchomienie instalatora. Kliknij **Tak**.
4. W instalatorze kliknij **Zainstaluj**. Folder i skróty są już ustawione tak jak dotychczas.

Ustawienia, bazy adresów, projekty i statystyki zostają. Od razu sprawdzisz to przyciskiem **O programie › Sprawdź aktualizacje**. Wersję bez instalacji (portable) aktualizujesz, pobierając nową paczkę ze strony wydania.

**Gdzie są moje dane?**
Wyniki i pamięć podręczna — w folderze `GPS_Renamer_Dane` obok zdjęć. Ustawienia, projekty list i statystyki — w `%LOCALAPPDATA%\GPS_Renamer`. Bazy PRG — w `%ProgramData%\GPS Renamer\PRG`.

---

Copyright © 2026 Rafał Kotyła. Program jest udostępniony na licencji GNU General Public License w wersji 3 lub (według wyboru) dowolnej późniejszej — tekst licencji w pliku LICENSE.

Autorzy: Rafał Kotyła — kierownik projektu; programiści AI — ChatGPT (pierwsze wersje, kompilacja dla Windows) i Claude (rozwój od wersji 12).

PRG © GUGiK · mapy © OpenStreetMap contributors (ODbL) · Esri.
