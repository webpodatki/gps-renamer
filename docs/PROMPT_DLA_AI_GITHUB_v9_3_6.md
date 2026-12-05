# PROMPT DLA AI GITHUB — GPS Renamer v9.3.6

Pracujesz wyłącznie nad projektem **GPS Renamer** i pakietem przekazanym w ZIP.

## Cel
Dodaj do właściwego repozytorium GPS Renamer pełną strukturę archiwalnych wersji:
- v9.0.0
- v9.1.0
- v9.2.0
- v9.3.6 (najnowsza wersja)

Zachowaj wszystkie wersje jako niezależne pliki źródłowe w katalogach `releases/`. Dołącz README, historię wydań, instrukcje testowania, wymagania i manifest sum kontrolnych.

## Zasady bezwzględne
1. Najpierw rozpoznaj repozytorium GPS Renamer. Nie zakładaj, że jest nim repozytorium kalkulatora podatkowego.
2. **Nie otwieraj, nie modyfikuj i nie używaj repozytorium `webpodatki/kalkulator-silnik`.**
3. **Nie dotykaj Cloudflare, Workers, Pages, sekretów, tokenów ani żadnych wdrożeń.**
4. Nie uruchamiaj workflow wdrożeniowych i nie dodawaj konfiguracji wdrożenia.
5. Nie zmieniaj kodu żadnej z czterech wersji. Nie formatuj, nie refaktoryzuj i nie naprawiaj ich przy okazji.
6. Zachowaj sumy SHA-256 z `MANIFEST.json`. Po skopiowaniu zweryfikuj zgodność.
7. Jeśli repozytorium GPS Renamer nie jest jednoznacznie rozpoznawalne albo nie masz uprawnień, zatrzymaj się i poproś o wskazanie repozytorium. Nie zgaduj.
8. Nie umieszczaj zdjęć użytkownika, cache, raportów z jego zdjęć, dzienników zmian ani danych osobowych poza jawnym podpisem copyright.
9. Nie buduj EXE i nie publikuj binariów, chyba że właściciel wyda osobne polecenie.
10. Nie zmieniaj gałęzi `main` bezpośrednio.

## Procedura
1. Sprawdź aktualny stan repozytorium i gałąź bazową.
2. Utwórz nową gałąź, np. `archive/gps-renamer-9x-v9.3.6`.
3. Skopiuj zawartość pakietu do repozytorium, zachowując strukturę.
4. Sprawdź kompletność czterech wersji i sumy SHA-256.
5. Sprawdź, czy nie dodano żadnych plików spoza pakietu.
6. Przygotuj opis zmian i Pull Request do właściwej gałęzi docelowej.
7. W PR opisz, że jest to archiwizacja źródeł, bez zmian funkcjonalnych.
8. Zakończ po utworzeniu PR.

## Zakaz scalania
**Nie scalaj Pull Request. Nie wykonuj merge, squash, rebase do `main` ani publikacji.** Poczekaj na wyraźną zgodę właściciela projektu.

## Raport końcowy
Podaj:
- nazwę repozytorium i gałęzi,
- listę dodanych plików/wersji,
- wynik kontroli SHA-256,
- numer i link do PR,
- potwierdzenie, że `main` nie został zmieniony,
- potwierdzenie, że kalkulator podatkowy i Cloudflare nie były dotykane.
