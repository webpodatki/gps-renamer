# GPS Renamer 17.0 „Wycieczki i Teren” — dokument do konsultacji (przegląd kodu i logiki)

**Autor:** Claude (Anthropic) · **Data:** 2026-12-20 13:05 · **Decyduje:** Rafał Kotyła (autor i kierownik projektu)
**Dla:** ChatGPT, Gemini (lub innej AI). **Prośba:** znajdźcie błędy logiczne, błędy w kodzie, ryzyka dla plików użytkownika i braki w prostocie obsługi. Odpowiedź najlepiej w punktach z numerem sekcji (np. „4.2 — błąd: …”), z oceną wagi: **krytyczne / ważne / drobne**.

**Kod:** publiczne repozytorium https://github.com/webpodatki/gps-renamer, PR #19: https://github.com/webpodatki/gps-renamer/pull/19 (gałąź `claude/project-thread-c7y6w9`, folder `releases/v17.0`). Python 3.13 + PySide6 6.12 (Qt WebEngine dla mapy), Pillow, piexif, pyproj. Windows 10/11. Licencja GNU GPL v3.
**Stan:** kod gotowy, 153 testy automatyczne przechodzą, pierwsza kompilacja (instalator + wersja przenośna) uruchamia się na Windows. Jeszcze nie wydane.

---

## 1. Skąd zmiana (krótko)
Do 16.1 program był narzędziem do inwentaryzacji: zdjęcia budynków → adres z urzędowej bazy punktów adresowych PRG → nazwa pliku → Excel/QGIS. W 17.0 podstawą staje się **wycieczka** (dla zwykłych ludzi: rower, góry, spacer, kajak). Inwentaryzacja zostaje jako tryb **Teren** — bez zmian w działaniu.

Decyzje Rafała (już podjęte, nie do dyskusji, chyba że widzicie poważny problem):
1. Dwa tryby: **Wycieczki** (zielony) i **Teren** (niebieski), przełącznik na górnym pasku. Nowa instalacja startuje w Wycieczkach, aktualizacja z 16.x zostaje w Terenie. Program pamięta ostatni tryb.
2. Tylko Polska (zagranica później).
3. Nazwa „GPS Renamer” zostaje + podtytuł „zdjęcia, trasy i wspomnienia z wycieczek”.
4. Strava tylko przez archiwum ZIP z eksportu konta (API Stravy od 2026 wymaga płatnej subskrypcji).
5. Brak płatnego podpisu instalatora (w README instrukcja SmartScreen).

## 2. Jak to działa dla użytkownika (tryb Wycieczki)
1. **Ekran powitalny** (autor, prawa autorskie, współtwórcy AI, licencja), potem przy pierwszym uruchomieniu **kreator „Pierwsze kroki”**: (a) do czego używasz programu — Wycieczki/Teren, (b) gdzie trzymasz zdjęcia — foldery, (c) skąd masz trasy — Strava ZIP / Polar-Intervals / Garmin-Google ZIP / plik GPX-FIT-TCX / „nie mam zegarka”. Każdy krok można pominąć.
2. **Ekran główny:** po lewej „Dodaj wycieczkę” (6 przycisków) i lista ostatnich wycieczek z okładką; po prawej wybrana wycieczka: mapa, pasek miniatur, przyciski. Pusty stan: dwa duże przyciski z wyjaśnieniem.
3. **„Dodaj zdjęcia z tej wycieczki”** — program przegląda wskazane foldery (spis w tle, plik podręczny) i bierze zdjęcia z czasu wycieczki **±2 h**.
4. **Mapa:** ślad, kropki zdjęć. Zdjęcie z GPS stoi w swoim miejscu; zdjęcie bez GPS (aparat) — na trasie według godziny. **Przeciągnięcie kropki** przykleja zdjęcie do najbliższego punktu trasy i liczy poprawkę czasu tylko dla tego zdjęcia; pasek „Przesuń wszystkie z tego aparatu” zamienia ją w poprawkę zegara aparatu; „Cofnij”.
5. **Ulubione** (gwiazdka, klawisz U) = okładka wycieczki.
6. **„Zatwierdź i nadaj nazwy”** → szukanie nazw miejsc → **podgląd** (stara → nowa, liczba bez miejsca) → zmiana nazw → „Cofnij nazwy”.
7. **Więcej:** zegar aparatu, zakres dat, nazwa wycieczki, eksport KML+GPX, opis do Intervals.icu, usuń zdjęcie z wycieczki. Kilka wycieczek można połączyć (wielodniowa).
8. **⚙ Ustawienia** (zawsze pod ręką): źródła tras ze stanem połączenia, foldery, opcje nazw, ponowne uruchomienie kreatora.

