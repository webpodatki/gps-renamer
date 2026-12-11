# Pomoc GPS Renamera 12.4

Pełny przegląd funkcji: [FUNKCJE.md](FUNKCJE.md).

## Od zdjęć do nazw plików

1. Kliknij **Wybierz zdjęcia…** i zaznacz pliki JPG/JPEG z jednego folderu. Mogą pochodzić z różnych części Polski.
2. Kliknij **Uruchom analizę** lub **Szukaj ponownie**. Program odczyta EXIF i wyszuka adresy w pobliżu współrzędnych GPS. Promień wyszukiwania określa, jak daleko od punktu szukać adresów. Wynik przybliżony lub brak GPS wymaga sprawdzenia i ewentualnego wpisania adresu ręcznie.
3. Otwórz **Dalej: sprawdź i zmień nazwy**. Aby szybko przejść przez serię zdjęć, kliknij **Wybierz najbliższe adresy**, przejrzyj propozycje i kliknij **✔ Zatwierdź i zmień nazwy**.

## Przyciski w oknie sprawdzania zdjęć

Od wersji 12.4 przyciski są ułożone według tego, czego dotyczą.

Od wersji 12.6 dwuklik w górną belkę okna powiększa je na cały ekran, a kolejny dwuklik przywraca poprzedni rozmiar. Znaczki przy grupach: szary pierścień — bez adresu, bursztynowy ołówek — adres wybrany, zielony ptaszek — zatwierdzony, niebieska kropka — nazwy zmienione. Pod datą każdego zdjęcia widać model aparatu.

**Praca z grupą (od wersji 12.7 — bez ptaszków):**

1. **Podświetl** zdjęcia, których dotyczy wybór: kliknięcie (jedno zdjęcie), Ctrl + kliknięcie (dokłada), Shift + kliknięcie (zakres), Ctrl + A (wszystkie). Gdy nic nie jest podświetlone, wybór dotyczy **całej grupy**. Nad propozycjami zawsze widać, kogo dotyczy klik: „dla całej grupy” albo „dla podświetlonych: 2 z 4 · Esc = cała grupa”.
2. **Kliknij propozycję adresu** — adres od razu trafia do podświetlonych zdjęć (✎). Pod nazwą zdjęcia pojawia się adres z kolorowym paskiem i nowa nazwa pliku (bursztynowym drukiem). Grupę można podzielić na kilka adresów: podświetl część zdjęć, kliknij jeden adres, potem inne zdjęcia i drugi adres — każdy adres ma inny kolor paska. Wybór można zmieniać do woli; nic nie jest jeszcze zapisane. Adres wpisany ręcznie przypisuje **Enter w polu Numer**.
3. **Zatwierdź grupę** przenosi zdjęcia z adresem do „Gotowe do zmiany nazwy” (każdy adres osobno). Zdjęcia bez adresu zostają w grupie, a lista przechodzi do **następnej** grupy (nie wraca na górę). Gdy nic nie przypisano, przycisk zatwierdza adres z pól dla podświetlonych zdjęć albo całej grupy. W grupie już zatwierdzonej przycisk nazywa się **Zmień adres** i poprawia adres (także kilku grup zaznaczonych na liście z Ctrl/Shift).
4. **Pomiń** (przycisk przy zdjęciu, prawy przycisk myszy albo klawisz Delete) przenosi zdjęcie — albo wszystkie podświetlone — do „Pominięte”. **Cofnij ostatnie** albo **Przywróć do sprawdzenia** to odwraca.
5. **Użyj nazwy obszaru** przypisuje podświetlonym zdjęciom (albo całej grupie) samą nazwę miejscowości lub obszaru, bez ulicy i numeru (✎, jak propozycja).
6. Pod polami: **Notatka** (patrz niżej) i pasek **Adres dla grupy** — adres z pól, skąd pochodzi i nowa nazwa pliku.
7. Zatwierdzone zdjęcie wraca do sprawdzenia przez prawy przycisk myszy → **Wróć do sprawdzenia**; prawy przycisk na zdjęciu z ✎ → **Usuń przypisany adres**.
8. **Klawisze:** Enter — Zatwierdź grupę (poza polami tekstowymi), 1–5 — propozycja adresu, Delete — Pomiń, Esc — bez podświetlenia (cała grupa), ← → — poprzednie / następne zdjęcie, ↑ ↓ — poprzednia / następna grupa.
9. Nad listą grup licznik postępu, np. „Grupa 5 z 23 · gotowe 40 zdjęć”.

**Dolna belka — pod listą grup (wszystkie grupy):**

5. **Wybierz najbliższe adresy** przygotowuje osobną propozycję dla każdego zdjęcia. Zachowuje zatwierdzone adresy i ręczne wybory. Zdjęcia bez GPS, bez pełnego kandydata albo z małą przewagą najbliższego adresu pozostawia do ręcznego sprawdzenia. Próg opisano poniżej.
6. **Zatwierdź pewne** pokazuje podsumowanie propozycji oznaczonych przez program jako pewne w grupach bez ręcznego wyboru. Po potwierdzeniu dodaje odpowiednie zdjęcia do kolejki zmiany nazw.

