# GPS Renamer v8.2.3 - wersja dla Windows

GPS Renamer v8.2.3 jest aplikacją Windows do analizy zdjęć JPG/JPEG na podstawie danych EXIF i współrzędnych GPS oraz przygotowywania proponowanych nazw plików.

## Pobieranie

Pobierz plik `GPS_Renamer_v8.2.3_Windows.zip` albo bezpośrednio `GPS_Renamer_v8.2.3.exe` z sekcji Releases tego repozytorium.

Szczegółowe instrukcje uruchomienia znajdują się w `INSTRUKCJA_URUCHOMIENIA.txt`.

## Pliki

- `GPS_Renamer_v8.2.3.exe` - jednoplikowy program dla Windows.
- `GPS_Renamer_v8.2.3_Windows.zip` - EXE z instrukcja po polsku.
- `INSTRUKCJA_URUCHOMIENIA.txt` - instrukcja dla użytkownika.
- `SHA256SUMS.txt` - sumy kontrolne pobieranych plików.

## Wymagania i ograniczenia

- Nie musisz instalować Pythona ani bibliotek dla pobranego EXE.
- Program nie jest podpisany cyfrowo.
- Windows SmartScreen może wyświetlić ostrzeżenie dla niepodpisanego programu.
- Pobieraj pliki wyłącznie z tego oficjalnego repozytorium dystrybucyjnego.
- Przed użyciem na własnym folderze zdjęć wykonaj kopię zdjęć.

## Kontrola SHA-256

```text
57bda39e25218b3f790983122c1b92297a21472eb81d8b77e87b70ee3553c63d  GPS_Renamer_v8.2.3.exe
3bacacc69120c3e512a94f43fe6eaca839a24bb44594bd717b40649b2d01b95e  GPS_Renamer_v8.2.3_Windows.zip
```

## Status testów

Właściciel programu potwierdził pełny test działania na Windows: samodzielnie skompilował i uruchomił aplikację, program odczytał dane GPS osadzone w plikach zdjęć, a następnie zmienił nazwy zgodnie z oczekiwanym scenariuszem. Test zakończył się zgodnie z oczekiwaniami; właściciel potwierdza, że program działa i jest w pełni funkcjonalny. Osobny test na czystym komputerze Windows bez Pythona nie został potwierdzony.