## 3. Wzór nazwy pliku
`Data - Miejscowość - Miejsce - 001.jpg`, np. `2026-08-14 - Wetlina - Połonina Wetlińska - 001.jpg`.
- **Miejscowość:** najpierw lokalna baza PRG (najbliższy adres do 1,5 km, bez internetu), potem urzędowe nazwy miejscowości z PRNG (Geoportal, do 3 km, potem 8 km; tylko rodzaje: miasto, wieś, osada, kolonia, przysiółek, części).
- **Miejsce:** PRNG — Państwowy Rejestr Nazw Geograficznych (usługa WFS Geoportalu `…/PZGIK/PRNG/WFS/GeographicalNames`, trzy warstwy obiektów fizjograficznych w jednym zapytaniu, okno ±900 m), wybór wg tabeli rodzajów (szczyt, przełęcz, połonina, jezioro… mają pierwszeństwo; łąki, części lasu, potoki tylko bardzo blisko; „region naturalny” pomijany). Gdy brak — OpenStreetMap (Overpass: szczyty, przełęcze, punkty widokowe, schroniska, wody, do 600 m).
- Gdy miejscowość = miejsce — bez powtórzenia. Gdy brak miejscowości (góry) — samo miejsce. Gdy nic — „Bez miejsca”.
- Licznik 001, 002… osobno dla każdej nazwy w folderze; nazwy zajęte przez **inne** pliki są pomijane.
- Opcja „+ aparat”. Wyniki nazw zapamiętane w siatce ~100 m (`nazwy_miejsc.json`); błędy sieci nie są zapamiętywane.

## 4. Ważne miejsca w kodzie — prośba o sprawdzenie
**4.1 Zmiana nazw (`trips.py: rename_plan, apply_plan, undo, remap`).** Dwa kroki: wszystkie pliki → nazwy tymczasowe `.gpsr_<pid>_<n>.jpg`, potem → nazwy docelowe (żeby zamiana nazw „w kółko” działała). Cofanie = ten sam mechanizm odwrotnie. *Pytanie:* co jeśli program padnie między krokami (zostaną pliki `.gpsr_*`)? Czy potrzebny jest dziennik na dysku przed zmianą i naprawa przy starcie? (W trybie Teren dziennik zmian istnieje; w Wycieczkach cofanie jest zapisane w `wycieczki.json` dopiero po udanej zmianie.)

**4.2 Zapis w zdjęciu (`photo_xmp.py`).** Ocena (XMP `xmp:Rating`, EXIF Rating/RatingPercent) i oryginalna nazwa (`xmpMM:PreservedFileName` — pierwsza nazwa zostaje na zawsze). Istniejący pakiet XMP (np. „zdjęcia ruchome” Google/Samsung z danymi w XMP) zostaje: dopisujemy osobny `<rdf:Description>` i usuwamy tylko nasze dwa pola (regex). Zapis atomowy (plik tymczasowy + podmiana), data pliku zachowana, obraz bez ponownej kompresji. *Pytania:* czy regex może uszkodzić cudzy XMP? Czy ExtendedXMP (pakiet > 64 KB w kilku segmentach) jest bezpieczny — teraz: gdy nasz pakiet przekroczy 65 533 B, rezygnujemy z zapisu. Czy dopisywanie drugiego `rdf:Description` jest poprawne dla Lightroom / Windows / Zdjęć Google?

**4.3 Strefy czasowe (`gpx_track.py`, `trips.py`).** Czas zdjęć z EXIF = czas lokalny bez strefy. Czas trasy z GPX/FIT = UTC → zamiana na czas lokalny **komputera** (`astimezone()`). *Ryzyko:* zdjęcia z wycieczki w innej strefie albo z innej pory roku (lato/zima) są liczone strefą bieżącą — przy zmianie czasu w trakcie wycieczki lub przy archiwach sprzed lat. Czy `astimezone()` na zwykłej dacie z przeszłości poprawnie bierze czas letni/zimowy z tamtego dnia (na Windows)? Czy użyć OffsetTimeOriginal z EXIF, gdy jest?

**4.4 Przesuwanie po trasie (`snap_to_track`, `drag_offset`, `apply_to_camera`).** Punkt trasy najbliższy miejscu upuszczenia; gdy trasa przechodzi tamtędy kilka razy (pętla, powrót tą samą drogą), wygrywa przejście najbliższe w czasie dotychczasowej godzinie zdjęcia (kara 2 m za każdą minutę różnicy). Poprawka = czas punktu − czas zdjęcia − poprawka aparatu. „Przesuń wszystkie z aparatu” przenosi poprawkę na zegar aparatu i odejmuje ją od ręcznych poprawek innych zdjęć tego aparatu. *Pytanie:* czy ta „kara czasowa” jest rozsądna? (Przy pisaniu tego dokumentu znalazłem i poprawiłem błąd: odejmowanie dotyczyło też zdjęć z innych aparatów; teraz tylko tego samego aparatu, z testem.) Czy logika jest teraz spójna?