Oba przyciski są tak szerokie jak lista grup; pionowa kreska stoi pod granicą listy i przesuwa się razem z nią.

**Pliki na dysku (w ramce pod blokiem zdjęć):**

7. **✔ Zatwierdź i zmień nazwy** (od 12.5; dawniej dwa przyciski: „Zatwierdź zapisane wybory” i „Zmień nazwy plików”) zatwierdza adresy wybrane (✎) we wszystkich grupach, zmienia nazwy wszystkich zatwierdzonych zdjęć i zapisuje zakładkę w Excelu listy — po jednym potwierdzeniu.
8. Pod przyciskiem widać liczbę zdjęć i „zapis do Excela”, gdy lista budynków jest wczytana.
9. **Cofnij ostatnie** (dawniej „Cofnij zmianę”) cofa ostatnią decyzję adresową w bieżącym oknie albo przywraca poprzednie nazwy z ostatniej transakcji po potwierdzeniu. Do przywrócenia nazw zachowaj dziennik zmian w folderze zdjęć.

Obok, w tej samej ramce (od 12.7): **Otwórz Excel** (zapisuje i od razu otwiera plik listy). Od wersji 12.5 nie ma osobnego „Zapisz Excel” — zapis dzieje się sam. Od 12.7 nie ma też osobnego przycisku „Mapa trasy”: całą trasę pokazuje przycisk **Trasa** pod mapą, a na cały ekran — **Otwórz w nowym oknie ↗**. Mapa w prawym panelu sięga do samego dołu okna.

**Nazwy na liście (od wersji 12.4):** zatwierdzone zdjęcia („Gotowe do zmiany nazwy”) pokazują od razu nową nazwę, a pod nią drobnym drukiem obecną („obecnie: IMG…”). Po zmianie nazw zdjęcia nie znikają — przechodzą do sekcji **Zmienione nazwy** (z nową nazwą i „było: IMG…”). Tam adresu już się nie zmienia; aby przywrócić nazwy, użyj **Cofnij ostatnie**.

### Notatka (od wersji 12.4)

1. Wpisz tekst w polu **Notatka** (np. „Szafka Vectra uszkodzona”) i naciśnij Enter albo przejdź do innego pola — notatka zapisze się dla podświetlonych zdjęć (bez podświetlenia — dla całej grupy; przy kilku grupach zaznaczonych na liście — dla nich wszystkich).
2. Notatka jest widoczna pod nazwą zdjęcia (📝) i trafia do kolumny **Notatka** w zakładce „Dokumentacja zdjęciowa” w Excelu listy.
3. Zaznacz **dodaj do nazwy pliku**, aby notatka trafiła do nowej nazwy, za adresem (długie notatki są skracane do 40 znaków). Domyślnie wyłączone.
4. Notatka zostaje po zmianie nazwy pliku. Aby ją usunąć, wyczyść pole i naciśnij Enter.
5. Notatka nie jest zapisywana w środku zdjęcia (EXIF) — to planowany kolejny krok.

### Kiedy najbliższy adres zostaje do sprawdzenia

Program porównuje odległości od punktu GPS zdjęcia do dwóch najbliższych różnych pełnych adresów. Liczy różnicę między odległością drugiego i pierwszego adresu. Jeżeli różnica wynosi **od 0 m do mniej niż 8 m**, przycisk **Wybierz najbliższe adresy** pozostawia zdjęcie do ręcznego sprawdzenia. Przy różnicy **8 m lub większej** przygotowuje propozycję najbliższego adresu. Gdy dostępny jest tylko jeden pełny kandydat, może go zaproponować bez porównania.

- **9 m i 12 m** dają różnicę **3 m**. Program pozostawia zdjęcie do sprawdzenia.
- **9 m i 17 m** dają różnicę **dokładnie 8 m**. Program proponuje adres oddalony o 9 m.

Próg 8 m dotyczy różnicy odległości, a promień wyszukiwania określa, jak daleko od zdjęcia program szuka kandydatów. Wybraną propozycję nadal trzeba zatwierdzić przed zmianą nazwy.

### Propozycje adresów

- Propozycji jest najwyżej 5: u góry do 2 szerokich przycisków z najmocniejszymi wskazówkami (podpowiedzi z sąsiednich zdjęć, ★ zalecany, z listy i w kadrze), u dołu 3 adresy według GPS zdjęcia.
- **Zielona obwódka** oznacza propozycję, którą program uznał za najlepszą.
- Propozycje liczone są ze wszystkich zaznaczonych zdjęć grupy. „4/6 zdj.” znaczy, że dla 4 z 6 zdjęć ten adres jest najlepszy. Odznacz zdjęcie, które nie pasuje — propozycje przeliczą się od razu.
- Gdy w promieniu wyszukiwania nie ma adresu, program pokazuje najbliższe adresy do 60 m (punkt adresowy bywa przy wejściu lub w środku budynku).

