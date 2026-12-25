# Planowanie wycieczek, konta i klucze: pomoc

Okno **Zaplanuj wycieczkę** działa jak planer w Mapy.com. Klikasz trasę na mapie, a program liczy długość, czas, podejścia, profil wysokości i nawierzchnie, podaje pogodę i godzinę powrotu, a gotowy plan zapisuje na liście wycieczek albo jako plik GPX na zegarek.

Pomoc otworzysz klawiszem **F1** albo przyciskiem **Pomoc** w oknie planowania.

---

## 1. Zanim zaczniesz: darmowy klucz do tras

Trasę po drogach i szlakach wyznacza serwis w internecie. Program obsługuje dwa serwisy i oba są **darmowe**. Każdy użytkownik zakłada sobie własne konto i dostaje **klucz API**, czyli długi ciąg liter i cyfr, który działa jak hasło programu do serwisu.

- **Mapy.com** (polecany): ten sam silnik co mapy.cz, z trasami pieszymi szlakami i rowerowymi. Wystarczy sam ten klucz.
- **openrouteservice** (dodatkowy, niewymagany): podaje rodzaj nawierzchni (asfalt, szuter, ścieżka) i służy jako zapas, gdy Mapy.com nie odpowiada.

Bez żadnego klucza też da się planować, ale tylko prostymi liniami. Pogoda, wschód i zachód słońca, szukanie miejsc i ciekawe miejsca przy trasie działają bez klucza.

### 1a. Klucz Mapy.com krok po kroku

1. Otwórz stronę **https://developer.mapy.com/** i kliknij **Sign in** (Zaloguj). Możesz założyć nowe konto albo zalogować się istniejącym.
2. Po zalogowaniu zobaczysz stronę **My projects** (Moje projekty). Kliknij zielony przycisk **CREATE NEW PROJECT**.
3. Wpisz nazwę projektu, np. `GPS Renamer – planowanie`, i krótki opis, np. „osobisty program do planowania wycieczek”. Zatwierdź.
4. Jeśli strona zapyta o taryfę, wybierz **Basic**, czyli darmową: 250 000 kredytów miesięcznie, a jedna trasa kosztuje 4 kredyty. **Nie włączaj płatnego zużycia** (paid consumption) i nie wybieraj „Extended tariff”, bo nie jest potrzebna.
5. Otwórz swój projekt. W ramce **API keys** jest już klucz (stan ✓). Jeśli go nie ma, kliknij **API key management** i utwórz nowy klucz.
6. Kliknij zieloną ikonę **kopiowania** obok klucza. Klucz jest teraz w schowku.
7. Przejdź do punktu **1c** i wklej klucz w programie.

Zużycie sprawdzisz na stronie projektu w ramce **Actual consumption this month**. Po przekroczeniu darmowego limitu serwis po prostu przestaje odpowiadać do końca miesiąca. Nic nie zapłacisz, dopóki sam nie włączysz płatnego zużycia.

### 1b. Klucz openrouteservice krok po kroku (niewymagany)

1. Otwórz stronę **https://account.heigit.org/** i zaloguj się albo załóż konto (**Sign up**). Potwierdź adres e-mail, jeśli serwis o to poprosi.
2. Wejdź na **https://account.heigit.org/manage/key** (albo kliknij ikonę osoby u góry strony i wybierz zarządzanie kluczem).
3. Skopiuj swój **klucz (token)**. Niżej na tej samej stronie, w tabeli **Key Quotas**, widać limity: **Directions V2 2000 dziennie, 40 na minutę**. To dużo więcej, niż potrzeba do planowania.
4. Przycisku **Request Upgrade** nie klikaj, nie jest potrzebny.
5. Przejdź do punktu **1c** i wklej klucz w programie.

Uwaga: serwis zmienił adres z api.openrouteservice.org na **api.heigit.org**. Program 18.0 używa już nowego adresu, a klucz jest ten sam.

### 1c. Wpisanie kluczy w programie

1. W trybie **Wycieczki** kliknij u góry **🗺 Zaplanuj wycieczkę**.
2. W lewym dolnym rogu okna kliknij **Więcej ▾** › **Klucze serwisów tras…**
3. Kliknij w pole **Klucz Mapy.com** i wklej klucz (**Ctrl+V**). Zamiast znaków zobaczysz kropki i tak ma być.
4. Jeśli masz też klucz openrouteservice, wklej go w pole **Klucz openrouteservice**.
5. **Główny silnik tras** zostaw na **Mapy.com**.
6. Kliknij **Zapisz**.
7. Sprawdź: kliknij na mapie dwa punkty. Zielona linia powinna pójść drogami, a nad mapą po prawej pojawi się napis „Trasy: Mapy.com”.

