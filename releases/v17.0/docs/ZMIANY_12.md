# GPS Renamer 12 — zmiany względem 11.0

Podstawa: źródła v11.0 (commit c742dcd). Zmiany przygotował Claude, 2026-12-07. Pełny przegląd funkcji: [FUNKCJE.md](FUNKCJE.md).

## Co nowego

1. **Kierunek zdjęcia z EXIF** (GPSImgDirection 17 / GPSImgDirectionRef 16), odczyt w `read_photo()`.
   - Kierunek magnetyczny (`M`) jest zamieniany na geograficzny przez doliczenie deklinacji (przybliżenie dla Polski 5,5–7,5°).
   - Ocena **dla każdego zdjęcia osobno** (`_write_report`), bo zdjęcia z tego samego punktu GPS mogą patrzeć w różne strony.
   - Tolerancja kadru: `max(35°, atan(8 m / d))`; „za aparatem” = różnica > 90°.
2. **Reguła ostrożności** (moduł `photo_direction.py`): pełny pewny adres przechodzi do sprawdzenia (zostaje sama ulica), gdy proponowany adres nie leży w kierunku zdjęcia, a inny adres w kierunku zdjęcia jest w granicy limitu numeru (18 m). Kierunek nigdy nie podnosi pewności. Bez konkurenta w kadrze nic się nie zmienia — zdjęcie może pokazywać słupek, mufę lub inny obiekt niebędący budynkiem.
3. **Nachylenie aparatu** z komentarza EXIF Open Camera (`Yaw:…,Pitch:…,Roll:…`) — kolumna diagnostyczna.
4. **Wiek pozycji GPS**: różnica między GPSTimeStamp a czasem zdjęcia. Kolumna „Pozycja GPS nieaktualna” przy > 15 s. Tylko diagnostyka (fabryczny aparat OnePlus 12 zapisywał pozycje sprzed 9–62 s, AGC 41–54 s, Open Camera 0 s).
5. **Zamienniki modeli** (`MODEL_ALIASES`): `OnePlus CPH2581` → `OnePlus 12`, żeby Open Camera i fabryczny aparat dawały ten sam identyfikator aparatu i tę samą nazwę w plikach.
6. Raport: nowe kolumny na końcu — „Kierunek zdjęcia (°)”, „Adres w kierunku zdjęcia”, „Zgodność kierunku”, „Nachylenie (°)”, „Wiek pozycji GPS (s)”, „Pozycja GPS nieaktualna”.
7. Pomoc (F1): sekcja „Kierunek zdjęcia”.
8. Numer wersji 12.0 w oknie, instalatorze i User-Agent; plik główny `GPS_Renamer_v12_0.py`. Instaluje się obok 11.0 (osobny folder i wpis w rejestrze).
9. Testy: `python tests/test_photo_direction.py` (6 testów, przechodzą).

10. **Lista obiektów** (moduł `object_list.py`, pole „Lista obiektów” na ekranie 1):
    - wczytywanie Excel/CSV, automatyczne rozpoznawanie kolumn po nagłówkach i zawartości, potwierdzenie przez użytkownika; obsługa jednej kolumny z adresem;
    - porównanie ulic odporne na skróty i brak imienia; numery z zakresami („12-14”, „54A-B”) i naprawa numerów zamienionych na daty;
    - projekt w `%LOCALAPPDATA%\GPS_Renamer\Projekty\<nazwa>` (`lista.json`, `postep.json`); zdjęcie rozpoznawane po czasie EXIF, aparacie i GPS, nie po nazwie pliku;
    - reguła: pewny adres spoza listy → sama ulica / do sprawdzenia („Adres spoza listy obiektów”); lista nie zawęża konkurencji;
    - **★ Zalecany wybór**: obiekt z listy w kierunku zdjęcia (do 60 m, jednoznaczny — drugi taki obiekt min. 8 m dalej); obniża pewność propozycji silnika, gdy wskazuje inny budynek; nigdy nie nadaje adresu automatycznie;
    - znaczniki przy propozycjach w oknie sprawdzania; zalecany wybór zawsze na górze;
    - po analizie `kontrola_kompletnosci.csv` (udokumentowany / zdjęcia do zatwierdzenia / pominięty w pobliżu wyprawy (≤ 50 m) / jeszcze nieodwiedzony) i podsumowanie w komunikatach;
    - raport: kolumny „Obiekt z listy” i „Zalecany wybór”; kandydaci w JSON mają pola `lista`, `kierunek`, `zalecany`.
11. Testy listy: `python tests/test_object_list.py` (5 testów, przechodzą). Sprawdzono na tabeli Braniewo (702 wiersze: 698 adresów rozpoznanych, 4 bez adresu pominięte).

12. **Mapa kierunków** (moduł `view_map.py`, przycisk „Mapa kierunków” w oknie sprawdzania obok „Mapa OSM” i „Geoportal”, które zostają bez zmian): plik HTML z mapą OSM (Leaflet z cdnjs) otwierany w przeglądarce — miejsce zdjęcia, klin pola widzenia ±35°, propozycje adresów z oznaczeniami (★, na liście, spoza listy). Dla całej wybranej grupy zdjęć.

