# Zmiany w wersji 18.0 (względem 17.0)

**Planowanie wycieczek — jak w Mapy.com.** W trybie Wycieczki nowy przycisk **🗺 Zaplanuj wycieczkę** otwiera okno planowania: zaznaczasz trasę na mapie, program liczy długość, czas, podejścia, pokazuje profil wysokości, pogodę i godzinę powrotu, a gotowy plan zapisujesz na liście wycieczek albo jako GPX na zegarek.

## Planowanie trasy
- **Sposób podróży** jak w Mapy.com: **Pieszo** (szlakami), **Szybki marsz**, **Rower górski**, **Rower szosowy**.
- **Klik na mapie**: najpierw start A i meta B, potem każdy klik dodaje punkt **po drodze** (w miejscu, gdzie najmniej wydłuża trasę; meta zostaje metą). Przełącznik **Nowy punkt: po drodze / na koniec** pozwala przedłużać trasę za metę. **Prawy klik na mapie** — menu „Dodaj do trasy”: po drodze, jako nową metę albo jako nowy start. **Przeciągnij punkt**, by go przesunąć; **klik na linii** dodaje punkt pośredni, który przeciągasz tam, którędy trasa ma iść. Prawy klik na punkcie — menu (nazwa, prosta linia, usuń).
- **Lista punktów** po lewej: przeciąganiem albo przyciskami **↑ ↓** zmieniasz kolejność, w menu punktu **Ustaw jako metę**, dwuklik — nazwa punktu. Przy każdym odcinku długość i sposób wyznaczenia.
- **Okno da się układać:** krawędź między lewą kolumną a mapą i między mapą a dolnym panelem przesuwasz myszką. Dzień, słońce, pogoda, podpowiedź i kalorie chowają się pod zwijaną belką w Podsumowaniu, by lista punktów była jak najdłuższa.
- **⇄ Odwróć**, **↺ Wróć do startu** (pętla), **↶ Cofnij**, **Wyczyść**.
- **Prostą linią** — przełącznik nad mapą albo menu punktu: odcinek bez drogi (łąka, plaża, przez las), zaznaczony na żółto, liczony do długości i profilu.
- **Nazwy punktów, nie współrzędne:** kliknięty punkt sam dostaje nazwę — najpierw od razu miejscowość, po chwili dokładniej: pomnik przyrody, zamek, park czy las z OpenStreetMap, a gdy tam brak — obiekt z rejestru nazw PRNG (Geoportal), np. „Bażantarnia, Elbląg”, „Zamek w Malborku”, „pomnik przyrody Bartek”. Te same nazwy na liście, w przebiegu, PDF i GPX; nazwy wpisanej ręcznie program nie zmienia.
- **Szukaj miejsca po nazwie** (np. „Frombork”, „Wieża Kopernika”) — wynik dodaje się jako kolejny punkt.
- **Mapy** jak w 17.0 (OpenStreetMap, CyclOSM, turystyczna, lotnicza, ortofotomapa) + **szlaki piesze i rowerowe**.

## Podsumowanie
- **Długość, czas, podejścia, zejścia.** Czas pieszo wg reguły turystycznej (4 km/h + 300 m podejścia na godzinę, DIN 33466), rowerem — średnia prędkość + podjazdy.
- **Profil wysokości** pod mapą: najwyższy i najniższy punkt, najbardziej strome miejsce; ruch myszy po profilu pokazuje miejsce na mapie.
- **Nawierzchnie** (asfalt, kostka, szuter, droga gruntowa, prosta linia) — kolorowy pasek z procentami (z openrouteservice).
- **Dzień i godzina wyjścia → przewidywany powrót**, **wschód i zachód słońca** (liczone w programie, bez internetu) i ostrzeżenie „powrót po zachodzie — wyjdź najpóźniej o …”.
- **Pogoda na dzień wycieczki** (Open-Meteo, bez konta, do 16 dni naprzód): opis, temperatura, opady, wiatr i porywy, godzina po godzinie w czasie marszu oraz rady (kurtka, burza, upał, mróz, UV).
- **🌦 Pogoda na mapie** (przycisk nad mapą): temperatura i niebo, opady albo wiatr w punktach co kilka km — na godzinę, o której tam będziesz. Przy wietrze trasa ma kolory: czerwony = w twarz, żółty = z boku, zielony = w plecy, a w podsumowaniu „w twarz X% trasy”.
- **📍 Co warto zobaczyć** (przycisk nad mapą + zakładka): po wyznaczeniu trasy program sam szuka zamków, pałaców i dworów, zabytkowych kościołów i stacji kolejowych, zabytków architektury, muzeów, ruin, pomników przyrody, punktów i wież widokowych do 1 km od trasy. Usługi (parkingi, wiaty, woda, toalety, jedzenie, sklepy) po zaznaczeniu pola. Klik w znaczek albo **+ Dodaj do trasy** = przystanek, trasa przelicza się przez to miejsce.
- **Przebieg trasy — dwa stopnie** (zakładka): główne punkty (start, większe miejscowości, Twoje punkty, meta) z kilometrem, godziną i 3 najciekawszymi miejscami; **Szczegóły** — mniejsze miejscowości, podejścia/podjazdy i skręty (z openrouteservice). Kopiowanie do schowka (Więcej).
- **💡 Kiedy najlepiej wyjść:** podpowiedź godziny wyjścia (deszcz, wiatr pod koniec trasy, zmrok), a przy pętli — czy jechać w drugą stronę („pod wiatr na początku, z wiatrem na powrót”); przycisk **Zastosuj**.
- **🚆 Pociągiem:** najbliższa stacja kolejowa przy starcie i mecie oraz stacje po drodze (OpenStreetMap), na mapie i w przebiegu trasy.
- **🔥 Kalorie na wesoło:** szacunek dla kobiety i mężczyzny, w batonikach, plus żartobliwa uwaga o wodzie.
- **Link do trasy w Mapy.com** (Więcej): otwórz w przeglądarce albo skopiuj i wyślij znajomym / na telefon.
- Jedno zapytanie do OpenStreetMap na miejsca i miejscowości, ponowienie po błędzie i pamięć wyników — mniej czekania i mniej błędów „serwer przeciążony”.