### Zaznaczanie zdjęć i klawiatura

- Pole wyboru przy zdjęciu decyduje, czy zdjęcie bierze udział w zatwierdzeniu. **Shift + kliknięcie** podświetla zakres, **Ctrl + kliknięcie** dodaje lub usuwa pojedyncze zdjęcie, **Ctrl + A** podświetla wszystkie zdjęcia grupy.
- Klawiatura (mysz działa jak dotąd): **1–5** wybiera propozycję, **Enter** zatwierdza, **strzałki góra/dół** przełączają grupy. W polach tekstowych klawisze działają jak zwykle.
- Po zatwierdzeniu program przechodzi do następnej grupy wymagającej decyzji.
- **Sortuj: Adres / Czas** nad listą grup. „Czas” układa grupy w kolejności chodzenia po terenie (godzina na początku nazwy, nagłówki dni). Grupa oznaczona „⚠ w trakcie serii” powstała ze zdjęć zrobionych w czasie zamrożonego GPS tym samym telefonem — to często ten sam budynek.
- W polach Miejscowość / Ulica / Numer Enter przechodzi do następnego pola. Zatwierdza Enter poza polami albo Ctrl + Enter.
- **Wybierz na mapie / zobacz kierunki** (mapa wyboru adresu) pokazuje zdjęcia podświetlone na niebiesko (co najmniej 2), w przeciwnym razie zaznaczone ✔.
- **📂 Pokaż w folderze** (w nagłówku grupy) otwiera Eksplorator z podświetlonymi zdjęciami. Prawy przycisk myszy na zdjęciu pokazuje w folderze to jedno zdjęcie.
- Kliknięcie miniatury otwiera podgląd w oknie wielkości zdjęcia; **Powiększ / dopasuj** i kółko myszy powiększają, strzałki lewo/prawo przechodzą między zdjęciami.

## Prawy panel: Podgląd, Mapa, Informacje, Tabela (od wersji 12.5)

1. Po prawej stronie okna „Sprawdź i zmień nazwy” są cztery zakładki: **Podgląd** (duże zdjęcie, kliknięcie powiększa), **Mapa**, **Informacje** i **Tabela**.
2. Strzałka **⇥** w rogu zwija panel do wąskiego paska z symbolami (▣ ⌖ ⓘ ▦). Kliknięcie symbolu albo **⇤** rozwija panel. Gdy okno jest węższe niż ok. 1280 punktów, panel zwija się sam.
3. **Mapa** pokazuje zdjęcia bieżącej grupy: kropka to miejsce zdjęcia, klin to kierunek (z kątem). Kliknij mapę i wybierz „Użyj adresu w tym miejscu”, a adres trafi do pól Miejscowość / Ulica / Numer. Od 12.7: **kliknięcie klina** (stożka) zdjęcia podświetla to zdjęcie na liście (Ctrl + klik dokłada kolejne), a klin się pogrubia; potem kliknij kulkę budynku → **Wybierz ten budynek** i adres dostaną podświetlone zdjęcia (✎). Po podświetleniu zdjęć na liście mapa sama się do nich przybliża — z zapasem co najmniej 100 m dookoła i z budynkami z propozycji; gdy sam przesuniesz mapę, nie przeskakuje, dopóki nie zmienisz podświetlenia. Przycisk **Trasa** pokazuje całą trasę i budynki z listy; legenda trasy ma zwijane sekcje **Trasa** i **Budynki z listy** (program pamięta, które są rozwinięte). Podkład zmienisz ikoną warstw w prawym górnym rogu mapy (domyślnie mapa ulic Esri; są też OpenStreetMap, ortofotomapa, mapa topograficzna i działki). Za granicą warstwy Geoportalu są wyłączone. **Otwórz w nowym oknie ↗** (dawniej „Przeglądarka ↗”) otwiera tę samą mapę — grupę albo trasę — w przeglądarce, na cały ekran; **OSM** i **Geoportal** otwierają miejsce zdjęcia w tych serwisach.
4. **Informacje**: dane zapisane w zdjęciu (EXIF, IPTC, XMP) w zwijanych sekcjach. **Kopiuj wszystko** kopiuje je do schowka.
5. **Tabela**: zakładka „Dokumentacja zdjęciowa” tak, jak będzie w Excelu (stan, daty, liczba zdjęć, notatki), bez otwierania pliku.

## Zatwierdzanie i zmiana nazw jednym przyciskiem (od wersji 12.5)

