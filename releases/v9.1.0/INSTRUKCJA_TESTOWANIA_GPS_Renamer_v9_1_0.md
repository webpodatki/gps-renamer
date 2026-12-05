# GPS Renamer v9.1.0 — testy interfejsu

## Zmiany w v9.1.0
- Przyciski kolejności nazwy mają krótsze etykiety: „Miejsce + data” i „Data + miejsce”.
- Oba przyciski używają tej samej niebieskiej ikony dokumentu.
- Obwódki przycisków nazw są bardzo jasnoniebieskie.
- Wybór promienia jest realizowany przez cztery przyciski: 20 m, 50 m, 100 m i 200 m.
- Pasek promienia zajmuje szerokość obu przycisków nazewnictwa łącznie.
- Zachowano zielone wyróżnienie aktywnego promienia oraz domyślne 50 m.
- Zmieniono numer wersji w nagłówku, tytule okna i identyfikatorze User-Agent.

## Uruchomienie w PyCharm
1. Rozpakuj ZIP do osobnego katalogu.
2. Otwórz projekt w PyCharm.
3. Zainstaluj zależności:
   `pip install -r requirements_GPS_Renamer_v9_1_0.txt`
4. Uruchom `GPS_Renamer_v9_1_0.py`.

## Zalecany test
1. Sprawdź, czy oba duże przyciski zachowują skalowanie przy zmianie rozmiaru okna.
2. Sprawdź, czy ikona kartki jest identyczna na obu przyciskach.
3. Sprawdź, czy cztery przyciski promienia zajmują tę samą łączną szerokość co dwa przyciski nazw.
4. Kliknij kolejno 20 m, 50 m, 100 m i 200 m. Aktywny wybór powinien być wyróżniony na zielono.
5. Uruchom analizę na kopii kilku zdjęć i sprawdź, czy wybrany promień jest uwzględniany w analizie.

## Zakres weryfikacji wykonanej przed przekazaniem
- Składnia Pythona: sprawdzona przez `ast.parse`.
- Spójność odwołań do ikon: sprawdzona statycznie.
- Nie wykonano testu GUI w Windows, rzeczywistych zapytań geokodowania ani operacji zmiany nazw.
- Testy wykonaj na kopii zdjęć, nie na jedynych oryginałach.

Nie zmieniano repozytorium GitHub, Cloudflare ani nie budowano pliku EXE.
