# Zmiany w wersji 15.3 (względem 15.2)

1. **Projekt QGIS z podkładami** — przy każdym zapisie pliku dla QGIS program tworzy obok `GPS_Renamer_QGIS.gpkg` projekt **`GPS_Renamer_QGIS.qgz`** (jeśli go jeszcze nie ma). Dwuklik otwiera QGIS:
   - warstwy **zdjecia**, **obiekty**, **trasy** z gotowym stylem (kolory, strzałki, podgląd zdjęcia);
   - grupa **„Podkłady”**: **OpenStreetMap** i **Ortofotomapa standardowa** (Geoportal, cała Polska) włączone; **Ortofotomapa wysokiej rozdzielczości** (Geoportal, część kraju), **Działki ewidencyjne** (KIEG), **Wody — mapa hydrograficzna** (Geoportal), **Lasy — oddziały** (BDL) wyłączone;
   - układ projektu taki jak pliku (Ustawienia › QGIS), widok ustawiony na zdjęcia.
   Projekt nie jest nadpisywany — zmiany zrobione w QGIS zostają. Od nowa: Ustawienia › QGIS › „Utwórz projekt QGIS od nowa przy następnym zapisie” (zmiana układu zaznacza to sama).
2. **Archiwum ZIP…** w oknie „Wybierz trasy…” — import eksportu konta ze **Stravy**, **Google Takeout (Fit)** albo **Garmin Connect** (ZIP-y w ZIP-ie też są czytane) bez API i logowania. Program wyjmuje z archiwum same trasy (GPX, TCX, FIT, także spakowane `.gz`), zapisuje je do folderu obok archiwum z nazwą „źródło - data - rodzaj - nazwa aktywności” (Strava, z `activities.csv`) i dodaje folder jako kolekcję. Ponowny import dopisuje tylko nowe trasy.
3. **Przycisk „QGIS”** w oknie Sprawdź otwiera od razu **projekt z podkładami** (`.qgz`), a nie sam plik danych.
4. **Więcej podkładów** w grupie „Podkłady” (wyłączone na start): **Mapa topograficzna** (Geoportal), **Budynki z ewidencji** (KIEG), **Punkty adresowe i ulice** (PRG).
5. **Oś czasu w QGIS** — warstwa „zdjecia” ma pole `czas` (data i godzina), warstwa „trasy” pola `czas_od` i `czas_do`; obie mają włączone ustawienia czasu. W QGIS: **Widok › Panele › Kontroler czasu** — suwakiem odtworzysz obchód (zdjęcia i ślady pojawiają się po kolei).
6. **Kontrola obchodu** (gdy wczytano trasy): warstwa „obiekty” ma pola `odl_trasa_m` (odległość do najbliższego śladu) i `obchod`; nowa warstwa **„kontrola_obchodu”** pokazuje obiekty bez zdjęcia: **pomarańczowe** — trasa przeszła obok (do 50 m), ale zdjęcia brak; **czerwone** — poza trasą (nikt tam nie doszedł). Ta sama lista jest w **raporcie PDF** (z odległością od śladu).
7. **Historia wycieczek** — przycisk w oknie „Wybierz trasy…”: wszystkie trasy ze wszystkich kolekcji (Strava, Google, zegarek), pogrupowane po miesiącach z sumami (liczba, km, godziny), z rodzajem aktywności (spacer, rower, bieg…), wyszukiwaniem, filtrami rodzaju, źródła, roku i **okresu od–do**, **mapą w oknie** (kilka tras naraz; także w przeglądarce) i **Wczytaj zaznaczone do analizy**. Dane tras są zapamiętywane, więc tylko pierwsze otwarcie dużego archiwum liczy dłużej (w tle, z licznikiem).
8. **Mapa w programie** (okno Sprawdź, mapa trasy, Historia wycieczek) ma te same podkłady co projekt QGIS: doszły **Ortofotomapa standardowa** (cała Polska) obok ortofotomapy wysokiej rozdzielczości oraz nakładka **Wody – mapa hydrograficzna**.
9. Opis modułu `gps_renamer_core` (README w ZIP-ie modułu) podaje układ do wyboru zamiast samego EPSG:2180.

