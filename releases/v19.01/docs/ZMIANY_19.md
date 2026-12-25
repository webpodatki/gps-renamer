# Zmiany w wersji 19.01 (względem 19.0)

- **Aktualizacja z programu:** gdy jest nowa wersja, okno pokazuje opis zmian i przycisk **Pobierz i zainstaluj**. Instalator pobiera się w tle, a program uruchamia go tylko wtedy, gdy zgadza się suma SHA-256 podana przez GitHuba. Wersja przenośna odsyła do strony wydania.
- **Instalator uruchomiony przez program** od razu proponuje dotychczasowy folder i skróty. Wystarczy kliknąć **Zainstaluj**.
- **O programie › Sprawdź aktualizacje:** sprawdzenie na żądanie, także wersji wcześniej pominiętej.
- **Adresy w Polsce (PRG):** nowe okno z datą danych każdego województwa i przyciskiem **Odśwież**. Raz w miesiącu program sprawdza, czy GUGiK ma nowsze paczki, i o tym informuje. Dotąd raz pobrane województwo nigdy się nie zmieniało.
- **Ostatnie prace:** przycisk **✕** usuwa wpis z listy. Zdjęcia i zapisana praca zostają na dysku.
- **Zdjęcia z lasu i pól:** wśród propozycji nie ma już „Polska (ląd)”.
- **Kafelek „Zdjęcia”:** po wybraniu nowych zdjęć nie pokazuje liczby „z GPS” z poprzedniego folderu.
- Numer „19.01” jest starszy od „19.1”, więc następne wydania będą wykrywane prawidłowo.
- Nowe pliki: `qt_update.py`, `qt_prg.py`, `tests/test_19_01.py`.

# Zmiany w wersji 19.0 (względem 18.1)

**Zdjęcia z zagranicy.** Program podaje adresy z rejestrów państwowych i nazwy miejsc w 43 krajach i terytoriach Europy, bez czekania na serwery OpenStreetMap.

- **Okolice zdjęć pobierają się same** podczas analizy i zostają na dysku. Drugi raz w tym samym miejscu internet nie jest potrzebny.
- **Adresy z numerami** tam, gdzie kraj udostępnia rejestr (m.in. Litwa, Czechy, Słowacja, Niemcy bez Bawarii, Austria, Norwegia, Dania, Francja, Włochy, Hiszpania, Chorwacja).
- **Najbliższe ulice, jeziora, szczyty, zatoki i parki** z odległością tam, gdzie numeru domu nie ma (np. Szwecja, Wielka Brytania, Węgry, Grecja).
- **Do 6 propozycji** za granicą, a **Wybierz najbliższe** przyjmuje tam także nazwę bez numeru domu.
- **Bez internetu** (albo gdy zapora czeka na zgodę) program mówi, że brakuje danych okolicy, i kończy analizę.
- **Okno „Dane zagraniczne”** (Ustawienia): lista krajów, ile się pobierze i ile zajmie na dysku, wolne miejsce, pobranie całego kraju, usuwanie, wybór katalogu i przycisk **Otwórz katalog**. Od 500 MB program dodatkowo ostrzega.
- **Pisownia miejscowości:** miejscowa (Kaunas), polska (Kowno) albo obie: Kaunas (Kowno).
- **Mapy.com ↗ zamiast Geoportalu** przy zdjęciu z zagranicy: otwiera miejsce zdjęcia w przeglądarce.
- **Polskie warstwy mapy** (PRG, EGiB, lasy, ortofoto Geoportalu) nie pokazują się przy zdjęciach z zagranicy.
- **Tytuł grupy bez adresu** za granicą to nazwa („Sigtuna · okolica: Olofsgatan”), a nie współrzędne.
- **Wycieczki i planowanie:** miejscowości i miejsca za granicą z tych samych danych; polski rejestr PRNG jest tam pomijany.
- **Planowanie zaczyna się od pytania „Jaką podróż planujesz?”** — pieszo, szybki marsz, rower górski, **cross / gravel** (nowość), rower szosowy albo **samochód** (nowość). Pytanie wraca przy „+ Nowa trasa”.
- **Planer tras za granicą:** wschód i zachód słońca oraz pogoda w czasie miejscowym, szukanie miejsca bez klucza na całym świecie (najpierw w okolicy trasy), polski rozkład pociągów tylko przy trasach w Polsce.
- **Własny skrót i prom** w planerze: gdy serwis tras nie zna ścieżki, kładki albo promu i prowadzi dookoła, prawy klik na początku przejścia › **╱ Własny skrót stąd…** albo **⛴ Prom stąd…**, potem klik na końcu. Program łączy te miejsca kreską, a resztę prowadzi po drogach. Kliknięcie na kresce dodaje zakręt. Przy podejrzanie dużym objeździe program sam o tym podpowiada.
- **Aparat bez GPS w innej strefie czasowej:** program pyta raz, czy zegar aparatu pokazywał czas miejsca wycieczki, czy czas z domu, i dopiero wtedy ustawia zdjęcia na trasie. Strefę czasową zna dla miejsc na całym świecie.
- **Pomoc w każdym oknie:** przycisk **Pomoc** i klawisz **F1** otwierają od razu rozdział o danym oknie. Nowe rozdziały: zegar aparatu, ustawienia Wycieczek, historia wycieczek, oznaczanie na zdjęciu i statystyki aparatów.
- OpenStreetMap (Nominatim, Overpass) zostaje w zapasie przy włączonym „Geokodowaniu online”.
- **Drobne:** napisy pod mapą i na przyciskach propozycji mieszczą się w wąskim oknie.
- Nowe pliki: `foreign_data.py`, `qt_foreign.py`, `qt_help.py`, `time_zones.py`, `tests/test_19_0.py`. Nowe biblioteki: `pyarrow`, `tzdata`.
