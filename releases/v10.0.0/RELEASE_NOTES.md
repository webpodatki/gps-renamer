# GPS Renamer 10.0

- Korelacja adresów uwzględnia odległość i czas wykonania zdjęć.
- W podglądzie nazw przycisk **Serie adresów…** otwiera okno grupowej weryfikacji. Można wybrać jeden z maksymalnie trzech adresów, pominąć pojedyncze zdjęcia lub wpisać własny adres.
- Zatwierdzona korekta aktualizuje propozycje nazw i raport. GPS i adres źródłowy pozostają w audycie.
- Przy wyszukiwaniu od 15 m można ponowić przebieg z większym promieniem. Gdy brak adresu budynku, program może wyświetlić nazwę miejsca.
- Geokodowanie online jest domyślnie wyłączone. Wymaga zgody na przekazanie współrzędnych do Nominatim i Overpass.

## Uruchomienie wersji źródłowej na Windows

Z katalogu repozytorium, w środowisku Python 3.14:

```powershell
python -m pip install -r releases/v10.0.0/requirements_GPS_Renamer_v10_0_0.txt
python releases/v10.0.0/GPS_Renamer_v10_0_0.py
```

Okno weryfikacji serii korzysta z PySide6 Essentials. Instalacja pobiera bibliotekę z rejestru pakietów Pythona.
