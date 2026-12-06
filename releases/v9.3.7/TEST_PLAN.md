# Plan testów — GPS Renamer v9.3.7

## Testy funkcjonalne — do wykonania na Windows
1. Uruchom program po świeżym rozpakowaniu. Potwierdź, że opcja geokodowania online jest domyślnie wyłączona.
2. Przeanalizuj folder zawierający zdjęcia z GPS i pustym cache. Oczekiwane: brak zapytań do Nominatim i Overpass; raport wskazuje brak lokalnie zapisanego adresu.
3. Przeanalizuj folder z lokalnym cache. Oczekiwane: cache jest używany bez zapytań sieciowych.
4. Włącz geokodowanie online. Oczekiwane: przed analizą pojawia się komunikat o wysyłaniu współrzędnych GPS i prośba o potwierdzenie.
5. Odrzuć potwierdzenie. Oczekiwane: opcja pozostaje wyłączona, analiza działa offline.
6. Zaakceptuj potwierdzenie. Oczekiwane: Nominatim i — gdy potrzebne — Overpass działają jak w dotychczasowym przepływie.
7. Sprawdź zatrzymanie, wznowienie, raport CSV/XLSX, podgląd nazw i cofanie zmiany nazw w obu trybach.

## Testy prywatności / sieci — do wykonania na Windows
- Uruchomić test offline z monitorowaniem połączeń procesu; potwierdzić brak DNS/HTTP(S) do Nominatim i Overpass.
- Potwierdzić, że żadne inne zapytanie nie przekazuje lokalizacji.
- Zweryfikować komunikat zgody i dokument PRIVACY.md z perspektywy użytkownika.

## Testy automatyczne i budowania — wyniki dla commita 1691fc80c9fe61a46aa62fd08640615a9c71ce9d
- PASS: kompilacja składniowa pliku kandydata v9.3.7 w GitHub Actions.
- PASS: zestaw istniejących testów jednostkowych — 11/11. Uwaga: zestaw ten nie jest dedykowanym testem nowego mechanizmu zgody/offline.
- PASS: budowanie Windows EXE przez PyInstaller 6.22.3 na Python 3.14.10 w GitHub Actions.
- PASS: artefakt GPS_Renamer_v9.3.7-unsigned-test został utworzony i pobrany; zawiera EXE oraz plik SHA-256.
- PASS: EXE ma poprawny nagłówek PE (MZ, PE\0\0); SHA-256 EXE: 7b98b9d5d67dcd61fdf1f7c6d03c5b7affb360139a7e1a78408d3075870ae10e.
- PASS: SHA-256 ZIP artefaktu: e18093c3867de2cbdfe57c7be38b2b399e0e57e9787b34a372db1cf6f19dec7f; suma EXE zgadza się z dołączonym plikiem .sha256.
- PASS (przegląd statyczny): ustawienie zgody startuje jako wyłączone; ścieżki wywołujące Nominatim i Overpass są osiągane w workerze wyłącznie w gałęzi z aktywną zgodą; w trybie offline worker wykorzystuje cache i zapisuje status OFFLINE_BRAK_CACHE dla brakujących wpisów.
- BLOCKED: uruchomienie GUI i ręczne sprawdzenie checkboxa/okna zgody, analizy, pauzy, wznowienia, raportów, podglądu nazw i cofania.
- BLOCKED: monitoring ruchu sieciowego procesu w trybie offline; przegląd statyczny nie zastępuje testu DNS/HTTP(S).
- BLOCKED: test online z rzeczywistymi usługami Nominatim i Overpass.
- BLOCKED: test uruchomienia pobranego EXE na Windows 10/11 użytkownika.

## Wynik
CI i kompilacja EXE przeszły. Kandydat nadal nie jest wydaniem produkcyjnym: najważniejsze testy zachowania GUI i rzeczywistego ruchu sieciowego pozostają do wykonania na Windows. Sam udany build nie potwierdza pełnej poprawności funkcjonalnej ani spełnienia wszystkich wymagań SignPath.

## Korelacja adresów zdjęć
- Sprawdzić domyślne 15 m i 120 s, zmianę ustawień oraz tryb z wyłączoną korelacją.
- Sprawdzić, czy sprzeczne wiarygodne numery pozostają do weryfikacji bez wstępnego zatwierdzenia zmiany nazwy.
- Dla krótkiej serii ze skokiem i powrotem GPS wybrać jeden wiersz i potwierdzić adres sesji. Sprawdzić nazwy wszystkich zdjęć z serii, dane źródłowe w CSV i liczby w wygenerowanym ponownie XLSX.
- Powtórzyć analizę offline z pustym i częściowym cache. Potwierdzić, że korelacja nie wykonuje zapytań i niczego nie dopisuje do cache geokodera.
