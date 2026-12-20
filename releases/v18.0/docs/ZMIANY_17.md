# Zmiany w wersji 17.0 (względem 16.1)

**GPS Renamer — zdjęcia, trasy i wspomnienia z wycieczek.** Od 17.0 program ma dwa tryby: **Wycieczki** (nowy, dla każdego, kto chodzi, jeździ na rowerze albo pływa kajakiem i robi zdjęcia) i **Teren** (inwentaryzacja — wszystko jak w 16.1). Tylko Polska; zagranica w kolejnych wersjach.

## Dwa tryby: Wycieczki i Teren
- Przełącznik **Wycieczki | Teren** na górnym pasku, dobrze widoczny. Program pamięta wybrany tryb.
- Nowa instalacja startuje w trybie **Wycieczki**; aktualizacja z 16.x zostaje w trybie **Teren** (bez zmian w pracy).
- Tryb zmienia tylko to, co widać. Ustawienia nazwy z trybu Teren (Twój szablon) zostają nienaruszone.

## Ekran Wycieczki
- **⚙ Ustawienia** (u góry, zawsze pod ręką): źródła tras ze stanem połączenia (Intervals.icu, Polar Flow, Strava ZIP, Garmin/Google ZIP, plik), foldery ze zdjęciami, opcje nazw (internet, aparat, zapis XMP, opis do Intervals) i ponowne uruchomienie kreatora. Przycisk konta po lewej pokazuje „● Polar · Intervals (połączone)”.
- **Kreator „Pierwsze kroki”** przy pierwszym uruchomieniu (i z przycisku u góry): do czego używasz programu (Wycieczki / Teren), gdzie trzymasz zdjęcia, skąd masz trasy — i od razu pierwszy import.
- **Dodaj wycieczkę:** Strava (archiwum ZIP z eksportu konta), Polar i Intervals.icu (konto, jak w 16.1), Garmin / Google Takeout (ZIP), pojedynczy plik GPX, FIT lub TCX, **Wycieczka ze zdjęć** (bez zegarka: dzień zdjęć z GPS z telefonu staje się wycieczką; linia przerywana pokazuje kolejność zdjęć), **Wszystkie wycieczki…** (Historia: wybór z całego archiwum).
- Duże archiwum (ponad 10 tras): okno Historii — zaznaczasz wycieczki do dodania.
- **Pusty stan** przy pierwszym uruchomieniu: dwa duże przyciski „Dodaj trasę” i „Utwórz wycieczkę ze zdjęć” z krótkim wyjaśnieniem.
- **Lista ostatnich wycieczek** z okładką (ulubione zdjęcie albo mały rysunek śladu), datą, rodzajem, km, liczbą zdjęć i stanem („w toku”, „nazwy nadane”).
- **Automatyczna nazwa wycieczki:** „14.08.2026 · Połonina Wetlińska” (nazwę można zmienić).
- **Wycieczki wielodniowe:** zaznacz kilka (Ctrl) › prawy przycisk › **Połącz w jedną wycieczkę**; **Zakres dat…** ustawia początek i koniec ręcznie.

## Zdjęcia na trasie
- **Foldery ze zdjęciami** (aparat, telefon, z podfolderami) wskazujesz raz. Program prowadzi ich spis (data, GPS, aparat) i przegląda ponownie tylko nowe pliki.
- **Dodaj zdjęcia z tej wycieczki** — program sam bierze zdjęcia z czasu wycieczki ±2 godziny. Zdjęcia spoza folderów: **Więcej › Dodaj zdjęcia z dysku…**
- **Mapa wycieczki w oknie** (OpenStreetMap, mapa turystyczna, zdjęcie lotnicze, ortofotomapa Geoportalu): ślad, start i meta, **kropki zdjęć**. Zdjęcie z GPS stoi w swoim miejscu, zdjęcie z aparatu bez GPS — na trasie według godziny.
- **Pasek miniatur** pod mapą (według czasu). Klik miniatury podświetla kropkę, klik kropki — miniaturę; dwuklik otwiera zdjęcie. Miniatury tworzą się w tle i są zapamiętane.
- **Przesuwanie zdjęcia po trasie:** złap kropkę myszką i upuść tam, gdzie zdjęcie zrobiono — kropka „przykleja się” do trasy. Domyślnie poprawia tylko to zdjęcie; na dole pasek „Przesunięto o +4 min · **Przesuń wszystkie z tego aparatu** · **Cofnij**”.
- **Zegar aparatu…** (Więcej) — przesunięcie wszystkich zdjęć danego aparatu o N minut.
- **Niepewne miejsca** oznaczone: kropka z przerywaną czerwoną obwódką i „?” na miniaturze (dziura w śladzie albo zdjęcie poza trasą).

