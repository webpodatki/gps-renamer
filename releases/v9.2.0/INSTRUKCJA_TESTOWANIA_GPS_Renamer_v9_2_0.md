# GPS Renamer v9.2.0 — instrukcja testowania

1. Rozpakuj archiwum do osobnego katalogu.
2. Otwórz `GPS_Renamer_v9_2_0.py` w PyCharm.
3. Zainstaluj zależności:
   `pip install -r requirements_GPS_Renamer_v9_2_0.txt`
4. Uruchom program i wybierz kilka zdjęć JPG/JPEG z jednego folderu.
5. Sprawdź, czy po nowym wyborze komunikaty, liczniki, paski postępu i podsumowanie są wyczyszczone. Pliki wynikowe na dysku nie powinny być kasowane.
6. Sprawdź położenie komunikatu statusu pod nazwą programu i brak kolizji z przyciskiem wyboru zdjęć.
7. Otwórz podgląd zmiany nazw. Przycisk `ZATWIERDŹ I ZMIEŃ NAZWY` powinien być zielony.
8. Po pomyślnej zmianie nazw sprawdź kolejno przyciski `OTWÓRZ FOLDER ZDJĘĆ` i `OTWÓRZ RAPORT`.
9. Testy wykonuj na kopii zdjęć, nie na jedynych oryginałach.

## Zakres kontroli wykonanej przed przekazaniem
- Sprawdzenie składni Python: PASS.
- Kontrola obecności nowych handlerów i kontrolek: PASS.
- Test GUI Windows, rzeczywistej zmiany nazw i otwierania Excela: nie wykonano — wymagają uruchomienia w środowisku użytkownika.