**Bezpieczeństwo:** klucze są zapisane tylko na tym komputerze i zaszyfrowane (Windows). Nie wysyłaj ich nikomu, nie wklejaj na czatach ani forach i zasłaniaj je na zrzutach ekranu. Gdyby klucz wyciekł, usuń go na stronie serwisu i utwórz nowy.

---

## 2. Planowanie trasy

**Nazwy zamiast współrzędnych.** Każdy kliknięty punkt sam dostaje nazwę z urzędowego rejestru nazw geograficznych (Geoportal), a gdy tam jej brakuje, z OpenStreetMap. Przykłady: „Bażantarnia, Elbląg”, „Malbork”. Gdy przesuniesz punkt, nazwa się zmieni. Nazwy wpisanej ręcznie (dwuklik na liście) program nie zmienia. Bez internetu zobaczysz „Start”, „Punkt 1”, „Meta”. Gdy nazwa nie pasuje (np. przy dużym zamku program poda czasem pobliski obiekt), kliknij punkt na liście dwa razy i wpisz swoją nazwę albo dodaj miejsce przez pole **Szukaj** (np. „Zamek w Malborku”).

1. Program zapyta, **jaką podróż planujesz**. Wybór możesz później zmienić w lewym górnym rogu:
   - **Pieszo**: szlaki i ścieżki turystyczne,
   - **Szybki marsz**: najkrócej, chodnikami i drogami,
   - **Rower górski**: szerokie opony, więc także las, piach i ścieżki,
   - **Cross / gravel**: rower crossowy, trekkingowy albo gravel. Drogi rowerowe, szutry i asfalt. W Mapy.com trasa jest taka sama jak dla roweru górskiego, ale czas liczymy krótszy; w openrouteservice trasa jest dla zwykłego roweru,
   - **Rower szosowy**: wąskie opony, więc gładki asfalt,
   - **Samochód**: najszybsza trasa drogami. Czas nie uwzględnia korków.
2. **Kliknij na mapie** start (A), potem metę (B). Każdy następny klik dodaje punkt **po drodze**: program wstawia go między start a metę, tam, gdzie najmniej wydłuża trasę, a meta zostaje metą. Chcesz przedłużyć trasę za metę? Przy **Nowy punkt** kliknij **na koniec**. Wtedy każdy klik staje się nową metą.
3. Zamiast klikania możesz wpisać nazwę w polu **Szukaj miejsca** (np. „Frombork”, „Wieża Kopernika”) i wybrać wynik z listy. Wynik trafia na trasę tak samo jak klik na mapie.
4. **Poprawianie trasy:**
   - **przeciągnij punkt** myszką, aby go przesunąć,
   - **kliknij na linii**, aby dodać punkt pośredni, i przeciągnij go tam, którędy trasa ma iść,
   - **prawy klik na mapie** otwiera menu **Dodaj do trasy**: po drodze, jako nową metę albo jako nowy start,
   - **prawy klik na punkcie** otwiera menu: nazwa punktu, następny odcinek prostą linią albo po drogach, usuń,
   - na **liście punktów** po lewej zmienisz kolejność przeciąganiem albo przyciskami **↑ ↓** (zaznacz punkt i klikaj), a dwuklik zmienia nazwę; w menu punktu jest też **Ustaw jako metę**.
   - **szerokość okien:** złap krawędź między lewą kolumną a mapą (albo między mapą a profilem) i przesuń ją.
   - dzień i godzina wyjścia, słońce, pogoda, podpowiedź i kalorie są pod belką **▸ Dzień i godzina wyjścia…** w Podsumowaniu; kliknij ją, aby rozwinąć. Dzięki temu lista punktów ma więcej miejsca.
5. **Prosta linia:** przycisk **╱ Prostą linią** nad mapą sprawia, że kolejne odcinki biegną prosto, np. przez łąkę, plażę albo las bez drogi. Na mapie są żółte i przerywane. Przycisk **✎ Po drogach** wraca do zwykłego trybu.
   - **Własny skrót i prom:** serwisy tras nie znają wszystkich leśnych ścieżek, kładek i promów, więc czasem prowadzą wielkim objazdem. Jeśli wiesz, że da się tam przejść albo przeprawić, kliknij **prawym** na początku tego miejsca › **╱ Własny skrót stąd…** albo **⛴ Prom stąd…**, a potem zwykle na jego końcu. Te dwa miejsca połączy kreska, a dojazd z obu stron pójdzie po drogach. Kliknij na kresce i przeciągnij punkt, aby dodać zakręt. Czas skrótu liczy się jak zwykła jazda albo marsz, czas promu jest szacunkowy i **bez czekania**; kursy sprawdź sam. Usuniesz skrót, usuwając jego punkty.