**4.5 Zdjęcia na trasie (`place_photos`).** Zdjęcie z GPS w pliku → pozycja z pliku (chyba że przesunięte ręcznie). Bez GPS → pozycja z trasy (interpolacja, z istniejącymi w 12.x zabezpieczeniami: długie przerwy, zbyt duża prędkość). „Niepewne” = w dziurze śladu albo bez pozycji. *Pytanie:* czy zdjęcia telefonu z „zamrożonym GPS” (stara pozycja) też powinny być porównywane z trasą?

**4.6 Spis zdjęć z folderów (`PhotoIndex`).** `os.walk` po wskazanych folderach, tylko JPG/JPEG, odczyt EXIF Pillow; klucz zmiany = rozmiar + data zmiany pliku. *Ryzyka:* bardzo duże foldery (100 000 zdjęć) przy pierwszym przeglądzie; foldery w chmurze (OneDrive „pliki na żądanie” — odczyt EXIF może pobierać pliki z chmury); HEIC z iPhone’a pominięte. Co proponujecie?

**4.7 Nazwy miejsc (`place_names.py`).** Zapytania równolegle (4 wątki), cache w JSON zapisywany na końcu. *Pytania:* czy tabela rodzajów PRNG i limity odległości dają sensowne nazwy? Czy 4 równoległe zapytania do Geoportalu są w porządku (usługa publiczna)? Wspólny słownik cache zapisywany z kilku wątków — czy widzicie wyścig?

**4.8 Tryby (`modes.py`, `GPS_Renamer.py: set_mode`).** Nowa instalacja (brak ustawień) = Wycieczki; są ustawienia = Teren; zapisany tryb wygrywa. Okno: `QStackedWidget` z ekranem Teren (stary kod) i ekranem Wycieczki (tworzony przy pierwszym przełączeniu). *Pytanie:* czy coś w starym kodzie zakłada, że `root.layout()` to układ ekranu Teren (poprawiliśmy jedno miejsce)?

**4.9 Mapa w oknie (`qt_trips.py: TripMap`).** Leaflet w Qt WebEngine, strona podawana przez lokalny serwer 127.0.0.1 z jednorazowym kluczem (żeby działał podkład OSM). JS → Python przez `console.log("GPSR|…")` przechwytywane w `javaScriptConsoleMessage`; Python → JS przez `runJavaScript`. *Pytanie:* czy to bezpieczne i stabilne? Czy lepiej `QWebChannel`?

**4.10 Wątki w tle (`TripsPage._background`).** Praca w `threading.Thread`, wynik odbierany co 150 ms przez `QTimer` (bez sygnałów Qt z wątku). Jedna flaga `_busy` dla wszystkich zadań. *Pytanie:* czy równoczesne zadania (np. przegląd folderów i szukanie nazw) mogą się zderzyć — `PhotoIndex.data` modyfikowany w tle i czytany w oknie?

## 5. Prostota obsługi — prośba o ocenę
1. Czy kreator (3 kroki) + pusty stan + ⚙ Ustawienia wystarczą, żeby nowy użytkownik w 60 sekund miał pierwszy sukces?
2. Czy „±2 h” wokół wycieczki to dobra domyślna wartość?
3. Czy „Bez miejsca” w nazwie jest dobre, czy lepiej zostawić starą nazwę takiego zdjęcia?
4. Czy słowa w interfejsie są zrozumiałe dla laika („Zegar aparatu”, „niepewne miejsce”, „Opis → Intervals.icu”)?

## 6. Świadomie poza 17.0
Zagranica; pogoda z dnia wycieczki (Open-Meteo); stare archiwa bez GPS; HEIC; album/strona z wycieczki; wyszukiwarka; API Stravy; podpisany instalator; zmiana licencji.

## 7. Pliki pomocnicze
- Zrzuty (Full HD przy 125% i 150%): folder projektu `lata_17.0/zrzuty_17.0/` — ekran wycieczki z mapą, podgląd nazw, pusty start, kreator (3 ekrany), Ustawienia, Teren, O programie, ekran powitalny.
- Opis zmian: `releases/v17.0/docs/ZMIANY_17.md`; instrukcja: `docs/POMOC.md` (część „Tryb Wycieczki”).
- Testy: `releases/v17.0/tests/test_17_0.py` (10 testów nowych funkcji).
