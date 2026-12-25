# Historia zmian

## 19.01 (25 grudnia 2026)

- Aktualizacja z programu: opis zmian, pobranie po zgodzie, sprawdzenie sumy kontrolnej i uruchomienie instalatora.
- Adresy w Polsce (PRG): data danych województw i odświeżanie. Raz w miesiącu program sprawdza, czy są nowsze.
- Usuwanie wpisów z „Ostatnich prac” i drobne poprawki.
- Pełny opis: [zmiany w wersji 19](releases/v19.01/docs/ZMIANY_19.md).

## 19.0 (24 grudnia 2026)

- Adresy i nazwy miejsc dla zdjęć z 43 krajów i terytoriów Europy, zapisywane na dysku.
- Planer: samochód, cross / gravel, własny skrót i prom.
- Przycisk Pomoc i klawisz F1 w każdym oknie.
- Pełny opis: [zmiany w wersji 19](releases/v19.01/docs/ZMIANY_19.md).

## Wersje 9.0–18.0

Opisy są przy [wydaniach na GitHubie](https://github.com/webpodatki/gps-renamer/releases) i w plikach `ZMIANY` w [`releases/v19.01/docs`](releases/v19.01/docs), a wydania 9.x w [osobnym dokumencie](docs/HISTORIA_WYDAN_9x.md).

## v8.2.4

- Proponowana nazwa ma format `Miejscowość - Ulica - NrBudynku - Aparat - RRRR-MM-DD - Nr-kolejny.ext`.
- Człon aparatu wykorzystuje producenta i model z EXIF `Make`/`Model`; techniczne ID `APARATxx` pozostaje tylko w raporcie i grupowaniu.
- Producent nie jest powielany, gdy występuje już na początku modelu; przy braku danych wyświetla się `Nieznany aparat`.
- Miejscowość i ulica zachowują polskie znaki oraz czytelny zapis wielkości liter.
- Data w nazwie nie zawiera godziny; licznik jest co najmniej trzycyfrowy i liczony osobno dla każdego prefiksu.
- Zachowane są oryginalne rozszerzenie, bezpieczna walidacja nazw, ochrona przed kolizjami, ręczna weryfikacja adresów, dziennik i cofanie.

## v8.2.3

- Właściciel potwierdził lokalną kompilację i testy Windows obejmujące odczyt danych GPS ze zdjęć oraz zmianę nazw zgodnie ze scenariuszem.
- Wersja v8.2.3 była oceniona przez właściciela jako działająca i w pełni funkcjonalna.