13. **Kierunek w oknie sprawdzania** (po teście w Elblągu): każde zdjęcie z kierunkiem ma przy propozycjach oznaczenie „◎ aparat skierowany tutaj” / „– poza kierunkiem” / „✖ za aparatem” — także bez wczytanej listy. Budynek w kadrze dalej niż promień propozycji (do 60 m, `VIEW_POOL_M`) jest dokładany do propozycji (pole `poza_promieniem`). Grupy w oknie sprawdzania tworzy budynek w kierunku zdjęcia, więc zdjęcia z jednego miejsca w różne strony trafiają do różnych grup. Pewność adresu się nie zmienia.

14. **Licencja GNU GPL v3 (lub późniejsza)** zamiast MIT: plik `LICENSE` z pełnym tekstem GPL-3.0, nagłówki `SPDX-License-Identifier: GPL-3.0-or-later` w plikach `.py`, napisy w oknach, README i Pomocy. Właściciel praw: Rafał Kotyła. Wersje do 11.0 pozostają na MIT.
15. **Przycisk „Kraj”** w bloku „Kolejność w nazwie pliku”. Wyłączony (domyślnie): kraj dopisywany tylko do zdjęć zrobionych poza Polską, np. „Szwajcaria - Zurych - …”. Włączony: kraj w każdej nazwie, np. „Polska - Braniewo - …”. Kraj rozpoznawany jest offline: w Polsce z granic PRG, poza nią z mapy krajów Natural Earth (`countries.json.gz`, domena publiczna).
16. **Budynki EGiB** są od razu włączone na mapie kierunków.
17. **Mapa kierunków pokazuje tylko zaznaczone zdjęcia** grupy; gdy nic nie jest zaznaczone — całą grupę.
18. **Odległości w pełnych metrach** w pasku powodu, na przyciskach i w raporcie (np. „9 m” zamiast „8.88471295667661 m”).
19. **Okno nie obcina przycisków** — minimalna szerokość liczona z bloków ustawień.
20. **„Lista obiektów (opcja)”** — bez napisu „brak (opcjonalnie)”; po wczytaniu listy w tytule jej nazwa, obok liczba udokumentowanych obiektów.
21. **Kolorowe wiązki na mapie kierunków** — każde zdjęcie ma własny kolor; w legendzie lista zdjęć (kliknięcie pokazuje zdjęcie na mapie), po najechaniu wiązka się podświetla.
22. **Zielona obwódka nie trafia na adres „za aparatem”.**
23. **Brak kierunku w zdjęciach** (np. Samsung, wnętrza) jest opisany w pasku powodu: „ocena tylko po odległości”.
24. **Przycisk „Pokaż w folderze”** — Eksplorator z podświetlonymi zaznaczonymi zdjęciami grupy (bez zaznaczeń: kliknięte zdjęcie albo cała grupa).
25. **Komunikaty listy obiektów** — „Wczytano listę obiektów: … (698 adresów)”, „Odłączono listę…”, a przy starcie „Aktywna lista obiektów: … — udokumentowano X z Y”.
26. **Propozycje z całej grupy („głosowanie”)** — przyciski adresów liczone ze wszystkich zaznaczonych zdjęć grupy; przy adresie np. „4/6 zdj.” = dla tylu zdjęć to najlepszy adres. Remis w głosowaniu — bez zielonej obwódki. Zmiana zaznaczeń od razu przelicza propozycje.
27. **Zamrożony GPS** — identyczne współrzędne na zdjęciach z kilku minut (typowe dla telefonu w budynku, np. Samsung) są oznaczane „Pozycja GPS zamrożona — adres niepewny”; takie zdjęcia nie dostają adresu automatycznie. Jeśli do 15 min wcześniej tym samym aparatem zrobiono zdjęcie z „żywą” pozycją (do 500 m), jego adres jest pierwszą propozycją z dopiskiem „⇠ z poprzedniego zdjęcia”.
28. **Overpass po obszarach** — jedno zapytanie na kafelek ok. 1 km (zamiast zapytania na każdą lokalizację), kafelki w pamięci na 30 dni (`osm_obszary` w danych programu; czyści je „Wyczyść cache”), przy 502/503/504 serwer zapasowy overpass.kumi.systems, przy 429 krótkie czekanie według `/api/status`. Znacznie mniej błędów 502/429.
29. **Brak adresu w promieniu — pokazane najbliższe adresy do 60 m**, także dla zdjęć bez kierunku. Punkt adresowy PRG leży zwykle przy wejściu albo w środku budynku, więc zdjęcie zrobione 20 m od ściany może mieć najbliższy punkt dalej niż 25 m.
30. **Liczba zdjęć przy kropce na mapie kierunków** — gdy kilka zdjęć ma tę samą pozycję, przy kropce jest liczba (np. „5”), a dymek pokazuje listę tych zdjęć z godzinami.
31. **Podgląd zdjęcia w oknie dopasowanym do zdjęcia** — nie zasłania całego pulpitu; powiększanie (przycisk, kółko myszy) działa jak dotąd.
32. **„📂 Pokaż w folderze” w nagłówku grupy** (obok „Rozwiń panel”) oraz w menu pod prawym przyciskiem myszy na zdjęciu.
33. **Ctrl + kliknięcie** dodaje lub usuwa pojedyncze zdjęcie z podświetlenia; **Ctrl + A** podświetla wszystkie zdjęcia grupy.
34. **Obsługa z klawiatury** (mysz działa jak dotąd): 1–5 wybiera propozycję, Enter zatwierdza, strzałki góra/dół przełączają grupy. W polach tekstowych klawisze działają jak zwykle.
35. **Po zatwierdzeniu** program przechodzi do następnej grupy wymagającej decyzji (od miejsca, w którym byłeś).
36. **Grupy z zamrożonym GPS** mają nazwę z adresem z podpowiedzi, np. „700-lecia, 21? · zamrożony GPS”; krótszy opis w pasku powodu i na przycisku („⇠ zdjęcie z 10:13”).
37. **Licznik listy obiektów w oknie sprawdzania**, np. „Braniewo Baza HP…: 27/698 udokumentowanych”, odświeżany po każdym zatwierdzeniu.
38. **Podpowiedź także z następnego zdjęcia** po grupie z zamrożonym GPS (ten sam aparat, do 15 min, do 500 m). Gdy zdjęcie przed i po wskazują ten sam adres — jeden przycisk „⇠ przed i po ⇢” z zieloną obwódką; gdy różne — zielona obwódka na tym z listy obiektów (jeśli tylko jeden jest z listy).
39. **Nowy układ propozycji — najwyżej 5:** u góry do 2 szerokich przycisków (podpowiedzi z sąsiednich zdjęć, ★ zalecany, z listy i w kadrze), u dołu 3 adresy według GPS zdjęcia, bez powtórzeń. Bez mocnych wskazówek — jeden rząd z 3 adresami.
40. **Dokumentacja i zgodna wersja 12.0 wszędzie** — nowy przegląd funkcji `docs/FUNKCJE.md` (także w oknie Pomocy), README dla 12.0, uporządkowana Pomoc, tytuł okna bez dopisku „wstępna”. Raport XLSX dla klienta nazywa się teraz `Raport_dla_klienta_GPS_Renamer_v12_0.xlsx` (wcześniej `…_v9_0.xlsx`). Wewnętrzne pliki robocze (`wyniki_analizy_v8.csv`, `adresy_cache_v7.json` itp.) zachowują swoje nazwy — to wersje formatu danych, nie programu.
41. **Sortowanie listy grup: „Adres / Czas”** (nad listą grup, wybór jest zapamiętywany). W trybie „Czas” grupy idą w kolejności chodzenia po terenie, z godziną na początku nazwy, nagłówkami dni i — przy kilku telefonach — modelem aparatu.
42. **Grupy zrobione w trakcie zamrożonej serii** dostają ostrzeżenie „⚠ w trakcie serii …” i opis w pasku powodu („możliwe, że to ten sam budynek”). Ich adresy pojawiają się w grupie zamrożonej jako „◷ w trakcie serii”.
43. **Enter w polach Miejscowość / Ulica / Numer** przechodzi do następnego pola; wybór zatwierdza Enter poza polami lub Ctrl + Enter.
44. **Overpass**: program przedstawia się serwerowi (User-Agent z adresem projektu, Referer), przy błędzie 406 przechodzi na zapasowy serwer, gdy pobranie obszaru się nie uda — pyta wokół punktu (jak w 11.0); komunikat błędu pokazuje serwer, kod i początek odpowiedzi.
45. **Krótszy licznik listy** w nagłówku: „Lista: 27/698” (pełna nazwa w podpowiedzi).
46. **Mapa kierunków bierze podświetlone zdjęcia** (co najmniej 2), tak jak „Pokaż w folderze”; bez podświetlenia — zaznaczone ✔, a bez nich całą grupę.

