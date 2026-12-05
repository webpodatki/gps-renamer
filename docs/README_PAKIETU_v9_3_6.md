# GPS Renamer — pakiet źródłowy dla GitHub

Pakiet zawiera cztery zachowane wersje źródłowe programu:
- v9.0.0
- v9.1.0
- v9.2.0
- v9.3.6 (ostatnia wersja, przetestowana przez użytkownika)

## Zawartość
- `releases/` — oddzielne katalogi wersji; plików historycznych nie nadpisywać.
- `docs/` — dokumentacja pakietu, historia i instrukcja pracy z repozytorium.
- `MANIFEST.json` — rozmiary, sumy SHA-256 i wynik kontroli składni.

## Zasady
1. Zachować każdą wersję dokładnie w postaci źródłowej.
2. Nie scalać wersji w jeden plik i nie usuwać starszych wydań.
3. Nie poprawiać kodu przy samym dodawaniu do repozytorium.
4. Najnowsza wersja robocza to v9.3.6.
5. Pakiet nie zawiera EXE ani danych użytkownika/zdjęć.
6. Brak testu GUI w Windows po stronie przygotowania tego archiwum; v9.3.6 został uruchomiony i sprawdzony przez użytkownika.
7. Projekt GPS Renamer jest niezależny od kalkulatora podatkowego i Cloudflare.

## Struktura
```text
GPS_Renamer/
  releases/
    v9.0.0/
    v9.1.0/
    v9.2.0/
    v9.3.6/
  docs/
  MANIFEST.json
  README.md
  PROMPT_DLA_AI_GITHUB.md
```

## Ważne
AI GitHub ma przygotować osobną gałąź i Pull Request. Nie wolno scalać PR bez wyraźnej zgody właściciela repozytorium.