## Ulubione i okładka
- **☆ Ulubione** (albo klawisz U) przy zaznaczonej miniaturze — dowolna liczba gwiazdek; okładka wycieczki pokazuje 1 duże i do 4 małych.
- Gwiazdka zapisuje się od razu w programie, a w pliku zdjęcia dopiero przy nadawaniu nazw: **XMP Rating = 5** i EXIF Rating (widzi to Eksplorator Windows, Lightroom, digiKam).

## Nazwy plików
- Wzór: `Data - Miejscowość - Miejsce - 001.jpg`, np. `2026-08-14 - Wetlina - Połonina Wetlińska - 001.jpg` (bez ulicy i numeru domu).
- **Miejsce** z urzędowego **Państwowego Rejestru Nazw Geograficznych** (PRNG, GUGiK — szczyty, przełęcze, połoniny, jeziora, wodospady, polany, uroczyska), potem z OpenStreetMap, a gdy nic w pobliżu — sama miejscowość (bez „Wetlina - Wetlina”). W górach bez miejscowości w pobliżu: samo miejsce, np. `2026-08-14 - Wysokie Berdo - 001.jpg`.
- **Miejscowość** z lokalnych baz adresów PRG (bez internetu), a w lesie i w górach z nazw miejscowości PRNG.
- Wyniki zapamiętane (siatka ok. 100 m) — kolejne wycieczki w tych samych miejscach nie pytają serwerów.
- **+ aparat w nazwie** — przełącznik w podglądzie; podpowiedź, gdy w wycieczce są dwa aparaty.
- **Podgląd przed zmianą nazw:** pary „stara → nowa”, liczba zdjęć bez miejsca, napis „Wszystko można cofnąć”. Zajęte nazwy (inne pliki w folderze) są pomijane.
- **Oryginalna nazwa pliku zapisana w zdjęciu** (XMP `xmpMM:PreservedFileName`) — zostaje pierwsza nazwa, także po kolejnych zmianach. Obraz nie jest ponownie kompresowany, data pliku zostaje.
- **Cofnij nazwy** — przywraca poprzednie nazwy całej wycieczki.

## Mapa
- **Szlaki rowerowe i piesze w całej Polsce** — nakładki na mapie wycieczki (przycisk warstw w rogu mapy), z OpenStreetMap (waymarkedtrails.org). Nowy podkład **Mapa rowerowa (CyclOSM)**: drogi rowerowe, ścieżki, parkingi i serwisy rowerowe.

## Eksport i opis
- **Eksport: KML i GPX** (Więcej) — trasa i pinezki zdjęć (KML z miniaturą i opisem miejsca, ulubione jako gwiazdki) do Google Earth, „Moich map” Google, Mapy.com albo QGIS.
- **Opis → Intervals.icu** — gdy wycieczka pochodzi z Intervals.icu: opis aktywności dostaje liczbę zdjęć, ulubione i miejsca po kolei; pole „Wysyłaj sam po każdym nadaniu nazw”.