Dla budujących: nowe `qgis_project.py` (`build`, `write`, `WMS_LAYERS`), `track_archive.py` (`import_archive`, `strava_names`) i `qt_history.py` (`HistoryDialog`, `HistoryCache` — plik `%APPDATA%\GPS_Renamer\historia_tras.json`); `geopackage.py` (`photo_time`, `walk_check`, warstwa `kontrola_obchodu`, `<temporal>` w stylach); `GPS_Renamer.py` (`save_geopackage`, ustawienie `qgis_project_reset`), `qt_home.py` (zakładka QGIS, `TracksDialog._add_archive`). Testy: `tests/test_15_3.py`.

# Zmiany w wersji 15.2 (względem 15.1)

1. **Układ współrzędnych pliku dla QGIS do wyboru** — nowa zakładka **Ustawienia › QGIS**:
   - **EPSG:2180** (PL-1992) — jak dotąd, domyślnie;
   - **EPSG:2176–2179** (PL-2000) — strefa **automatycznie wg położenia zdjęć** (strefa większości zdjęć; gdy zdjęcia leżą w dwóch strefach, program pisze o tym w dzienniku) albo wybrana ręcznie (5: 15°E, 6: 18°E, 7: 21°E, 8: 24°E);
   - **Inny kod EPSG** — dowolny układ (program sprawdza, czy kod istnieje).
   Układ jest zapisany w pliku `GPS_Renamer_QGIS.gpkg` — QGIS rozpoznaje go sam. Zmiana działa od następnego zapisu pliku.
2. **Wybierz trasy…** (kafelek „Trasy”, zamiast „Folder z trasami…”) — okno z **kolekcjami tras**: folder (np. cały eksport ze Stravy) albo zestaw pojedynczych plików. Lista tras z datą, źródłem (Strava, zegarek, Garmin…), godzinami i dystansem; ✔ wybiera trasy do wczytania, filtr **„tylko z dni zdjęć”** (po analizie). Opcja „Przy każdej analizie dobieraj z tej kolekcji trasy z dni zdjęć” działa jak dawny „Folder z trasami”. Kolekcje i wybór są pamiętane.
3. **Kolor śladu** — każda trasa ma własny kolor (paleta 12 kolorów albo „Inny kolor…”) i linię ciągłą lub przerywaną. Na start kolor według źródła: Strava pomarańczowa, zegarek/Garmin niebieski; kolejne trasy dostają wyraźnie inne kolory. Wcześniej wszystkie ślady były ciemnoszare przerywane.
4. **Mapa trasy** (w oknie i w przeglądarce) rysuje każdy ślad w jego kolorze, z nazwą i dystansem w legendzie.
5. **Jeden styl wszystkich okien** — przyciski, pola, listy rozwijane, zakładki, tabele, pola wyboru (✔) i przyciski opcji wyglądają tak samo w każdym oknie: białe tło okien, główny przycisk granatowy, wybrane opcje jasnoniebieskie. Ustawienia › QGIS mają karty z opisem i strefy jako „pastylki”.
6. **Warstwa „trasy” w pliku dla QGIS** — linie śladów w wybranym układzie z polami nazwa, plik, źródło, data, od–do, dystans_km, kolor, linia; **gotowy styl** zapisany w pliku, więc w QGIS ślady od razu mają kolory z programu.

Dla budujących: `geopackage.py` (`resolve_srs`, `srs_definition`, warstwa liniowa, `TRACK_QML`), `gpx_track.py` (`track_source`, `default_styles`, `track_files`, `Track.parts`), `qt_home.py` (`TracksDialog`, zakładka QGIS), `view_map.py` (ślady jako lista z kolorami; stary format działa). Testy: `tests/test_15_2.py`; razem 128 testów.

# Zmiany w wersji 15.1 (względem 15.0)