6. Przyciski pod listą: **⇄ Odwróć** (zamienia start z metą), **↺ Wróć do startu** (pętla), **↶ Cofnij**, **Wyczyść**.
7. **Mapy:** ikona warstw w prawym górnym rogu mapy (OpenStreetMap, CyclOSM, turystyczna, lotnicza, ortofotomapa Geoportalu). Szlaki piesze i rowerowe włączysz tam jako nakładki.

## 3. Podsumowanie, profil, słońce i pogoda

- **Długość, czas, podejścia i zejścia.** Czas pieszo liczony jest jak na szlakach: 4 km/h i 300 m podejścia na godzinę. Rowerem liczona jest średnia prędkość plus podjazdy.
- **Nawierzchnie:** kolorowy pasek z procentami (asfalt, kostka, szuter, droga gruntowa, prosta linia). Pełne dane są tylko z kluczem openrouteservice. Bez niego część trasy będzie „nieznana”.
- **Profil wysokości** pod mapą pokazuje najwyższy i najniższy punkt oraz najbardziej strome miejsce. Ruch myszy po profilu pokazuje to miejsce na mapie.
- **Dzień i godzina wyjścia:** program poda godzinę powrotu, wschód i zachód słońca oraz ostrzeże, gdy wrócisz po zmroku („wyjdź najpóźniej o …”).
- **Pogoda** (Open-Meteo, bez konta) na dzień wycieczki, do 16 dni naprzód: opis, temperatura, opady, wiatr, godziny marszu i rady (kurtka, burza, upał, mróz, UV). **Więcej › Odśwież pogodę** pobiera ją ponownie.
- **Pogoda na mapie: przycisk 🌦 Pogoda nad mapą.** Wybierz, co chcesz zobaczyć:
  1. **Temperatura i niebo**: znaczki co kilka kilometrów z temperaturą i godziną.
  2. **Opady**: szansa deszczu i ilość w mm.
  3. **Wiatr, w twarz lub w plecy**: strzałka pokazuje, dokąd wieje, a kolor trasy pokazuje, jak wiatr ma się do kierunku jazdy. Czerwony oznacza wiatr w twarz, żółty z boku, zielony w plecy.

  Prognoza jest na tę godzinę, o której będziesz w danym miejscu, a liczy ją program z godziny wyjścia i tempa.
- **💡 Kiedy najlepiej wyjść.** Program sprawdza inne godziny wyjścia, a przy pętli także jazdę w drugą stronę. Liczą się po kolei: deszcz, wiatr pod koniec trasy, gdy jesteś już zmęczony, i powrót przed zmrokiem. Przykład podpowiedzi: „wyjdź o 11:00, przejdź pętlę w drugą stronę: pod wiatr na początku, z wiatrem na powrót”. Kliknij **Zastosuj**, a program ustawi godzinę i odwróci trasę. Sam niczego nie zmienia. Na rowerze wiatr liczy się mocno, pieszo słabiej. Prognoza jest najpewniejsza na 1–3 dni naprzód.
- **🔥 Kalorie i 💧 woda, na wesoło.** Program podaje, ile mniej więcej spali kobieta (ok. 65 kg) i mężczyzna (ok. 80 kg), także w batonikach. To szacunek.
- **🚆 Pociągiem na wycieczkę.** W zakładce **Przebieg trasy** zobaczysz najbliższą stację przy starcie i przy mecie (do 3 km) oraz stacje po drodze, na wypadek gdybyś chciał skończyć wcześniej. Stacje są też na mapie. Program wie, że stacja istnieje, ale nie wie, czy zatrzymują się tam pociągi (niektóre linie kursują tylko sezonowo). Godziny odjazdów sprawdź w rozkładzie: link **Rozkład jazdy** obok stacji otwiera Portal Pasażera PKP PLK.
- **🌍 Trasa za granicą.** Planowanie działa tak samo jak w Polsce: trasa, szlaki, profil, pogoda i ciekawe miejsca. Godziny słońca i pogody są w czasie miejscowym. Link do polskiego rozkładu pociągów pokazuje się tylko przy trasach w Polsce.

## 4. Co warto zobaczyć i przebieg trasy

Gdy trasa jest gotowa, program sam szuka przy niej miejsc wartych odwiedzenia i miejscowości. Nie trzeba niczego klikać.