## Sprawdzone na prawdziwych zdjęciach

| Zdjęcia | Kierunek | Wiek pozycji GPS |
|---|---|---|
| Open Camera, OnePlus 12 | 75,8° M i 194,0° M (po korekcie ok. 82° i 201°) | 0 s |
| AGC 2.2.0, OnePlus 12 | brak | 41 s, 54 s |
| Fabryczny aparat OnePlus 12 | brak | 9–62 s |
| Samsung Galaxy M35 | brak | brak GPSTimeStamp |

## Czego ta wersja nie robi (następne kroki)

- Obrysy budynków z tabeli (wkt_geom) — wersja 12.1.
- Statystyka dokładności aparatów — następny krok.
- Eksport do QGIS (12.1).

## Budowanie

Jak w 11.0 (`build.ps1 -InputDirectory <folder z prg-wm.sqlite, prg-boundaries.json.gz, Licencje>`). Nowy moduł `photo_direction.py` PyInstaller dołącza automatycznie (import w pliku głównym). Nowy plik danych `countries.json.gz` leży w repozytorium obok kodu; `build.ps1` dołącza go sam.

## Wersja 12.1

47. **Mapa trasy** — trasa każdego aparatu w kolejności czasu (kolor telefonu, godziny, długość), zdjęcia z zamrożonym GPS poza linią.
48. **„Co pominąłem”** — budynki z listy obiektów do 30 m od trasy bez zdjęcia, jako czerwone znaczniki na mapie trasy.
49. **Trasa GPX** — przycisk „Trasa GPX…”; podpowiedź adresu („⌖ trasa GPX”) dla zdjęć bez GPS lub z zamrożonym GPS według pozycji na trasie w chwili zdjęcia (do 40 m od znanego punktu adresowego, przerwy w trasie > 2 min pomijane).
50. **Statystyki aparatów** — przycisk na pierwszym ekranie; dane ze wszystkich analiz w `%LOCALAPPDATA%\GPS_Renamer\Statystyki` (`zdjecia.json`, `statystyki_aparatow.csv`).
51. **Jedna instalacja „GPS Renamer”** — folder, wpis w rejestrze, plik EXE i plik główny (`GPS_Renamer.py`) bez numeru wersji; instalator aktualizuje poprzednią instalację w tym samym folderze (usuwa tylko pliki ze spisu poprzedniej instalacji). Numer wersji jest w nazwie instalatora (`GPS_Renamer_12.1_Setup.exe`). Raport dla klienta: `Raport_dla_klienta_GPS_Renamer.xlsx`.
52. **Autorzy** w README, Pomocy i przeglądzie funkcji: Rafał Kotyła — kierownik projektu; ChatGPT — pierwsze wersje i kompilacja dla Windows; Claude — rozwój od wersji 12.
53. **Kilka plików GPX naraz** (np. dwa treningi z jednego dnia) — łączone w jedną trasę; w Pomocy opis pobrania trasy z zegarka przez Stravę (Export GPX).

