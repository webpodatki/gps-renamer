# Zmiany w wersji 14.0 (względem 12.7)

Wersja 14.0 to nowy, prostszy wygląd programu i porządek „pod spodem”. **Żadna funkcja 12.7 nie zniknęła**, a stare pliki (Excel listy, dziennik zmian, pamięć podręczna, projekty list) działają dalej. Numer 13 pominęliśmy.

## Ekran główny — trzy kafelki i jeden przycisk

1. Zamiast kilku bloków ustawień są **trzy równe kafelki: Zdjęcia | Trasy | Lista budynków**. Każdy mówi w dwóch linijkach, co jest wczytane (np. „48 zdjęć w folderze · z GPS 45 · bez GPS 3 · aparaty: 2”).
2. Jeden duży **Uruchom analizę**. W trakcie widać procent i nazwę etapu, **Wstrzymaj**, **Zatrzymaj** i sześć liczb.
3. Po analizie **samo otwiera się okno „Sprawdź i zmień nazwy”** (można to wyłączyć — wtedy jest przycisk „Sprawdź i zmień nazwy →”).
4. **Przykładowa nazwa** i krótki pasek „Promień 25 m · PRG offline · Online wyłączone · zmień ⚙”.
5. Podsumowanie i komunikaty schowane pod **▸ Szczegóły** (wąska kolumna liczb, szerokie komunikaty).
6. Odłączanie trasy i listy — małym **×** w rogu kafelka. Przyciski bez danych są wyszarzone.
7. Na dole tylko **Utwórz raport** i **Wyczyść cache**, a nad nimi lista **Ostatnie prace** z przyciskiem **Kontynuuj** (opis niżej).

## Nowe okno „Ustawienia nazwy i wyszukiwania”

- Zakładka **Nazwa**: Od miejsca / Od daty, pola **Kraj, Aparat, fid budynku, Notatka**, podgląd nazwy na żywo, **Przywróć domyślne**, „Po analizie sam otwórz Sprawdź”.
- Zakładka **Wyszukiwanie**: promień 25–200 m i „Geokodowanie online” w jednym rzędzie, z dopiskiem, że wysyłane są tylko współrzędne.
- Zakładka **Trasy**: folder z trasami i informacja o Stravie (w jednej z kolejnych wersji).

## fid budynku w nazwie pliku

`Braniewo - 700-lecia - 39 - fid 4127 - Canon EOS R6 - 2026-11-26 - 10-00 - 001.jpg` — fid dopisywany tylko, gdy adres pochodzi z listy budynków. fid widać też w propozycjach, w pasku „Adres dla grupy” i na mapie.

## Okno „Sprawdź i zmień nazwy”

1. **Trzy kolumny: lista ok. 23%, zdjęcia ok. 32%, mapa ok. 45%** szerokości. Suwaki zapamiętują proporcje, kolumny zachowują je przy zmianie rozmiaru okna. Na wąskim ekranie mapa zwija się do paska.
2. U góry **pasek etapów „Dane › Sprawdź › Gotowe”** i licznik **„Zatwierdzone 3 z 9 grup · 31 z 48 zdjęć”** z paskiem postępu — zgodny z filtrem „Gotowe”.
3. Zamiast ptaszka „Tylko wymagające decyzji” — **filtry z liczbami: Decyzja · Pewne · Gotowe · Pominięte**.
4. Przy sortowaniu „Czas” — **bloki trasy** z godzinami i kilometrami; **skok ≥ 300 m** między kolejnymi zdjęciami zaczyna nowy blok (na mapie trasy taki skok nie jest już łączony długą prostą linią).
5. **Propozycje z fid i źródłem**: „700-lecia 39 · fid 4127 / z listy ✔ · 27 m · 4/4 zdj.”; najlepsza w **niebieskiej** ramce.
6. **„✔ Zatwierdź grupę”** wyróżniony, obok **„Nazwa obszaru”**, w jednym rzędzie z polami adresu.
7. Dolna belka równo z kolumnami: **[Wybierz najbliższe][Zatwierdź pewne]** pod listą, **[Zmień nazwy i zapisz Excel · N zdjęć][↶ Cofnij][Otwórz Excel]** pod zdjęciami.
8. **Podgląd: Dopasuj / 100%.**
9. Pod mapą na całą szerokość: **Grupa, Trasa, Mapa w nowym oknie ↗, OSM ↗, Geoportal ↗**. Geoportal otwiera teraz **mapy.geoportal.gov.pl w przeglądarce w miejscu zdjęcia**. Dociąganie punktów adresowych GUGiK dzieje się samo przy „Geokodowaniu online”, a bez niego — przyciskiem przy braku propozycji.
10. **Mapa przybliża się ciaśniej**: ok. 40 m dookoła podświetlonych zdjęć, tylko propozycje do 60 m (dawna łatka 12.8). Napis „Pomiń” nigdy nie jest ucinany.

