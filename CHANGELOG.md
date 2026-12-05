# Historia zmian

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
