# Polityka prywatności — GPS Renamer

**Zakres dokumentu:** aplikacja Windows GPS Renamer, wersja źródłowa v9.3.6.  
**Status:** opis przygotowany na podstawie sprawdzonego kodu tej wersji; przed publikacją należy go porównać z każdym kolejnym wydaniem.

## Jak działa aplikacja

GPS Renamer analizuje lokalnie pliki zdjęć JPG/JPEG, odczytując wybrane metadane EXIF, w tym współrzędne GPS, datę oraz informacje o aparacie. Na tej podstawie przygotowuje propozycje nazw plików. Zmiana nazw następuje dopiero po zatwierdzeniu przez użytkownika.

## Dane wysyłane do usług zewnętrznych

Aby ustalić adres na podstawie lokalizacji zdjęcia, aplikacja korzysta z publicznych usług OpenStreetMap:

- **Nominatim** — aplikacja wysyła współrzędne szerokości i długości geograficznej w zapytaniu odwrotnego geokodowania.
- **Overpass API** — gdy potrzebne jest dodatkowe wyszukanie kandydatów adresowych, aplikacja wysyła zapytanie zawierające współrzędne oraz promień wyszukiwania. Kod v9.3.6 wskazuje dwa możliwe publiczne endpointy: `overpass-api.de` oraz `overpass.kumi.systems`.

Współrzędne GPS mogą ujawniać miejsce wykonania zdjęcia, a więc również lokalizację prywatną lub służbową. Użytkownik powinien uwzględnić to przed uruchomieniem wyszukiwania adresów.

W sprawdzonym kodzie funkcje geokodowania przekazują do tych usług współrzędne i parametry zapytania; nie przekazują pliku zdjęcia jako zawartości żądania geokodującego. Usługi zewnętrzne mogą przetwarzać dane połączenia zgodnie z własnymi zasadami i logami. GPS Renamer nie kontroluje ich praktyk przechowywania danych.

## Pozostałe przetwarzanie

- Odczyt metadanych i przygotowanie propozycji nazw odbywają się lokalnie na komputerze użytkownika.
- Program nie potrzebuje przesyłania zdjęcia do usługi geokodowania, aby wykonać opisane zapytania adresowe.
- Zmiana nazwy pliku jest wykonywana lokalnie po zatwierdzeniu przez użytkownika.
- Dokument ten opisuje jawnie rozpoznaną komunikację sieciową w kodzie v9.3.6. Nie jest gwarancją, że inne wersje, środowisko uruchomieniowe lub usługi systemowe nie wykonują dodatkowej komunikacji. Każde wydanie należy weryfikować oddzielnie.

## Usługi i dokumentacja zewnętrzna

Aplikacja korzysta z usług OpenStreetMap. Zasady prywatności i użytkowania tych usług należy sprawdzić u ich operatorów:

- Nominatim Usage Policy: https://operations.osmfoundation.org/policies/nominatim/
- Overpass API: https://wiki.openstreetmap.org/wiki/Overpass_API

## Zalecenia dla użytkownika

- Uruchamiaj wyszukiwanie adresów tylko wtedy, gdy akceptujesz przekazanie współrzędnych GPS do wskazanych usług.
- Jeśli nie chcesz wysyłać lokalizacji zdjęć do usług zewnętrznych, nie uruchamiaj funkcji wyszukiwania adresów dla tych zdjęć.
- Przed zmianą nazw sprawdź propozycje i wykonaj kopię zapasową zdjęć.

## Aktualizacje

Polityka dotyczy opisanego źródła v9.3.6. W przypadku dodania nowych usług sieciowych, zmiany endpointów lub zakresu przesyłanych danych dokument należy zaktualizować przed opublikowaniem nowej wersji.
