# Pomoc GPS Renamera

## Od zdjęć do nazw plików

1. Kliknij **Wybierz zdjęcia…** i zaznacz pliki JPG/JPEG z jednego folderu. Mogą pochodzić z różnych części Polski.
2. Kliknij **Uruchom analizę** lub **Szukaj ponownie**. Program odczyta EXIF i wyszuka adresy w pobliżu współrzędnych GPS. Promień wyszukiwania określa, jak daleko od punktu szukać adresów. Wynik przybliżony lub brak GPS wymaga sprawdzenia i ewentualnego wpisania adresu ręcznie.
3. Otwórz **Dalej: sprawdź i zmień nazwy**. Aby szybko przejść przez serię zdjęć, kliknij **Wybierz najbliższe adresy**, przejrzyj propozycje, kliknij **Zatwierdź wszystkie wybory**, a potem **Wykonaj**.

## Przyciski w oknie sprawdzania zdjęć

Od lewej:

1. **Wybierz najbliższe adresy** przygotowuje osobną propozycję dla każdego zdjęcia. Zachowuje zatwierdzone adresy i ręczne wybory. Zdjęcia bez GPS, bez pełnego kandydata albo z małą przewagą najbliższego adresu pozostawia do ręcznego sprawdzenia. Próg opisano poniżej.
2. **Zatwierdź wszystkie wybory** pokazuje podsumowanie przygotowanych wyborów. Po potwierdzeniu dodaje zdjęcia do kolejki zmiany nazw.
3. **Zatwierdź bieżący wybór** przypisuje adres z pól edycji uwzględnionym zdjęciom z bieżącej grupy. Użyj klawisza Shift, aby zaznaczyć zakres, i sprawdź pola wyboru obok zdjęć.
4. **Zatwierdź pewne** pokazuje podsumowanie propozycji oznaczonych przez program jako pewne w grupach bez ręcznego wyboru. Po potwierdzeniu dodaje odpowiednie zdjęcia do kolejki zmiany nazw.
5. **Użyj nazwy obszaru** przypisuje uwzględnionym zdjęciom z bieżącej grupy samą nazwę miejscowości lub obszaru, bez ulicy i numeru. Używa wartości z pola **Miejscowość** albo podpowiedzi miejscowości bieżącego zdjęcia.

Za pionową kreską są dwa przyciski operacji:

6. **Wykonaj** zmienia nazwy plików z kolejki po potwierdzeniu. Jeśli są jeszcze zapisane wybory do zatwierdzenia, najpierw je zatwierdź.
7. **Cofnij zmianę** cofa ostatnią decyzję adresową w bieżącym oknie albo przywraca poprzednie nazwy z ostatniej transakcji po potwierdzeniu. Do przywrócenia nazw zachowaj dziennik zmian w folderze zdjęć.

### Kiedy najbliższy adres zostaje do sprawdzenia

Program porównuje odległości od punktu GPS zdjęcia do dwóch najbliższych różnych pełnych adresów. Liczy różnicę między odległością drugiego i pierwszego adresu. Jeżeli różnica wynosi **od 0 m do mniej niż 8 m**, przycisk **Wybierz najbliższe adresy** pozostawia zdjęcie do ręcznego sprawdzenia. Przy różnicy **8 m lub większej** przygotowuje propozycję najbliższego adresu. Gdy dostępny jest tylko jeden pełny kandydat, może go zaproponować bez porównania.

- **9 m i 12 m** dają różnicę **3 m**. Program pozostawia zdjęcie do sprawdzenia.
- **9 m i 17 m** dają różnicę **dokładnie 8 m**. Program proponuje adres oddalony o 9 m.

Próg 8 m dotyczy różnicy odległości, a promień wyszukiwania określa, jak daleko od zdjęcia program szuka kandydatów. Wybraną propozycję nadal trzeba zatwierdzić przed zmianą nazwy.

## Pobieranie i przechowywanie PRG

