# GPS Renamer v8.2.4 — raport testów i kompilacji

## Podstawa wersji

- Publiczny commit bazowy repozytorium: `ff537d1485491bd9dd2721e5fc7025f039655dcf`.
- Opublikowana baza v8.2.3: tag `v8.2.3`, commit dystrybucyjny `3e896feeb9e7aaa5c4f21c0092442bbdca1d5a44`.
- Źródło v8.2.3 z pakietu aktualizacyjnego SHA-256: `4cb6bfe44a76aaf4341673bccb86fcf45843cd70667762d7967ab18775201241`.
- Hash odpowiada plikowi v8.2.3 z poprzedniego pakietu źródłowego. Publiczne repozytorium przed aktualizacją nie zawierało źródeł Python.

## Zmiana

Zmiana dotyczy formatowania nazwy i wyświetlanego członu aparatu. Odczyt Make/Model z EXIF, GPS, geokodowanie, klasyfikacja adresu, podgląd, zatwierdzanie, kolizje, dziennik i cofanie nie zostały przebudowane. Techniczne ID aparatu pozostaje w raporcie i grupowaniu, ale nie jest używane jako człon nazwy.

## Testy automatyczne wykonane w tej sesji

- `py -3 -m py_compile GPS_Renamer_v8_2_4.py gps_renamer_naming.py tests\test_naming_format.py` — PASS.
- `py -3 -m unittest discover -s tests -v` — 11/11 PASS.
- Testy obejmują przykładowy format i polskie znaki, zachowanie pisowni OnePlus/iPhone, deduplikację Make/Model, placeholder braku danych, EXIF Make/Model, liczniki, odrębne aparaty/daty, kolizję istniejącego celu, brak GPS, niepewny adres oraz zmianę nazwy i cofnięcie na tymczasowym pliku testowym.
- Żadne oryginalne zdjęcia użytkownika nie były używane.

## Testy zgłoszone przez właściciela

Właściciel poinformował, że następna wersja była w pełni przetestowana. Wcześniej potwierdził test aplikacji w czystym Windows obejmujący odczyt danych GPS ze zdjęć oraz zmianę nazw zgodnie z oczekiwanym scenariuszem. To są wyniki zgłoszone przez właściciela, a nie testy funkcjonalne wykonane przez tę sesję.

## Kompilacja i uruchomienie wykonane w tej sesji

- System: Windows 11 64-bit, wersja `10.0.29708`.
- Python: `3.14.0`.
- PyInstaller: `6.22.3`.
- Pillow: `13.0.0`.
- openpyxl: `3.1.5`.
- EXE: `dist/GPS_Renamer_v8.2.4.exe`, 19 892 772 bajtów.
- SHA-256 EXE: `e43bf8ea49373c4cbc2b206a16d6f6b2376116a9be025f1374d6547ac12807ec`.
- ZIP: `dist/GPS_Renamer_v8.2.4_Windows.zip`, 19 645 136 bajtów.
- SHA-256 ZIP: `0cde71f16fa070cfec5d1580c5251f4419dbc202447cd6a6ce1da8b4e4d24859`.
- EXE uruchomiono na co najmniej 20 sekund; proces `GPS_Renamer_v8.2.4` pozostawał aktywny i odpowiadał (`Responding=True`).
- Konfiguracja PyInstaller używa trybu one-file/windowed oraz przekazanej ikony.
- EXE nie jest podpisane cyfrowo.

Automatyzacja tej sesji nie uzyskała uchwytu głównego okna GUI, dlatego nie deklaruje własnego pełnego testu GUI. Test funkcjonalny aplikacji, w tym rzeczywista praca z folderem zdjęć, został zgłoszony przez właściciela osobno.

## Artefakty dołączone do PR

- `dist/GPS_Renamer_v8.2.4.exe`
- `dist/GPS_Renamer_v8.2.4_Windows.zip`
- `INSTRUKCJA_URUCHOMIENIA.txt`
- `dist/SHA256SUMS.txt`

Wydanie GitHub i tag `v8.2.4` nie są tworzone przed weryfikacją i zgodą właściciela.
