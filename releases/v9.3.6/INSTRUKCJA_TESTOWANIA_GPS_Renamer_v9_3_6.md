# GPS Renamer v9.3.6 — test stopki

1. Rozpakuj ZIP do nowego katalogu.
2. Otwórz `GPS_Renamer_v9_3_6.py` w PyCharm.
3. Zainstaluj zależności z pliku `requirements_GPS_Renamer_v9_3_6.txt`.
4. Uruchom program.
5. Sprawdź dolną krawędź głównego okna: napis `Copyright AI & Rafał Kotyła` powinien być widoczny po prawej stronie, w osobnym pasku stopki.
6. Sprawdź, czy stopka nie nachodzi na podsumowanie ani panel komunikatów.

Zmiana względem v9.3.5:
- stopka jest przypięta do dolnej krawędzi głównego okna (`side="bottom"`),
- ma zarezerwowaną wysokość 24 px,
- tekst ma czcionkę Segoe UI 9 i ciemniejszy kolor dla lepszej czytelności.

Nie zmieniano logiki analizy, geokodowania, podglądu, zatwierdzania ani cofania zmiany nazw.
Nie wykonano testu GUI w Windows ani rzeczywistej operacji na zdjęciach.