PRG to Państwowy Rejestr Granic. GPS Renamer korzysta z granic województw i punktów adresowych Głównego Urzędu Geodezji i Kartografii (GUGiK). [PRG w Geoportalu](https://www.geoportal.gov.pl/pl/dane/panstwowy-rejestr-granic-prg/)

- **Zdjęcia z jednego województwa:** jeśli wszystkie punkty i ich obszary wyszukiwania mieszczą się w jednym województwie, program korzysta z bazy tego województwa. Pobierze jedną paczkę tylko wtedy, gdy brakuje tej bazy.
- **Zdjęcia z kilku województw:** program ustala, które województwa są potrzebne, i pobiera brakujące paczki dla każdego z nich. Zdjęcie zrobione przy granicy województw może wymagać bazy po obu stronach granicy.
- **Pierwsza analiza w nowym regionie:** pobieranie i przetwarzanie dużej paczki do bazy SQLite może potrwać. W komunikatach pojawia się nazwa województwa i etap pobierania lub importu. Pozostaw analizę uruchomioną albo użyj **Zatrzymaj**, jeśli chcesz przerwać.
- **Kolejne analizy:** gotowe bazy `prg-<TERYT>.sqlite` są używane ponownie, bez ponownego pobierania. Program nie odświeża automatycznie istniejących baz. Wspólny katalog to `%ProgramData%\GPS Renamer\PRG`. Gdy go nie ma, aplikacja korzysta z `%LOCALAPPDATA%\GPS Renamer\PRG`. Deinstalacja pozostawia wspólne bazy na dysku. Przycisk **Wyczyść cache** dotyczy pamięci podręcznej adresów w folderze zdjęć.

## Internet i prywatność

Z gotowymi bazami PRG dopasowanie adresów odbywa się na komputerze. Jeśli brakuje paczki, program może spróbować pobrać ją z GUGiK także wtedy, gdy **Geokodowanie online** jest wyłączone. Zapytanie o paczkę wskazuje kod województwa. Jeśli pobranie się nie uda, w komunikatach pojawi się informacja o brakującym regionie. Możesz sprawdzić dostępne wyniki, uzupełnić adres ręcznie lub ponowić analizę po odzyskaniu połączenia.

**Geokodowanie online** jest domyślnie wyłączone. W **Ustawieniach online** można podać adres HTTPS własnej usługi lub dostawcy zgodnego z Nominatim lub Overpass, którego warunki zezwalają na to użycie. Puste pole wyłącza daną usługę. Program nie zakłada konta ani nie kupuje dostępu. Po włączeniu i potwierdzeniu pokazanych dostawców program może przekazać im współrzędne lub obszar wyszukiwania. Ręczne otwarcie mapy OSM albo sprawdzenie punktu w Geoportalu może wysłać współrzędne, obszar lub szukany adres niezależnie od przełącznika. Pliki zdjęć pozostają na komputerze. [Polityka publicznej usługi Nominatim](https://operations.osmfoundation.org/policies/nominatim/) · [© OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright)

## Wznawianie pracy i cofanie

- Jeśli analiza trwa, sprawdź panel **Komunikaty programu**. Pokazuje odczyt EXIF, pobieranie PRG, import i informację o zakończeniu. Po zatrzymaniu poczekaj, aż przycisk rozpoczęcia analizy znów będzie dostępny.
- Przed zmianą nazw zrób kopię zdjęć. Przycisk **Cofnij zmianę** może cofnąć ostatnią decyzję adresową albo przywrócić nazwy z ostatniej transakcji po potwierdzeniu. Zachowaj `GPS_Renamer_dziennik_zmian.json` w folderze zdjęć.
- `GPS_Renamer_Dane` zawiera dane robocze, w tym wyniki i pamięć podręczną. Raport i dziennik mogą zawierać nazwy plików, adresy lub współrzędne. Sprawdź je przed udostępnieniem.

Copyright Rafał Kotyła & AI
