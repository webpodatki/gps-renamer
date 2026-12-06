# GPS Renamer 10.0.1 — poprawka geokodowania

- Zachowuje co najmniej 1,1 s odstępu między uruchomieniami zapytań do Nominatim w tym samym oknie aplikacji.
- Wstrzymuje geokodowanie po odmowie HTTP, odpowiedzi z Retry-After lub trzech kolejnych błędach usługi. Przy odmowie nie przekazuje kolejki nierozpoznanych lokalizacji do innej usługi.
- Kontynuuje lokalny odczyt cache i zapisuje dotychczasowe adresy oraz statusy w raporcie.

Testy regresji używają symulowanych odpowiedzi usług. Ten commit przygotowuje źródła poprawki i nie tworzy publicznego wydania.