1. Na ekranie głównym doszedł przycisk **⇄ Zmień kolejność w nazwach**. Przestawia części nazw, które program już nadał — np. data i godzina na początek — bez ponownej analizy i bez pobierania danych.
2. Okno: folder, nowa kolejność (**Od miejsca** / **Od daty** / **fid na początku**), tabela „obecna nazwa → nowa nazwa”, przycisk **Zmień kolejność · N** i **Cofnij ostatnie**.
3. Nazwy są rozpoznawane po układzie (`… - RRRR-MM-DD - GG-MM - 001.jpg`), więc działa to także dla zdjęć nazwanych starszymi wersjami. Inne pliki są pomijane i pokazane w tabeli.
4. Zmiana idzie przez dziennik zmian, jak zwykła zmiana nazw: nigdy nie nadpisuje pliku i da się ją cofnąć. Zdjęcia nadal liczą się jako zapisane (●), także w oknie „Sprawdź i zmień nazwy” i przy „Kontynuuj”.
5. Plik QGIS (`GPS_Renamer_QGIS.gpkg`, warstwa „zdjecia”: nazwa i ścieżka) oraz postęp i Excel wczytanej listy dostają nowe nazwy same.

# Zmiany w wersji 15.0 (względem 14.0)

Wersja 15.0 domyka GPS Renamera jako program do dokumentacji w terenie: **zdjęcia z lasu i pól**, **obiekty terenowe** (słupy, szafki, studnie) i **QGIS**. Żadna funkcja 14.0 nie zniknęła; stare listy, projekty, dziennik zmian i ustawienia działają dalej.

## Zdjęcia z lasu i pól

1. Gdy w pobliżu zdjęcia nie ma żadnego adresu, okno „Sprawdź i zmień nazwy” pokazuje **propozycje terenowe**:
   - **Działka** (usługa ULDK GUGiK, cała Polska): np. `obr. 12 dz. 45/3` w Elblągu, a na wsi `Nowina · dz. 17`;
   - **Las** (Bank Danych o Lasach): leśnictwo i oddział, np. `leśn. Bażyny oddz. 123a`, w opisie nadleśnictwo i wydzielenie (tylko gdy zdjęcie leży w wydzieleniu leśnym);
   - **Obszar** (OpenStreetMap): nazwa lasu, parku, jeziora, np. `Lasy Komunalne Bażantarnia`;
   - **Najbliższy adres** (PRG, bez internetu) z odległością, np. `Królewiecka 160 · 820 m`.
2. Przy włączonym „Geokodowaniu online” propozycje pojawiają się same; bez niego — po kliknięciu „Propozycje terenowe: działka, las, obszar (online)”.
3. Pola nad przyciskami mają podpisy **„Ulica / obręb / las”** i **„Nr / działka”**. Nazwa pliku, np. `Elbląg - obr. 12 - dz. 45-3 - … - 2026-12-13 - 12-44 - 001.jpg` (ukośnik w numerze działki zamienia się na myślnik).
4. Na mapie w menu warstw doszła nakładka **„Lasy – oddziały (BDL)”**. Wybór propozycji Działka albo Las **sam włącza** nakładkę działek albo lasów.

## Obiekty terenowe

1. Lista obiektów może mieć kolumnę **„Typ”** (budynek, słup, szafka, studnia, maszt, złącze…). Wiersz bez numeru budynku, ale z typem i współrzędnymi, to **obiekt terenowy**, np. `słup S-123`.
2. Obiekt terenowy do 40 m od zdjęcia zawsze trafia do propozycji (także bez kierunku i w lesie). Nazwa pliku: `Elbląg - słup S-123 - … - data - godzina - 001.jpg`.
3. Lista bez kolumn adresu (sama warstwa punktów z ID) też działa. Wiersz budynku bez numeru jest jak dotąd pomijany.

## QGIS (GeoPackage)