**📍 Co warto zobaczyć** (przycisk nad mapą i zakładka pod mapą) pokazuje miejsca do 1 km od trasy:
- zamki, pałace i dwory, zabytkowe kościoły, zabytkowe stacje kolejowe i inne zabytki architektury,
- muzea, ruiny, pomniki przyrody, punkty i wieże widokowe, szczyty i źródła.

Zaznacz **Pokaż też usługi**, a dojdą parkingi, wiaty, woda pitna, toalety, jedzenie i sklepy (do 300 m od trasy).

Jak dodać miejsce do trasy:
1. Kliknij znaczek miejsca na mapie i potwierdź **Tak**.
2. Albo zaznacz miejsce na liście i kliknij **+ Dodaj do trasy**. Możesz też kliknąć je dwa razy.

Trasa przeliczy się wtedy przez to miejsce.

**Przebieg trasy** (zakładka pod mapą) działa w dwóch stopniach:
1. **Główne punkty**: start, większe miejscowości, Twoje punkty i meta, każdy z kilometrem i godziną. Przy każdym są najwyżej 3 najciekawsze miejsca do zobaczenia.
2. **Szczegóły** (pole wyboru nad listą): mniejsze miejscowości, większe podejścia i podjazdy, a skręty typu „skręć w lewo w ul. …” tylko na odcinkach wyznaczonych przez openrouteservice. Mapy.com takich wskazówek nie podaje.

Kliknięcie w wiersz pokazuje miejsce na mapie. **Więcej › Kopiuj przebieg trasy do schowka** daje gotowy tekst, np. do wiadomości dla znajomych.

Dane pochodzą z OpenStreetMap. Program pokaże tylko te zabytki, które ktoś opisał w tej mapie. Sam nie oceni, czy stacja jest ładna. Przy długiej trasie szukanie trwa do minuty. Gdy serwery są przeciążone, wybierz **Więcej › Odśwież ciekawe miejsca i przebieg trasy** za chwilę.

## 5. Zapis, zegarek, PDF

- **+ Nowa trasa:** zaczyna nową trasę od zera. Jeśli bieżąca nie jest zapisana, program najpierw zapyta, czy ją zapisać. **← Ekran główny** (nad mapą) zamyka planowanie, też z pytaniem o zapis.
- **Zapisz jako planowaną:** plan trafia na listę wycieczek jako „Planowana …” z linią przerywaną. Później prawy przycisk na nim › **Edytuj plan…**
- **GPX na zegarek** zapisuje plik z trasą i nazwanymi punktami. Jak wgrać go do zegarka:
  - **Garmin:** Garmin Connect (strona) › Trening i planowanie › Kursy › Importuj › wybierz plik GPX › Zapisz › Wyślij do urządzenia.
  - **Polar:** Polar Flow (strona) › Ulubione › Trasy › Importuj › plik GPX, potem synchronizacja zegarka.
  - **Suunto / Coros:** w aplikacji na telefonie: Trasy › Importuj GPX.
- **Więcej › Otwórz trasę w Mapy.com / Kopiuj link do trasy:** wyślesz trasę znajomym albo otworzysz ją na telefonie w aplikacji Mapy.com, która poprowadzi. Mapy.com same wyznaczają drogę między Twoimi punktami, więc odcinki rysowane prostą linią mogą tam wyglądać inaczej.
- **Więcej › Zapisz PDF planu:** mapa, profil, podsumowanie i pogoda na kartce A4. Do wyboru są dwie wersje:
  - **Checklista**: główne miejscowości z godziną i najciekawsze miejsca, każde z kratką ☐ do odhaczenia. Prowadzi Cię GPX w zegarku albo telefonie, a kartka przypomina, co warto zobaczyć.
  - **Ze szczegółami**: dodatkowo mniejsze miejscowości, podjazdy i skręty.
- **Więcej › Otwórz GPX do poprawki** wczytuje gotowy ślad (np. od znajomego). Wczytany ślad jest niebieski. Klik na śladzie dodaje punkt, a przesunięty fragment wyznaczy się od nowa.

## 6. Plan a przejście

Po wycieczce dodaj prawdziwą trasę (z zegarka, Stravy itp.), kliknij ją na liście prawym przyciskiem › **Porównaj z planem** › wybierz plan. Na mapie plan jest kropkowany, a na dole zobaczysz długość planu i przejścia, zgodność z planem w procentach, liczbę zboczeń i najdalsze odejście.

## 7. Gdy coś nie działa

