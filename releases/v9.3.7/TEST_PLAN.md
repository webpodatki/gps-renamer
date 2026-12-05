# Plan testów — GPS Renamer v9.3.7

## Testy funkcjonalne

1. Uruchom program po świeżej instalacji/rozpakowaniu. Potwierdź, że opcja geokodowania online jest domyślnie wyłączona.
2. Przeanalizuj folder zawierający zdjęcia z GPS i pustym cache. Oczekiwane: brak zapytań do Nominatim i Overpass; raport wskazuje brak lokalnie zapisanego adresu.
3. Przeanalizuj folder z lokalnym cache. Oczekiwane: cache jest używany bez zapytań sieciowych.
4. Włącz geokodowanie online. Oczekiwane: przed analizą pojawia się komunikat o wysyłaniu współrzędnych GPS i prośba o potwierdzenie.
5. Odrzuć potwierdzenie. Oczekiwane: opcja pozostaje wyłączona, analiza działa offline.
6. Zaakceptuj potwierdzenie. Oczekiwane: Nominatim i — gdy potrzebne — Overpass działają jak w dotychczasowym przepływie.
7. Sprawdź zatrzymanie, wznowienie, raport CSV/XLSX, podgląd nazw i cofanie zmiany nazw w obu trybach.

## Testy prywatności / sieci

- Uruchomić test offline z monitorowaniem połączeń procesu; potwierdzić brak DNS/HTTP(S) do Nominatim i Overpass.
- Potwierdzić, że żadne inne zapytanie nie przekazuje lokalizacji.
- Zweryfikować komunikat zgody i dokument PRIVACY.md z perspektywy użytkownika.

## Testy wydania

- Uruchomić kompilację składniową Python dla pliku źródłowego.
- Zbudować EXE na Windows z tego dokładnego commita.
- Sprawdzić metadane produktu i wersji oraz sumę SHA-256 artefaktu.
- Wykonać ręczne testy GUI na Windows 10/11.

## Status

Wszystkie powyższe testy pozostają do wykonania. Samo przygotowanie kodu nie oznacza zaliczenia testów.