1. Przycisk **„QGIS”** obok „Otwórz Excel” zapisuje plik `GPS_Renamer_Dane\GPS_Renamer_QGIS.gpkg` (układ **PL-1992, EPSG:2180**) i otwiera go. Plik odświeża się też przy każdej zmianie nazw.
2. Warstwa **„zdjecia”**: punkt, kierunek (strzałka), nazwa i pełna ścieżka pliku — w QGIS **załącznik z podglądem** w formularzu i w dymku — adres, fid i typ obiektu, stan, data, aparat.
3. **Osobne kolumny działki i lasu** dla każdego zdjęcia: `dzialka_id` (np. `286101_1.0012.45/3`), `dzialka_nr`, `obreb`, `gmina`, `las_adres`, `nadlesnictwo`, `lesnictwo`, `oddzial`, `obszar`. Przy „Geokodowaniu online” program przed zapisem sam uzupełnia brakujące dane (w tle, z licznikiem).
4. Warstwa **„obiekty”**: obiekty z listy ze stanem (udokumentowany / czeka na zapis / brak zdjęcia), liczbą i datami zdjęć.
5. Obie warstwy mają **gotowy styl** (kolory stanów jak w programie).
6. **Lista obiektów z GeoPackage** — kafelek „Lista budynków” przyjmuje też plik `.gpkg` (warstwa „obiekty” albo największa warstwa punktów/obrysów; współrzędne przeliczane do WGS84).

## Raport PDF i kontrola kompletności

Przycisk **„Raport PDF”**: podsumowanie, procent udokumentowanych obiektów, **kontrola kompletności** (obiekty bez zdjęcia, obiekty z jednym zdjęciem, zdjęcia bez GPS, zdjęcia z adresem spoza listy), tabela obiektów i lista zdjęć. Plik: `GPS_Renamer_Dane\GPS_Renamer_raport.pdf`.

## Szablony nazw

W „Ustawieniach nazwy” lista **„Szablon”**: Standard, Od daty, **Inwentaryzacja (fid na początku)**, Krótka. Ręczna zmiana pól = „Własny”. Nowa kolejność **„Od fid obiektu”**: `fid 4127 - Gdańsk - Ogarna - 128 - … - data`.

## Trasy

1. Pliki **TCX** (Garmin Training Center) obok GPX i FIT — także w „Folderze z trasami”.
2. **Plan trasy**: plik **KML** (np. Google My Maps) albo GPX bez czasu wczytany przyciskiem „Wczytaj trasę / plan…” rysuje się na mapie trasy zieloną kropkowaną linią, z punktami planu (np. słupy do obejścia jutro). Nie wpływa na dopasowanie zdjęć.

## Poprawki

- Mapa w oknie Sprawdź **przesuwa się** także przy grupach „Gotowe do zmiany nazwy” (✔) i „Zmienione nazwy” (●) — wcześniej przy włączonej „Trasie” zostawała w starym miejscu, a podświetlenie zdjęć po zmianie nazwy nie działało.

## Moduł dla innych programów

`GPS_Renamer_15.0_modul.zip` — pakiet **`gps_renamer_core`** bez okien (bez PySide6), np. do wtyczek QGIS: odczyt zdjęć (czas, GPS, kierunek), lista obiektów (Excel, CSV, GeoPackage), dopasowanie zdjęć do obiektów, nazwa pliku wg szablonu, działka i las dla punktu, zapis GeoPackage. Opis w `README.md` w paczce.

## Dla budujących

- Nowe moduły: `terrain.py` (działka, las, obszar), `geopackage.py` (zapis/odczyt GPKG bez GDAL), `report_pdf.py`, `gps_renamer_core.py`, `make_module.py`.
- `build.ps1`: wersja 15.0, buduje też moduł; parametr `-ReleaseRoot` zapisuje wynik w `Wersje wydane\V15.0` wspólnego katalogu projektu.
- Testy: `tests/test_15_0.py` (ULDK, BDL, Overpass na podstawionych odpowiedziach, obiekty terenowe, GeoPackage w obie strony, kontrola kompletności, szablony, TCX, plan KML/GPX, moduł). Razem 114 testów.
- Usługi (bez klucza): `uldk.gugik.gov.pl`, `ogcapi.bdl.lasy.gov.pl`, `mapserver.bdl.lasy.gov.pl` (WMS), `overpass-api.de`. Wysyłane są tylko współrzędne.