## Jedna paleta kolorów

Szary — bez adresu · bursztyn — wymaga decyzji · niebieski — wybrany (✎) i najlepsza propozycja · **zielony — tylko zatwierdzone (✔)** · fiolet — zapisane (●, nazwy zmienione). Te same kolory na liście, mapie, w legendach i w Excelu (udokumentowany budynek ma teraz fioletową komórkę i kulkę).

## Trasy z zegarka w formacie FIT

„Wczytaj GPX / FIT…” i „Folder z trasami” czytają także pliki **FIT** (Garmin, Coros, Suunto…) — bez dodatkowych programów.

## Bezpieczeństwo zapisu

- Przegląd kolejności: dziennik przed zmianą nazw, kontrola kolizji, plik zablokowany, przerwanie w połowie — wszystko da się cofnąć (nowe testy).
- Zablokowany plik (antywirus, podgląd Eksploratora) — kilka krótkich ponowień zamiast natychmiastowego przerwania; potem jasny komunikat, którego pliku dotyczy.
- Cofanie sprawdza, czy oryginalna nazwa nie została w międzyczasie zajęta.
- Błędy w wątku analizy też trafiają do `bledy.log` i do komunikatów.
- Stan pracy zapisywany w `GPS_Renamer_Dane\praca_gps_renamer.json` — z niego korzysta przycisk **Kontynuuj** na liście „Ostatnie prace”.

## Pomoc

Nowy, spójny przewodnik: „Pierwsze 5 minut”, okno Sprawdź (kolory, klawisze), trasy i Strava, lista budynków i fid, ustawienia, bezpieczeństwo, prywatność, FAQ.

## Dla programistów

- Nowe moduły: `app_core.py` (paleta, `NameModel`, bloki trasy, stan pracy, adres Geoportalu — bez Qt) i `qt_home.py` (kafelki, ikony, okno Ustawienia).
- Lista budynków pozostaje listą obiektów (`ObjectList`), UI bez zmian.
- Testy: `tests/test_14_0.py` (model nazwy, fid, notatka, bloki ≥ 300 m, FIT, stan pracy, Geoportal, przerwana zmiana nazw i cofnięcie, zgodność liczników). Razem 95 testów.
- Numer wersji 14.0 w oknie, README, Pomocy, instalatorze, deinstalatorze, `build.ps1` i User-Agent.

## Poprawki po pierwszym teście (13.12)

1. **Ostatnie prace i „Kontynuuj”** na ekranie głównym: program wczytuje folder, listę budynków, trasy i ustawienia, sam uruchamia analizę i otwiera okno Sprawdź na grupie, przy której przerwano pracę. Wybrane, a niezatwierdzone adresy (✎) i pominięte zdjęcia są zapamiętywane i wracają.
2. Propozycje adresów: **pierwszy wiersz to sam adres**, drugi „fid · z listy ✔”, niżej odległość i znaki; nic się nie ucina.
3. Po kliknięciu propozycji **podświetlenie się zwalnia**; kolejny klik bez podświetlenia trafia tylko do zdjęć jeszcze bez adresu.
4. **Filtr aparatu** pokazuje tylko zdjęcia wybranego aparatu (budynek sfotografowany dwoma telefonami = dwie grupy); „Wybierz najbliższe” i „Zatwierdź pewne” działają wtedy tylko na tym aparacie.
5. Przy włączonej **Trasie** klik w grupę na liście przybliża mapę trasy do jej zdjęć.
6. Legenda mapy grupy: opis stanów budynków (fiolet ✔, bursztyn ◐, czerwień ✖) i **zwijanie** (▾ w nagłówku).
7. **„Następna do decyzji ›”** nad listą grup (klawisz F3); klik w filtr (Decyzja, Pewne…) od razu wybiera pierwszą grupę.
8. Równe przyciski: filtry, aparaty (2 rzędy, gdy wąsko), propozycje w 3 równych kolumnach; pod podglądem zdjęcia także OSM i Geoportal.

## Poza 14.0 (plan)

**15.0:** zdjęcia z lasu i pól (propozycje: działka ewidencyjna, oddział leśny, nazwa obszaru), nakładki mapy „Działki” i „Lasy – oddziały”, obiekty terenowe (słupy, szafki), eksport do QGIS (GeoPackage EPSG:2180), nowa struktura danych i katalogów, trasy TCX i plan na jutro (GPX/KML). **Osobno, później:** Strava (wymaga płatnej subskrypcji), pełna obsługa zagranicy, wtyczka QGIS.