| Komunikat albo objaw | Co zrobić |
| --- | --- |
| „Brak klucza do serwisu tras” | Wpisz klucz (punkt 1c) albo rysuj prostą linią. |
| „Serwis odrzucił klucz API” | Klucz jest wpisany z błędem albo został usunięty. Skopiuj go jeszcze raz ze strony serwisu i wklej. |
| „Wyczerpany limit zapytań” | Odczekaj minutę albo do jutra (openrouteservice) lub do nowego miesiąca (Mapy.com). |
| „Punkt jest za daleko od drogi” / „nie da się dojść” | Przesuń punkt bliżej drogi albo szlaku, zmień sposób podróży albo użyj prostej linii. |
| „⚠ objazd +… km” przy odcinku | Trasa po drogach jest dużo dłuższa niż w linii prostej. Jeśli znasz krótsze przejście albo prom, dodaj **Własny skrót** albo **Prom** (punkt 5). |
| Linia zamiast drogi | Odcinek jest ustawiony jako prosta linia (żółty). Prawy klik na punkcie › „Następny odcinek po drogach”. |
| Brak mapy w tle | Brak internetu albo serwer map chwilowo nie odpowiada. Wybierz inną mapę w ikonie warstw. |
| Brak pogody | Prognoza jest tylko na dziś i 15 kolejnych dni. Sprawdź datę wycieczki. |

## 8. Wszystkie konta i klucze w programie (przegląd)

| Serwis | Do czego | Czy potrzebny | Gdzie wpisać |
| --- | --- | --- | --- |
| **Mapy.com** | trasy po drogach i szlakach w planowaniu | polecany do planowania | Zaplanuj wycieczkę › Więcej › Klucze serwisów tras |
| **openrouteservice** | nawierzchnie, zapasowy silnik tras | nie | jak wyżej |
| **Intervals.icu** | pobieranie tras z zegarka (Garmin, Polar, Suunto, Coros, Wahoo, Huawei, Amazfit) i opis wycieczki do dziennika | tylko jeśli chcesz trasy z konta | Wycieczki › Polar · Intervals (konto), karta Intervals.icu |
| **Polar Flow** | pobieranie tras prosto z konta Polar | tylko dla zegarków Polar | jak wyżej, karta Polar Flow |
| Strava, Garmin, Google | trasy z archiwum ZIP (eksport konta) | **bez klucza** | Dodaj wycieczkę › Strava / Garmin / Google (ZIP) |
| Pogoda, szukanie miejsc, ciekawe miejsca, nazwy miejsc (PRNG), adresy (PRG), mapy | | **bez klucza** | działa samo |

### 8a. Intervals.icu krok po kroku
1. Załóż konto na **https://intervals.icu/** i połącz w nim swój zegarek (Settings › Connections: Garmin, Polar, Suunto, Coros…). Treningi przesłane do Intervals ze Stravy nie są dostępne dla innych programów.
2. Wejdź w **https://intervals.icu/settings**, przewiń do **Developer Settings**.
3. Skopiuj **Athlete ID** (numer zawodnika, np. `i123456`) i kliknij **Generate** (albo skopiuj) przy **API Key**.
4. W programie: tryb **Wycieczki** › **Polar · Intervals (konto)** › karta **Intervals.icu** › wklej numer zawodnika i klucz API › **Zapisz**.
5. Wybierz okres od–do i kliknij **Pobierz trasy**.

### 8b. Polar Flow krok po kroku
1. Wejdź na **https://admin.polaraccesslink.com/** i zaloguj się kontem Polar Flow.
2. Utwórz nowego klienta (**Create client**). Nazwa dowolna, np. „GPS Renamer”. Jako **adres zwrotny** (redirect URL / callback) wpisz dokładnie: `http://localhost:5000/oauth2_callback`
3. Skopiuj **Client ID** i **Client secret**.
4. W programie: **Polar · Intervals (konto)** › karta **Polar Flow** › wklej oba › **Połącz**. Otworzy się przeglądarka. Zaloguj się do Polar Flow i zezwól na dostęp.
5. **Pobierz trasy.** Polar udostępnia treningi z ostatnich 30 dni, wgrane po połączeniu konta.

### 8c. Strava (bez klucza)
Dostęp Stravy dla programów jest płatny, dlatego program czyta archiwum: na stronie Strava › Ustawienia › Moje konto › **Pobierz lub usuń konto** › **Poproś o archiwum**. Po e-mailu pobierz ZIP i w programie wybierz **Strava (archiwum ZIP)**.

Wszystkie klucze i hasła są zapisane tylko na tym komputerze i zaszyfrowane. **Rozłącz** w oknie konta usuwa je z komputera.

Dane: © OpenStreetMap, trasy Mapy.com / openrouteservice (HeiGIT), pogoda Open-Meteo.com.