## Wersja 12.3

Wersja robocza 12.2 nie była wydana — wszystkie jej zmiany weszły do 12.3.

54. **Wspólne stany budynków** (`object_list.py`: `Project.states`, `DONE` / `PENDING` / `MISSING`): ✔ udokumentowany (nazwy zmienione), ◐ zdjęcia dopasowane, czekają na zapis, ✖ brak zdjęcia. Te same stany na mapie trasy, w Excelu i w `kontrola_kompletnosci.csv`. Postęp projektu (`postep.json`) zapamiętuje nazwę pliku i to, czy nazwa została zmieniona; zmiana nazw oznacza ✔, cofnięcie wraca do ◐. Wpisy sprzed 12.3 liczą się jako ✔.
55. **Zakładka „Dokumentacja zdjęciowa”** (moduł `excel_status.py`; zapis sam po zmianie nazw i po cofnięciu, przycisk „Otwórz listę”, plik otwiera się na tej zakładce): kolumny ID (`fid`), Województwo, Miasto, Ulica, Numer, Stan, Data zdjęć, Liczba zdjęć, Uwagi; „Stan na: data, godzina”, filtry, zamrożony nagłówek, kolorowe komórki stanu. Uwagi są przenoszone według ID. Kopia pliku przed każdym zapisem (`Projekty\<nazwa>\Kopie_Excela`, 20 ostatnich). Plik otwarty w Excelu → komunikat i brak zapisu. Lista CSV → osobny plik `<nazwa>_dokumentacja.xlsx`. Zakładka programu jest pomijana przy wczytywaniu listy.
56. Kolumna **`fid`** (QGIS) jest rozpoznawana jako ID obiektu przy wczytywaniu nowej listy.
57. **Mapa trasy**: wszystkie budynki z listy w kolorach stanów, legenda z liczbami („przy trasie / na liście”), dymek (adres, ID, stan, liczba i daty zdjęć), przełącznik „Pokaż: przy trasie / wszystkie z listy”.
58. **Kolorowy pasek przy zdjęciu** w oknie sprawdzania; wspólna paleta `PHOTO_PALETTE` z mapą kierunków, kolor według miejsca zdjęcia w grupie (nie zmienia się przy zaznaczaniu części zdjęć).
59. **Sprawdzanie nowej wersji** (moduł `update_check.py`): raz na dobę, w tle, zapytanie o najnowsze wydanie na GitHubie; okienko z linkiem, „Nie przypominaj o tej wersji”, „Później”. Nic nie jest pobierane ani instalowane. Wyłączenie: `"update_check_disabled": true` w `settings.json`.
60. Numer wersji 12.3 w oknie, instalatorze, User-Agent (stała `APP_VERSION`), README i Pomocy.
61. Uwagi Rafała z 2026-12-09:
    - zwykłe okna wyboru plików Windows we wszystkich miejscach (wybór zdjęć z folderu `GPS_Renamer_Dane` jest odrzucany z komunikatem);
    - węższe „Podsumowanie analizy”, więcej miejsca na komunikaty;
    - okno mieści się na 1280 × 720: blok „Lista obiektów” przechodzi do drugiego rzędu, gdy okno jest wąskie; rozmiar startowy dopasowany do ekranu; minimum 900 × 600;
    - „Kolejność w nazwie pliku”: [Od miejsca][Od daty] | [✔ Kraj][✔ Aparat];
    - „Sortuj: Adres / Czas” na całą szerokość; przy „Czas” filtr aparatów (przyciski marka/model z kolorem trasy);
    - podpowiedzi ulic i numerów (`address_lookup.py`: lista obiektów, potem PRG w promieniu 3 km, z indeksu lat/lon);
    - wybór adresu kliknięciem na mapie kierunków (`map_bridge.py`: serwer tylko na 127.0.0.1, losowy port, jednorazowy klucz w pliku mapy); budynki z listy w kolorach stanu na mapie kierunków;
    - kilka list naraz (`saved_projects`, `best_project_for_cities`), tryb „Automatycznie”; ponowne wczytanie listy przenosi postęp na nowe ID według wiersza tabeli (np. W5 → fid).