## Zapis i eksport
- **+ Nowa trasa** (z pytaniem o zapis bieżącej) i **← Ekran główny** nad mapą.
- **Zapisz jako planowaną** — plan trafia na listę „Ostatnie wycieczki” (rodzaj „Planowana …”, linia przerywana). Prawy przycisk na planie › **Edytuj plan…**
- **GPX na zegarek** — ślad z wysokościami i nazwanymi punktami (Garmin Connect › Kursy › Importuj, Polar Flow › Trasy, Suunto, Coros).
- **Otwórz GPX do poprawki** (Więcej) — wczytany ślad (niebieski) można dzielić punktami i poprawiać; przesunięty fragment wyznacza się od nowa.
- **PDF planu** (Więcej) — mapa, profil, podsumowanie, pogoda (też na trasie) i do wyboru: **checklista** do odhaczania (główne miejscowości z godziną i najciekawsze miejsca z kratkami ☐) albo wersja **ze szczegółami** (mniejsze miejscowości, podjazdy, skręty).
- **Porównanie planu z przejściem:** na prawdziwej wycieczce prawy przycisk › **Porównaj z planem** › wybierz plan. Na mapie plan kropkowany, a pod spodem: długość planu i przejścia, zgodność z planem w %, liczba zboczeń i najdalsze odejście.

## Silnik tras — darmowe klucze
- Trasy po drogach i szlakach wyznacza serwis w internecie: **Mapy.com** (polecany, ten sam silnik co mapy.cz; 250 000 darmowych kredytów miesięcznie, jedna trasa = 4) albo **openrouteservice** (darmowy; podaje też nawierzchnie). Każdy użytkownik wpisuje własny darmowy klucz: **Więcej › Klucze serwisów tras…** (zapisane na tym komputerze, zaszyfrowane).
- Bez klucza działa rysowanie prostą linią, pogoda, słońce, szukanie miejsc (OpenStreetMap) i ciekawe miejsca.
- Gdy główny serwis nie znajdzie odcinka, program próbuje drugiego.

## Pomoc
- **Pomoc planowania** (`docs/POMOC_PLANOWANIE.md`): klawisz **F1** i przycisk **Pomoc (F1)** w oknie planowania oraz **Instrukcja krok po kroku** w oknie kluczy. Krok po kroku: założenie konta i klucza Mapy.com, klucz openrouteservice, wpisanie kluczy, planowanie, GPX na zegarek (Garmin, Polar, Suunto, Coros), porównanie, rozwiązywanie problemów.
- openrouteservice pod nowym adresem api.heigit.org. Ciekawe miejsca: ponowienie po błędzie i zrozumiały komunikat przy przeciążeniu. Usunięte niedziałające serwery zapasowe Overpass (także w nazwach miejsc i w trybie Teren).

## Pozostałe
- Wersja 18.0 wszędzie (okno, instalator, README, Pomoc, User-Agent).
- Nowe pliki: `route_planner.py` (logika bez Qt), `qt_planner.py` (okno), testy `tests/test_18_0.py`.