1. Kliknij propozycję adresu albo wpisz adres. Grupa dostaje symbol **✎** (wybrany).
2. Kliknij **✔ Zatwierdź i zmień nazwy** na dole. Program pokaże jedną listę do potwierdzenia, zatwierdzi wybrane adresy we wszystkich grupach, zmieni nazwy i zapisze zakładkę w Excelu.
3. **↶ Cofnij ostatnie** cofa zmianę nazw (a następne kliknięcie — zatwierdzenie adresów).
4. Jeśli plik listy jest otwarty w Excelu, na dole pojawi się żółte ostrzeżenie. Zamknij Excela — program zapisze zmiany sam.
5. Symbole przy grupach: ○ bez adresu, ✎ wybrany, ✔ zatwierdzony, ● nazwy zmienione.

## Pobieranie i przechowywanie PRG

PRG to Państwowy Rejestr Granic. GPS Renamer korzysta z granic województw i punktów adresowych Głównego Urzędu Geodezji i Kartografii (GUGiK). [PRG w Geoportalu](https://www.geoportal.gov.pl/pl/dane/panstwowy-rejestr-granic-prg/)

- **Zdjęcia z jednego województwa:** jeśli wszystkie punkty i ich obszary wyszukiwania mieszczą się w jednym województwie, program korzysta z bazy tego województwa. Pobierze jedną paczkę tylko wtedy, gdy brakuje tej bazy.
- **Zdjęcia z kilku województw:** program ustala, które województwa są potrzebne, i pobiera brakujące paczki dla każdego z nich. Zdjęcie zrobione przy granicy województw może wymagać bazy po obu stronach granicy.
- **Pierwsza analiza w nowym regionie:** pobieranie i przetwarzanie dużej paczki do bazy SQLite może potrwać. W komunikatach pojawia się nazwa województwa i etap pobierania lub importu. Pozostaw analizę uruchomioną albo użyj **Zatrzymaj**, jeśli chcesz przerwać.
- **Kolejne analizy:** gotowe bazy `prg-<TERYT>.sqlite` są używane ponownie, bez ponownego pobierania. Program nie odświeża automatycznie istniejących baz. Wspólny katalog to `%ProgramData%\GPS Renamer\PRG`. Gdy go nie ma, aplikacja korzysta z `%LOCALAPPDATA%\GPS Renamer\PRG`. Deinstalacja pozostawia wspólne bazy na dysku. Przycisk **Wyczyść cache** dotyczy pamięci podręcznej adresów w folderze zdjęć oraz pobranych obszarów OpenStreetMap.

## Internet i prywatność

Z gotowymi bazami PRG dopasowanie adresów odbywa się na komputerze. Jeśli brakuje paczki, program może spróbować pobrać ją z GUGiK także wtedy, gdy **Geokodowanie online** jest wyłączone. Zapytanie o paczkę wskazuje kod województwa. Jeśli pobranie się nie uda, w komunikatach pojawi się informacja o brakującym regionie. Możesz sprawdzić dostępne wyniki, uzupełnić adres ręcznie lub ponowić analizę po odzyskaniu połączenia.

**Geokodowanie online** jest domyślnie wyłączone. Po jego włączeniu i potwierdzeniu program może przekazać współrzędne lub obszar wyszukiwania do Nominatim i Overpass. Ręczne otwarcie mapy OSM, sprawdzenie punktu w Geoportalu albo kliknięcie „Szukaj adresu orientacyjnie w OpenStreetMap” (zdjęcia z zagranicy) może wysłać współrzędne, obszar lub szukany adres niezależnie od przełącznika. Pliki zdjęć pozostają na komputerze. Publiczne usługi OSM mają ograniczenia użycia. Overpass jest odpytywany „po obszarach” (jedno zapytanie na ok. 1 km), a pobrane obszary są pamiętane przez 30 dni, co ogranicza błędy 502 i 429. [Polityka Nominatim](https://operations.osmfoundation.org/policies/nominatim/) · [© OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright)

## Lista obiektów (od wersji 12.0)

- Na pierwszym ekranie, w polu **Lista obiektów**, kliknij **Wczytaj…** i wskaż tabelę Excel (.xlsx) lub CSV z adresami budynków do udokumentowania. Program sam rozpoznaje potrzebne kolumny (miejscowość, ulica, numer, kody TERYT, współrzędne, liczba lokali) i pokazuje je do potwierdzenia. Pozostałe kolumny pomija. Listy w PDF najpierw zapisz jako Excel.
- Wystarczy też prosta tabela: kolumny „Miejscowość”, „Ulica”, „Nr” albo jedna kolumna z adresem („Braniewo, Elbląska 18B”). Skróty („ul.”, „Al.”, „Gen.”) i brak imienia w nazwie ulicy („Mickiewicza”) są rozpoznawane.
- Numery zamienione przez Excela na daty (np. „12-14” → 2014-12-01) są naprawiane automatycznie.
- Lista **nie zmienia sprawdzania konkurencyjnych adresów**. Pewny adres spoza listy trafia do sprawdzenia z powodem „Adres spoza listy obiektów”.
- **★ Zalecany wybór**: budynek z listy, na który był skierowany aparat (zdjęcie z kierunkiem z Open Camera), jest pokazywany na górze propozycji, także wtedy, gdy najbliższy adres jest za aparatem. Wymaga zatwierdzenia.
- Propozycja, którą program uznał za najlepszą, ma **zieloną obwódkę** i stoi pierwsza.
- Przy propozycjach widać oznaczenia: „✔ lista”, „✖ spoza listy”, „◎ w kadrze” (aparat był skierowany na ten budynek), „– obok kadru”, „✖ za aparatem”, „★ ZALECANY”.
- Projekt jest zapisywany w folderze `%LOCALAPPDATA%\GPS_Renamer\Projekty`. Program pamięta zatwierdzone zdjęcia z kolejnych wyjazdów i po każdej analizie zapisuje `kontrola_kompletnosci.csv`: udokumentowane budynki, zdjęcia do zatwierdzenia, budynki **pominięte w pobliżu wyprawy** i jeszcze nieodwiedzone.
- **Odłącz** wyłącza listę; zapisany projekt zostaje i można go wczytać ponownie.
- Po wczytaniu tytuł bloku pokazuje nazwę listy, a okno sprawdzania licznik, np. „27/698 udokumentowanych”. Wczytanie i odłączenie listy jest potwierdzane w komunikatach programu.

## Stany budynków i zakładka w Excelu (od wersji 12.3)

Każdy budynek z listy obiektów ma jeden z trzech stanów — taki sam na mapie trasy, w Excelu i w raporcie kompletności:

| Znak | Stan | Na mapie trasy | W Excelu |
|---|---|---|---|
| ✔ | **Udokumentowany** — zdjęcia mają już zmienione nazwy | zielona kulka | zielona komórka |
| ◐ | **Zdjęcia czekają na zapis** — zdjęcia dopasowane do budynku, ale nazwy nie są jeszcze zmienione | czerwona kulka z zieloną obwódką | żółta komórka |
| ✖ | **Brak zdjęcia** | czerwona kulka | czerwona komórka |

Cofnięcie zmiany nazw przywraca stan ◐. Zdjęcia zatwierdzone w wersjach 12.0–12.1 liczą się jako udokumentowane.

**Zakładka „Dokumentacja zdjęciowa” w Excelu:**

1. Zakładka zapisuje się **sama** po każdym kliknięciu **✔ Zatwierdź i zmień nazwy** i po **Cofnij ostatnie** w oknie sprawdzania. Na dole okna widać krótki wynik, np. „Excel ✔ 45 · ◐ 3 · ✖ 650”.
2. Jeśli plik listy jest otwarty w Excelu, program pokaże „Excel: zamknij plik”. Zamknij plik — od wersji 12.5 program sam ponawia zapis po zamknięciu pliku (żółte ostrzeżenie na dole okna znika).
3. **Otwórz w Excelu** (pierwszy ekran, blok „Lista budynków”) albo **Otwórz Excel** (okno sprawdzania, dolna belka — najpierw zapisuje) otwiera plik w Excelu od razu na tej zakładce. Pod blokiem listy widać stan: „Lista: ✔ 12 · ◐ 3 · ✖ 25 z 40”.
4. Program zapisuje w pliku listy zakładkę **„Dokumentacja zdjęciowa”**: ID (`fid`), województwo, miasto, ulica, numer, stan, data zdjęć, liczba zdjęć i uwagi. Na górze jest linijka „Stan na: data, godzina”, a filtry są włączone.
5. W kolumnie **Uwagi** możesz pisać własne notatki — przy kolejnym zapisie program ich nie nadpisze.

Pierwsza zakładka (ta, z której korzysta QGIS) zostaje bez zmian w danych. Przed każdym zapisem program robi kopię pliku w folderze projektu (`%LOCALAPPDATA%\GPS_Renamer\Projekty\<nazwa>\Kopie_Excela`, ostatnie 20 kopii). Jeśli plik jest otwarty w Excelu, program o tym powie i niczego nie zapisze. Dla listy w CSV powstaje obok osobny plik `<nazwa>_dokumentacja.xlsx`. Pliki z makrami (.xlsm) nie są zmieniane. Uwaga: wykresy i obrazki wstawione do pliku listy mogą nie przetrwać zapisu — w razie potrzeby są w kopii.

**Mapa trasy** pokazuje budynki z listy w kolorach stanów. Kliknięcie kulki otwiera dymek z adresem, ID, stanem, liczbą i datami zdjęć. Przełącznik w legendzie **„Pokaż: przy trasie / wszystkie z listy”** zmienia, czy widać tylko budynki do 30 m od trasy, czy całą listę.

## Kilka list obiektów (od wersji 12.3)

- Każda wczytana lista (np. Braniewo, Olsztyn) zostaje zapamiętana. W bloku „Lista obiektów” pojawia się rozwijana lista.
- **Automatycznie** (domyślnie): po każdej analizie program wybiera listę, której miejscowości pasują do zdjęć.
- Wybranie konkretnej listy wyłącza wybór automatyczny, dopóki nie wybierzesz znowu „Automatycznie”.
- Ponowne wczytanie tej samej listy (np. z nową kolumną `fid` z QGIS-a) zachowuje dotychczasowy postęp.

## Ręczne wpisywanie adresu (od wersji 12.3)

- **Podpowiedzi:** w polu **Ulica** zacznij pisać (np. „Buk”) — na górze są ulice z listy obiektów (✔ lista), niżej ulice z PRG w okolicy zdjęcia. W polu **Numer** podpowiedzi pokazują odległość od zdjęcia i ID budynku z listy, np. „2 · 85 m · ✔ 1234”. Działa bez internetu.
- **Klik na mapie:** otwórz zakładkę **Mapa** w prawym panelu (od 12.5; bez Qt WebEngine — **Wybierz na mapie / zobacz kierunki** w przeglądarce), kliknij budynek albo dowolne miejsce na mapie i wybierz **Użyj adresu w tym miejscu** (albo **Wybierz ten budynek** przy kulce z listy). Program wpisze najbliższy adres — najpierw budynek z listy do 25 m, potem najbliższy punkt PRG — w pola Miejscowość / Ulica / Numer tej grupy zdjęć, dla której otwarto mapę. Pola podświetlą się na żółto, a nad nimi pojawi się zielony pasek **„📍 Wybrano z mapy: …”** z przyciskiem **Zatwierdź adres z mapy** — kliknij go, aby zatwierdzić. Mapa w przeglądarce też pokazuje, co program wpisał (np. „✔ Wpisano w programie: Olsztyn, Jerzego Bukowskiego 2”). Okno „Sprawdź i zmień nazwy” musi być otwarte; mapę podaje sam program (adres 127.0.0.1), połączenie działa tylko na tym komputerze.
- Na mapie wyboru adresu są też budynki z listy w promieniu 300 m, w kolorach stanu (✔ / ◐ / ✖).

## Sortowanie według czasu i kilka aparatów (od wersji 12.3)

- Przyciski **Sortuj: Adres / Czas** zajmują całą szerokość.
- Przy **Czas** i co najmniej dwóch aparatach pojawia się drugi rząd: **Wszystkie aparaty** i przycisk każdego aparatu (marka u góry, model niżej, kropka w kolorze trasy z mapy trasy). Wybór aparatu pokazuje tylko jego zdjęcia — przydatne, gdy dwie osoby fotografują w różnych częściach miasta. Przy sortowaniu według adresu aparat nie ma znaczenia.

## Kierunek zdjęcia (od wersji 12.0)

- Program odczytuje z EXIF kierunek, w którym był skierowany aparat. Zapisuje go m.in. aplikacja **Open Camera** (Android) po włączeniu w ustawieniach opcji **Zapisuj dane lokalizacji**, **Zapisuj kierunek kompasu** i **Wymagaj danych geolokalizacji**. Fabryczne aplikacje aparatu zwykle tego nie robią.
- Kierunek może tylko **obniżyć** pewność propozycji. Jeśli pewny adres leży za aparatem albo poza kadrem, a w kierunku zdjęcia jest inny budynek do 18 m, zdjęcie trafia do sprawdzenia z powodem „Aparat skierowany na …”.
- Kierunek z kompasu jest magnetyczny; program dolicza deklinację (ok. 5,5–7,5° w Polsce). Kompas telefonu myli się zwykle o 10–20°, dlatego przed wyjazdem w teren warto go skalibrować ruchem telefonu w kształcie ósemki.
- Przycisk **Wybierz na mapie / zobacz kierunki** (do 12.1 „Mapa kierunków”) w oknie sprawdzania otwiera w przeglądarce mapę z polem widzenia aparatu (kolorowy klin dla każdego zdjęcia) i propozycjami adresów dla zdjęć z wybranej grupy. Do podkładu mapy potrzebny jest internet.
- Raport ma nowe kolumny: kierunek zdjęcia, adres w kierunku zdjęcia, zgodność kierunku, nachylenie aparatu i wiek pozycji GPS. „Pozycja GPS nieaktualna” oznacza, że telefon wpisał pozycję zmierzoną ponad 15 s przed zdjęciem — przy przechodzeniu między budynkami może to być pozycja poprzedniego budynku.
- Mapa wyboru adresu pokazuje tylko zdjęcia zaznaczone w grupie (bez zaznaczeń — całą grupę). Warstwa budynków EGiB jest włączona od razu.
- Każde zdjęcie ma na mapie własny kolor. Od wersji 12.3 ten sam kolor ma **pasek z lewej strony zdjęcia** na liście w oknie sprawdzania; kolor zależy od miejsca zdjęcia w grupie, więc nie zmienia się, gdy zaznaczysz tylko część zdjęć. Lista zdjęć w legendzie pomaga znaleźć to, które „patrzy” na inny budynek — takie zdjęcie odznacz w grupie i przypisz osobno. Gdy kilka zdjęć ma tę samą pozycję, przy kropce jest ich liczba.

## Zdjęcia z wnętrz i zamrożony GPS (od wersji 12.0)

W budynku telefon często nie widzi satelitów i wpisuje do kolejnych zdjęć tę samą, starą pozycję. Program wykrywa to (identyczne współrzędne przez kilka minut) i oznacza zdjęcia „Pozycja GPS zamrożona”. Adres trzeba wtedy wybrać samodzielnie. Pomaga podpowiedź „⇠ zdjęcie z 10:13” — adres zdjęcia zrobionego chwilę wcześniej na zewnątrz. Dlatego przed wejściem do klatki zrób jedno zdjęcie budynku z zewnątrz, najlepiej z numerem.
Program bierze też zdjęcie zrobione tuż po wyjściu z budynku. Gdy zdjęcie „przed” i „po” wskazują ten sam adres, przycisk „⇠ przed i po ⇢” dostaje zieloną obwódkę.

Propozycji jest najwyżej 5: u góry do 2 szerokich (najmocniejsze wskazówki), u dołu 3 adresy według GPS zdjęcia.

## Trasa, GPX i statystyki aparatów (od wersji 12.1)

- **Mapa trasy** (okno sprawdzania, przycisk **Trasa** pod mapą; na cały ekran — **Otwórz w nowym oknie ↗**) pokazuje trasę każdego telefonu w kolejności czasu, w osobnym kolorze, z godzinami i długością. Zdjęcia z zamrożonym GPS są pustymi kółkami poza linią trasy.
- **Co pominąłem:** przy wczytanej liście obiektów czerwone znaczniki pokazują budynki z listy do 30 m od trasy, które nie mają jeszcze zdjęcia — przydatne przed kolejnym wyjazdem.
- **Trasa z zegarka lub telefonu (GPX)** (pierwszy ekran, osobny blok obok listy budynków): **Wczytaj…** dodaje plik GPX z zapisem trasy (np. OsmAnd, Geo Tracker, zegarek) — można zaznaczyć kilka plików naraz albo dodawać je po kolei. Z rozwijanej listy wybierz **Wszystkie trasy** albo jeden plik. **Odłącz** odłącza wybraną trasę (przy „Wszystkie trasy” — wszystkie). Pod blokiem widać np. „Trasy: 2 pliki · 14,2 km · 08:05–13:40”. Po zmianie trasy uruchom analizę ponownie.
- **Trasa z zegarka przez Stravę:** na zegarku uruchom trening (np. „Spacer na zewnątrz”) na początku obchodu i zakończ po nim — zwykłe liczenie kroków nie zapisuje trasy. Potem na stronie strava.com otwórz aktywność i z menu „…” wybierz **Export GPX** (eksport działa tylko na stronie, nie w aplikacji). Zdjęcia bez GPS lub z zamrożonym GPS dostaną podpowiedź „⌖ trasa GPX” — adres najbliższy pozycji na trasie w chwili zdjęcia (do 40 m). Przycisk **Odłącz** odłącza trasę.
- **Statystyki aparatów** (przycisk na dole pierwszego ekranu): porównanie telefonów zbierane ze wszystkich analiz. Najważniejsza kolumna to „Odległość od zatwierdzonego adresu” — prawdziwa celność GPS telefonu. Dane są w `%LOCALAPPDATA%\GPS_Renamer\Statystyki`, nie w folderze zdjęć.


**Trasa z zegarka a adresy (od 12.5):**
1. Program sam wykrywa, o ile zegar zegarka różni się od zegara telefonu (do 3 minut), i to wyrównuje. Informacja pojawia się w komunikatach.
2. Gdy pozycja z telefonu i z zegarka różnią się o ponad 30 m, zdjęcie trafia do sprawdzenia z opisem „telefon i zegarek różnią się o … m”, a adres z trasy jest drugą propozycją.
3. Gdy telefon zapisał pozycję sprzed ponad 15 s (stara pozycja), adres z trasy zegarka jest pierwszą propozycją.
4. Trasa nigdy sama nie zatwierdza adresu — tylko podpowiada albo kieruje do sprawdzenia.

**Przejazdy (od 12.5):** gdy między dwoma kolejnymi zdjęciami jest skok szybszy niż marsz (ponad 8 km/h i co najmniej 150 m, np. przejazd samochodem w drugi rejon), mapa trasy nie rysuje go jako trasy pieszej. Widać go jako cienką kropkowaną linię, a w legendzie „km pieszo” liczone są tylko odcinki piesze.

**Kilka dni w jednym folderze (od 12.5):** mapa trasy dzieli zdjęcia na dni. Na start widać tylko ostatni dzień. W legendzie zaznacz pola przy innych datach albo kliknij „pokaż wszystkie”; „tylko ostatni” wraca do widoku jednego dnia. Przerwa w zdjęciach dłuższa niż 30 minut urywa linię trasy. Pod listą dni jest **podsumowanie** zaznaczonych dni: czas w terenie, km pieszo i tempo, liczba zdjęć na godzinę, udokumentowane budynki (i ile minut na budynek) oraz przejazdy.

**Folder z trasami (od 12.6):** w bloku „Trasa z zegarka lub telefonu (GPX)” kliknij **Wczytaj… → Folder z trasami…** i wskaż folder, do którego zapisujesz pliki GPX (np. eksporty ze Stravy). Przy każdej analizie program sam weźmie z niego trasy z dni, w których zrobiono zdjęcia (także z podfolderów, jeden poziom w głąb). **Wczytaj… → Pliki GPX…** dodaje pojedyncze pliki jak dotąd. **Odłącz** (gdy nie ma wczytanych plików) odłącza folder.

## Zdjęcia z zagranicy (od wersji 12.6)

Baza PRG obejmuje tylko Polskę, więc za granicą program nie zna numerów budynków. Zamiast tego:
1. W bloku „Propozycje adresów” pojawia się **adres orientacyjny z OpenStreetMap** (oznaczenie „OSM ≈” i odległość): najbliższa ulica z numerem, a gdy w pobliżu nie ma ulic — nazwa miejsca, np. jeziora lub parku.
2. Gdy **Geokodowanie online** jest wyłączone, kliknij **Szukaj adresu orientacyjnie w OpenStreetMap** — dopiero wtedy program wyśle współrzędne zdjęcia do OpenStreetMap.
3. Nazwy miejscowości i ulic są miejscowe, jak na mapie i tablicach (np. „Kaunas”, nie „Kowno”); nazwa kraju („Litwa”) jest po polsku na początku nazwy pliku.
4. Za granicą nie ma przycisku Geoportal i licznika listy budynków.
5. Adres orientacyjny nigdy nie jest wybierany sam — kliknij go, popraw w polach, jeśli trzeba, i zatwierdź.

## Instalacja i aktualizacja

Od wersji 12.3 program raz na dobę sprawdza na GitHubie, czy jest nowsza wersja. Jeśli jest, pokazuje okienko z przyciskiem **Otwórz stronę pobierania** (albo „Nie przypominaj o tej wersji”). Program niczego nie pobiera ani nie instaluje sam; bez internetu po prostu nic nie pokazuje.

Program instaluje się w jednym folderze **GPS Renamer**. Nowa wersja aktualizuje poprzednią w tym samym folderze (wybierz ten sam folder nadrzędny). Starsze instalacje z numerem wersji w nazwie („GPS Renamer 11.0”, „GPS Renamer 12.0”) odinstaluj raz ręcznie — bazy PRG, ustawienia, projekty list i statystyki zostają.

## Kraj w nazwie pliku (od wersji 12.0)

Przycisk „Kraj” w bloku „Kolejność w nazwie pliku”:
- **wyłączony** (domyślnie) — nazwa kraju pojawia się tylko przy zdjęciach zrobionych za granicą;
- **włączony** — każda nazwa zaczyna się od kraju, także „Polska”.

## Wznawianie pracy i cofanie

- Jeśli analiza trwa, sprawdź panel **Komunikaty programu**. Pokazuje odczyt EXIF, pobieranie PRG, import i informację o zakończeniu. Po zatrzymaniu poczekaj, aż przycisk rozpoczęcia analizy znów będzie dostępny.
- Przed zmianą nazw zrób kopię zdjęć. Przycisk **Cofnij ostatnie** może cofnąć ostatnią decyzję adresową albo przywrócić nazwy z ostatniej transakcji po potwierdzeniu. Zachowaj `GPS_Renamer_dziennik_zmian.json` w folderze zdjęć.
- `GPS_Renamer_Dane` zawiera dane robocze, w tym wyniki i pamięć podręczną. Raport i dziennik mogą zawierać nazwy plików, adresy lub współrzędne. Sprawdź je przed udostępnieniem.

Copyright © 2026 Rafał Kotyła. Program jest udostępniony na licencji GNU General Public License w wersji 3 lub (według wyboru) dowolnej późniejszej — tekst licencji w pliku LICENSE.

Autorzy: Rafał Kotyła — kierownik projektu; programiści AI — ChatGPT (pierwsze wersje, kompilacja dla Windows) i Claude (rozwój od wersji 12).

## Błędy programu (od wersji 12.7)

Gdy w programie wystąpi nieprzewidziany błąd, nie znika on już po cichu: krótki komunikat pojawia się na czerwono w pasku okna „Sprawdź i zmień nazwy” (i w dzienniku okna głównego), a szczegóły trafiają do pliku **bledy.log** w folderze ustawień programu (ścieżka jest w komunikacie). Ten plik warto dołączyć do zgłoszenia błędu.