62. Instalator: na ostatniej stronie ptaszek „Uruchom GPS Renamer po zakończeniu instalacji” (domyślnie zaznaczony). Program startuje przez Eksploratora, czyli jako zwykły użytkownik, a nie administrator. Przycisk „Anuluj” zamyka instalator (wcześniej nie działał). Gdy GPS Renamer jest uruchomiony, instalator prosi o zamknięcie programu i „Ponów”, zanim cokolwiek zmieni.
63. Przyciski w blokach „Wyszukiwanie adresów” i „Lista obiektów” rozłożone równo na całą szerokość bloku.
64. Przyciski aparatów: napisy wyśrodkowane (kropka koloru trasy przy marce nie przesuwa tekstu).
65. Okno sprawdzania: przycisk „Mapa kierunków” nazywa się „Wybierz na mapie / zobacz kierunki” (dwie linie; mapa wyboru adresu i kierunków zdjęć). Przyciski map przy polach: Wybierz na mapie │ Mapa OSM, Geoportal. „Mapa trasy” (dotyczy całej sesji) — osobno w prawym rogu dolnej belki; przyciski belki mają szerokość według napisu, więc wszystko mieści się w oknie 1280 px.
66. „Zapisz Excel” i „Mapa trasy” obok siebie w prawym rogu dolnej belki, z ikonkami nad napisem (rysowane w programie, bez logo firm); „Zapisz Excel” zawsze widoczny przy wczytanej liście, żółty, gdy zapis czeka. Przycisk „Wybierz na mapie / zobacz kierunki” szerszy, z cienką zieloną obwódką. Wybór z mapy: mapę podaje sam program (http://127.0.0.1, ten sam adres co odpowiedź — przeglądarki nie blokują kliknięcia), mapa pokazuje odpowiedź programu („✔ Wpisano w programie: …”); w oknie programu zielony pasek „📍 Wybrano z mapy” z przyciskiem „Zatwierdź adres z mapy”, żółte podświetlenie pól, mignięcie na pasku zadań; adres trafia do grupy, dla której otwarto mapę.
67. Testy: `python -m pytest tests` (43 testy, w tym 21 w `tests/test_documentation_12_3.py`). Okno główne i okno sprawdzania uruchomione testowo (Qt offscreen) w rozmiarze 1280 × 720.

## Wersja 12.4

Okno „Sprawdź i zmień nazwy” (uwagi Rafała z 2026-12-09):

1. **Panel adresu**: „Zatwierdź adres” i „Użyj nazwy obszaru” obok pól Miejscowość / Ulica / Numer; jeden sposób zatwierdzania (zniknął osobny zielony pasek „Wybrano z mapy”). Pasek „Adres dla grupy” pokazuje adres, jego źródło (propozycja, 📍 z mapy, ✎ wpisany ręcznie, ✔ zatwierdzony) i nową nazwę pliku.
2. **Zmień adres**: adres można zmienić także w zatwierdzonej grupie — dla podświetlonych zdjęć (Ctrl/Shift) albo kilku grup zaznaczonych na liście (Ctrl/Shift, nie muszą leżeć obok siebie). `WorkbenchBackend.save(..., replace=True)`.
3. **Ptaszek w zatwierdzonej grupie**: odznaczenie zdejmuje zatwierdzenie (`WorkbenchBackend.unconfirm`), zdjęcie wraca do sprawdzenia; „Cofnij ostatnie” to odwraca.
4. **Notatka**: pole w panelu; zapis w `GPS_Renamer_Dane/notatki_zdjec.json` (klucz pliku niezależny od nazwy — notatka zostaje po zmianie nazwy); w postępie listy (`postep.json`, pole `note`) i w nowej kolumnie „Notatka” zakładki „Dokumentacja zdjęciowa” (przed „Uwagi”, które nadal nie są nadpisywane); opcjonalnie w nazwie pliku za adresem (`note_filename_part`, do 40 znaków). Zapis w metadanych zdjęcia, widok „Wydarzenia” i „Oznacz na zdjęciu” — w kolejnej wersji.
5. **Dolna belka**: pod listą grup „Wybierz najbliższe adresy” i „Zatwierdź pewne” — razem szerokość listy, kreska pod jej granicą, przesuwa się z suwakiem; za kreską „Zatwierdź zapisane wybory” (dawniej „Zatwierdź wszystkie wybory”); w ramce „Zmień nazwy plików” (dawniej „Wykonaj”) i „Cofnij ostatnie” (dawniej „Cofnij zmianę”); w rogu „Zapisz Excel” i „Mapa trasy”.
6. **Nazwy na liście**: zatwierdzone zdjęcia pokazują nową nazwę (obecna drobnym drukiem); po zmianie nazw zdjęcia zostają w nowej sekcji „Zmienione nazwy” (`WorkbenchBackend.renamed` — z dziennika zmian, także po ponownej analizie).
7. Numer wersji 12.4 w oknie, instalatorze, deinstalatorze, `build.ps1` i User-Agent. Testy: `python tests/test_notes_12_4.py`.

Pierwszy ekran i dolna belka (uwagi Rafała z 2026-12-09, 15:14–15:25):

8. **Blok „Trasa z zegarka lub telefonu (GPX)”** — trasa w osobnym bloku obok listy (drugi rząd: lista szeroka, trasa wąska). Rozwijana lista „Wszystkie trasy (n)” i każdy plik osobno (`gpx_choice` w ustawieniach); „Wczytaj…” dodaje pliki do wczytanych; „Odłącz” odłącza wybraną trasę albo wszystkie. `Track.length_m()` (przy kilku plikach suma długości plików, bez przeskoków między nimi) i `Track.stats_text()`.
9. **Blok „Lista budynków”** (dawniej „Lista obiektów i trasa”) — w tytule pełna nazwa pliku (do 60 znaków), licznik „✔ 12 z 40”, przycisk „Otwórz w Excelu” (dawniej „Otwórz listę”).
10. **Statystyki pod blokami**, w wierszu „Przykładowa nazwa”: „Lista: ✔ 12 · ◐ 3 · ✖ 25 z 40” kończy się pod prawą krawędzią „Otwórz w Excelu”, „Trasy: 2 pliki · 14,2 km · 08:05–13:40” zaczyna się pod początkiem bloku trasy; wyrównanie liczone przy każdej zmianie rozmiaru okna. Puste statystyki nie zajmują miejsca.
11. **„Otwórz Excel”** w dolnej belce okna sprawdzania, między „Zapisz Excel” a „Mapa trasy” — zapisuje zakładkę „Dokumentacja zdjęciowa” i otwiera plik listy (gdy plik jest już otwarty w Excelu — tylko go pokazuje). Ikonka: arkusz ze strzałką. Trzy przyciski mają tę samą szerokość (według najdłuższego napisu).
12. Testy: `tests/test_gpx_stats_12_4.py` (długość i statystyka kilku tras, odmiana „plik / pliki / plików”).

## Wersja 12.5

Okno „Sprawdź i zmień nazwy” (uwagi Rafała z 2026-12-10):

1. **Prawy panel z zakładkami** Podgląd | Mapa | Informacje | Tabela (`Workbench.build_side_panel`). Zwijanie strzałką ⇥ do paska z symbolami; samoczynne zwijanie, gdy okno ma mniej niż ok. 1240 px szerokości (`AUTO_COLLAPSE_WIDTH`). Odświeżana jest tylko widoczna zakładka i tylko po zmianie zdjęcia/grupy. Wybrana zakładka zapamiętywana w ustawieniach.
2. **Mapa w oknie** (`QWebEngineView`, pakiet `PySide6-WebEngine`): `open_direction_map(external=False)` i `open_route_map(external=False)`; mapa grupy podawana przez `map_bridge` z 127.0.0.1, więc kliknięcie na mapie wpisuje adres jak dotąd. Bez Qt WebEngine — mapa w przeglądarce, jak w 12.4. `build_html(..., compact=True)`: zwinięta legenda, krótszy podpis źródeł.
3. **Podkłady i nakładki** (`view_map.py`): dodane OpenStreetMap, mapa topograficzna Geoportalu (WMS TOPO), działki z numerami (KIEG `dzialki,numery_dzialek`); nakładki Geoportalu włączane tylko, gdy wszystkie zdjęcia są w Polsce. Domyślnie nadal mapa ulic Esri.
4. **Informacje o pliku** (`photo_info.py`, Pillow): EXIF (w tym GPS i IFD Exif), IPTC (`IptcImagePlugin`), XMP (dc:creator, dc:rights, dc:subject, xmp:CreatorTool…); „Kopiuj wszystko”.
5. **Tabela**: `excel_status.documentation_rows()` — wspólne wiersze dla Excela i podglądu; `WorkbenchBackend.documentation_rows()`.
6. **Jeden przycisk** „✔ Zatwierdź i zmień nazwy” (`Workbench.commit_all`): zatwierdza szkice (✎) we wszystkich grupach, zmienia nazwy wszystkich zatwierdzonych i zapisuje Excela; jedna lista do potwierdzenia. Usunięte: „Zatwierdź zapisane wybory”, „Zapisz Excel”. „Otwórz Excel” zostaje.
7. **Excel otwarty**: żółte ostrzeżenie na dole okna; `retry_excel` co 4 s sprawdza (`excel_status.documentation_busy`) i zapisuje, gdy plik zostanie zamknięty.
8. **Symbole stanu grup** (`state_icon`): ○ bez adresu, ✎ wybrany, ✔ zatwierdzony, ● nazwy zmienione, legenda pod listą.
9. **Aplikacja aparatu** (EXIF „Software” albo XMP „CreatorTool”) pod datą zdjęcia na liście.
10. **Statystyki aparatów**: krótkie nagłówki w dwóch wierszach (`camera_stats.SHORT_TITLES`), pełna nazwa w podpowiedzi, wartości wyśrodkowane, bez numerów wierszy; CSV bez zmian.
11. **Kolor ◐ „czeka na zapis”** na mapach: żółta kulka (wcześniej czerwona z zieloną obwódką) — jak żółta komórka w Excelu.
12. **Mapa trasy: przejazdy.** Kontrola jest piesza (szybki marsz ok. 7 km/h). Gdy między kolejnymi zdjęciami jest skok ≥ 150 m szybszy niż 8 km/h (np. przejazd samochodem w drugi rejon), linia trasy się przerywa; przejazd to cienka kropkowana linia z dymkiem (czas, km), a długość w legendzie to „km pieszo” bez przejazdów (`view_map.split_walk`).
13. **Mapa trasy: czytelność.** Budynki z listy mniejsze i półprzezroczyste, pod trasą (osobna warstwa); punkty zdjęć na wierzchu, większe, z białą obwódką; trasa GPX ciemniejsza i grubsza.
14. **GPX a dopasowanie adresów** (`_write_report`, `gpx_track.clock_offset`):
    - różnica zegarów zegarka i telefonu wykrywana sama (±3 min, co 5 s) z dobrych zdjęć (GPS świeży, niezamrożony); przyjmowana tylko przy wyraźnej poprawie zgodności (o 25% i ≥ 3 m), wpis w komunikatach;
    - zdjęcie z GPS telefonu: gdy pozycja telefonu i zegarka różnią się o ponad 30 m (`GPX_CONFLICT_M`) — zdjęcie do sprawdzenia, adres z trasy GPX jako druga propozycja, opis „telefon i zegarek różnią się o … m”;
    - pozycja w telefonie starsza niż 15 s (`GPX_STALE_S`) — adres z trasy GPX na pierwszym miejscu propozycji; gdy różni się od propozycji telefonu, grupa idzie do sprawdzenia;
    - niezgodność źródeł tylko obniża pewność (reguła ostrożności); GPX nigdy nie zatwierdza adresu sam.
15. **Mapa trasy: podział na dni.** Zdjęcia z różnych dni w jednym folderze nie tworzą już kłębu linii: każdy dzień (i aparat) to osobna trasa z datą w legendzie. Domyślnie widać ostatni dzień; pola wyboru w legendzie włączają inne dni („pokaż wszystkie”, „tylko ostatni”). Przerwa dłuższa niż 30 min urywa linię bez rysowania przejazdu. Pod listą: podsumowanie dnia (lub zaznaczonych dni) — czas w terenie, km pieszo i tempo, zdjęcia na godzinę, udokumentowane budynki i minuty na budynek, przejazdy.
16. Numer wersji 12.5 w oknie, instalatorze, deinstalatorze, `build.ps1` i User-Agent. Testy: `tests/test_panel_12_5.py`.

## Wersja 12.6

Uwagi Rafała z 2026-12-10/11 (test w terenie, zdjęcia z Norwegii, Szwecji i Litwy):

1. Poprawka „Zatwierdź adres” z 12.5 (`Workbench.apply_current`, lista zamiast zbioru grup) — w źródłach od początku.
2. **Okno sprawdzania** (`qt_workbench.py`): flagi `WindowMinMaxButtonsHint` — dwuklik w belkę tytułu maksymalizuje/przywraca; pola adresu wysokości przycisków „Zatwierdź adres”/„Użyj nazwy obszaru” (licują górą i dołem); ramka z „✔ Zatwierdź i zmień nazwy” i „Cofnij ostatnie” rozciągnięta między kreskami dolnej belki, przyciski po równo; podpisy pól bez szarego tła.
3. **Znaczki stanu** (`state_icon`): kolorowe kółka z białym symbolem (✎ ołówek, ✔ ptaszek, ● kropka), szary pierścień dla „bez adresu”; ikony 18 px; legenda z tymi samymi znaczkami.
4. **Model aparatu** pod datą zdjęcia (`Workbench.camera_name`, z kolumn „Producent aparatu”/„Model aparatu”); „Software” złożone z samych cyfr i kropek (wersja iOS) pomijane.
5. **Zapis nazw** (`proper_polish_name`): nazwa z mieszaną wielkością liter (PRG, lista obiektów) zostaje bez zmian; w zapisie z samych wielkich/małych liter człon po liczbie z łącznikiem małą literą („700-LECIA” → „700-lecia”).
6. **Zagranica** (`Workbench.photo_abroad`, `rough_address`, `rough_candidates`): dla zdjęć spoza Polski (granice Natural Earth) — zapytanie Nominatim reverse (zoom 18, `Accept-Language: *`, najwyżej 1 zapytanie na sekundę, pamięć w oknie); propozycja „OSM ≈ · … m” (ulica i numer albo nazwa miejsca). Przy wyłączonym „Geokodowaniu online” zapytanie dopiero po kliknięciu „Szukaj adresu orientacyjnie w OpenStreetMap”. Za granicą ukryte „Geoportal” i licznik „Lista: x/y”. W analizie `reverse_lookup` za granicą prosi o nazwy miejscowe (`http_json(..., language="")`).
7. **Folder z trasami** (`gpx_track.folder_tracks`, `first_time`; `choose_track_folder`, `_tracks_from_folder`): ustawienie `gpx_folder`; przy analizie pliki GPX z folderu (i jednego poziomu podfolderów), których pierwszy punkt trasy wypada w dniu zdjęć (± 1 dzień), dołączane do wczytanych tras. „Odłącz” bez wczytanych plików odłącza folder.
8. Numer wersji 12.6 w oknie, instalatorze, deinstalatorze, `build.ps1` i User-Agent. Testy: `tests/test_12_6.py` (68 testów razem, przechodzą).

## Wersja 12.7

Uwagi Rafała z 2026-12-11 (lista 12.7, wątek „Przygotuj wersję 12.7”):

1. **Układ okna** (`Workbench._build`): zewnętrzny podział `outer_split` = [lista grup + blok zdjęć + dolna belka] | [prawy panel]; panel z mapą sięga do belki z copyright. W ramce przycisków: „✔ Zatwierdź i zmień nazwy”, „↶ Cofnij ostatnie”, „Otwórz Excel”. Usunięty przycisk „Mapa trasy” z dolnej belki (a z nim błąd 12.5–12.6, gdy nic nie robił). „Przeglądarka ↗” → „Otwórz w nowym oknie ↗” (wyróżniony; otwiera bieżący widok: grupę albo trasę).
2. **Bez ptaszków** (`render_detail`): zdjęcia wybiera się podświetleniem; `edit_targets` — podświetlone (choćby jedno), bez podświetlenia cała grupa; napis `target_info` nad propozycjami.
3. **Przypisywanie ✎** (`assign`, `choose_candidate`, `assign_fields`, `apply_area`): adres trafia do `nearest_drafts` (adres na zdjęcie); pod zdjęciem etykieta z kolorowym paskiem (`ADDRESS_COLORS`, kolor na adres w grupie) i nową nazwą z `backend.preview`. Zatwierdzone zdjęcia dostają nowy adres od razu (jak „Zmień adres”). Prawy przycisk: „Usuń przypisany adres”, „Wróć do sprawdzenia” (zatwierdzone).
4. **„Zatwierdź grupę”** (`confirm_group`): zapis ✎ tej grupy (`backend.save`), zdjęcia bez adresu zostają; `advance` szuka następnej grupy od miejsca zatwierdzonej (także „pewne”) i przewija do niej listę.
5. **„Pomiń”** (`skip_photos`): przycisk przy zdjęciu, menu, klawisz Delete; z podświetlonymi — wszystkie podświetlone.
6. **Mapa** (`view_map.build_html`, `Workbench.map_title`, `focus_map`): na mapie zawsze cała grupa; w oknie programu klik w klin ustawia tytuł strony `gps-pick|ctrl|n|plik` → podświetlenie na liście (Ctrl dokłada); `gpsFocus(names, zoom)` pogrubia kliny i dopasowuje widok (zdjęcia + propozycje, min. kwadrat 200 m = 100 m od środka); przybliżenie tylko przy zmianie podświetlenia z listy. „Wybierz ten budynek” (`take_map_pick`) przypisuje adres podświetlonym (✎).
7. **Legenda trasy** (`build_route_html`): zwijane sekcje „Trasa” i „Budynki z listy”; stan w `QSettings` `route_legend`, przekazywany w adresie `#legend=1,0`, zgłaszany tytułem `gps-legend|…`.
8. **Klawisze**: Enter (poza polami) — Zatwierdź grupę, Enter w polu Numer — przypisz adres, Delete — Pomiń, Esc — bez podświetlenia, ← → — zdjęcia, ↑ ↓ — grupy, 1–5 — propozycje. **Licznik postępu** nad listą (`refresh_progress`).
9. **Łapacz błędów** (`GPS_Renamer.install_error_catcher`): `sys.excepthook` zapisuje pełny ślad do `bledy.log` w folderze ustawień i pokazuje krótki komunikat w oknie sprawdzania i w dzienniku.
10. Numer wersji 12.7 w oknie, instalatorze, deinstalatorze, `build.ps1` i User-Agent. Testy: `tests/test_12_7.py`.