## Bezpieczeństwo zdjęć
- **Zmiana nazw „wszystko albo nic”**: gdy plik jest zajęty albo brakuje miejsca, wszystkie zdjęcia wracają do poprzednich nazw. Dziennik zmian (`zmiana_nazw_w_toku.json`) pozwala przywrócić nazwy także po nagłym wyłączeniu komputera — przy następnym starcie.
- Program **nigdy nie nadpisuje** innego pliku; „Łąka” i „Laka” to różne nazwy.
- **Oceny**: 5 gwiazdek dostają tylko ulubione; oceny innych zdjęć (np. z Lightrooma) zostają. „Cofnij nazwy” przywraca pierwotne nazwy i oceny, także po kilku zatwierdzeniach.
- **RAW + JPG**: plik RAW (CR3, NEF, ARW, DNG…) i opis `.xmp` o tej samej nazwie dostają nową nazwę razem ze zdjęciem.
- **HEIC (iPhone)**: ta wersja czyta tylko JPG — program mówi, ile zdjęć HEIC pominął, i podpowiada ustawienie iPhone’a „Najbardziej zgodne”.
- **Zapis gwiazdek i pierwotnej nazwy w pliku zdjęcia jest domyślnie wyłączony** (pole w podglądzie i w Ustawieniach). Ulubione i okładki działają w programie bez zmiany zawartości zdjęć. Po włączeniu: zdjęcia z nietypowymi danymi (inny zapis XMP, nietypowy EXIF, ponad 64 KB) są pomijane bez zmian — miniatura w pliku nigdy nie jest usuwana.
- Nazwy robocze są losowe, a żadna zmiana nazwy (także cofnięcie i naprawa po awarii) nie nadpisuje istniejącego pliku. „Cofnij nazwy” nie cofa połowy: gdy brakuje pliku, mówi którego i zachowuje historię.
- Zamiana nazw A ↔ B nie psuje spisu zdjęć ani miniatur; zdjęcie należące do dwóch wycieczek ma nową ścieżkę w obu.
- „Przesuń wszystkie z tego aparatu” nie cofa zdjęć z GPS ustawionych ręcznie na trasie; przy nieznanym aparacie jest wyłączone. Przeciągnięcie przez północ zmienia datę w nazwie.
- Szukanie nazw miejsc można **przerwać** (przycisk „Przerwij szukanie nazw”).
- Zdjęcia, dla których nic nie znaleziono („bez miejsca”), **zostają ze starą nazwą**.
- Pliki OneDrive „tylko w chmurze” są pomijane (program ich nie pobiera) i liczone w komunikacie.
- Gdy danych w zdjęciu nie da się bezpiecznie zapisać (nietypowy zapis albo ponad 64 KB), zdjęcie zostaje nietknięte, a program mówi, ile takich było.
- Szukanie nazw: dwa zapytania naraz i ponowna próba, gdy serwer jest przeciążony. „Wyślij opis do dziennika treningów (Intervals.icu)” widać tylko przy połączonym koncie.
- Uszkodzona lista wycieczek jest odkładana obok (`wycieczki_uszkodzony_….json`), a przy każdym zapisie powstaje kopia `wycieczki.bak`.
- Eksport GPX zapisuje czas w UTC (zgodnie ze standardem). Łączenie dni nie przenosi poprawki zegara z jednego dnia na inne.

## Inne
- **Ekran powitalny** przy starcie i okno **O programie**: „Autor i kierownik projektu: Rafał Kotyła · © 2026 Rafał Kotyła, prawa autorskie należą do autora · Programowanie i konsultacje: Claude (Anthropic), ChatGPT (OpenAI), Gemini (Google) · GNU GPL v3 · gps-renamer.kotel.net.pl”.
- **Prośba o kontakt** dla osób rozwijających kod (README, O programie).
- **Notatka do zdjęcia** w trybie Wycieczki — opis zapisany w pliku (jak w 16.0).
- README: jak uruchomić instalator, gdy Windows pokazuje ostrzeżenie SmartScreen.

## Dla programistów
- Nowe moduły: `modes.py` (tabela trybów), `trips.py` (wycieczki, bez Qt), `place_names.py` (PRNG/OSM), `photo_xmp.py` (Rating, PreservedFileName), `qt_trips.py` (ekran Wycieczki), `qt_about.py` (powitanie, O programie).
- Pliki danych w `%APPDATA%\GPS_Renamer`: `wycieczki.json`, `indeks_zdjec.json`, `nazwy_miejsc.json`, `miniatury\`.
- Uruchomienie bez ekranu powitalnego: `GPS_Renamer.exe --bez-powitania`.
- Testy: `tests/test_17_0.py`.
