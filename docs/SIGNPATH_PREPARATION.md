# Przygotowanie GPS Renamer do podpisywania SignPath Foundation

## Decyzja właściciela: GPL-3.0

Właściciel projektu wybrał licencję **GNU General Public License v3.0 (GPL-3.0)**. W tej gałęzi dodano plik `LICENSE` z tekstem GPLv3 oraz wskazanie licencji w dokumentacji. Przed scaleniem należy jeszcze potwierdzić, że właściciel praw autorskich do całego kodu objętego licencją może udzielić tej licencji, a dołączone zależności i zasoby są z nią zgodne.

GPL-3.0 jest licencją copyleft: przy dalszym przekazywaniu programu lub jego wersji zmodyfikowanych odbiorcy muszą otrzymać prawa i źródła wymagane przez GPLv3. Licencja nie oznacza zakazu sprzedaży programu. Oficjalny tekst: https://www.gnu.org/licenses/gpl-3.0.html.

## Cel

Przygotować bezpieczny, możliwy do zweryfikowania proces budowania i podpisywania wydań Windows GPS Renamer. Podpisywanie ma dotyczyć wyłącznie plików zbudowanych z kodu źródłowego tego repozytorium. Nie zmieniamy logiki aplikacji.

## Stan repozytorium sprawdzony 2026-12-05

- Repozytorium: https://github.com/webpodatki/gps-renamer
- Gałąź główna: `main`
- Źródło GPS Renamer v9.3.6 znajduje się w `releases/v9.3.6/GPS_Renamer_v9_3_6.py`.
- Wydanie v9.3.6 jest opublikowane w GitHub Releases.
- Istniejący workflow `.github/workflows/tests.yml` wykonuje testy i kompilację składniową starszego źródła v8.2.4. Nie buduje EXE v9.3.6.
- W repozytorium nie było wcześniej pliku `LICENSE`; dodano go w tej gałęzi.
- README opisuje aplikację i informuje, że obecny EXE nie jest podpisany.

## Warunki przed złożeniem kompletnego wniosku

1. **Potwierdzenie praw i zgodności licencyjnej** — potwierdzić, że właściciel może udzielić GPL-3.0 do całego kodu i zasobów objętych licencją. Sprawdzić zależności, ikony, grafiki i inne dołączone materiały pod kątem zgodności.
2. **Budowanie z repozytorium** — przygotować workflow GitHub Actions na Windows, który buduje EXE v9.3.6 (lub kolejne wydanie) bezpośrednio z wersjonowanego źródła. Nie należy wysyłać do podpisu pliku EXE zbudowanego poza tym procesem.
3. **Konfiguracja SignPath** — po przyjęciu projektu trzeba utworzyć projekt i politykę podpisywania, skonfigurować GitHub jako zaufany system budowania oraz dodać wymagane identyfikatory i token jako sekrety repozytorium.
4. **Zasady odpowiedzialności** — należy wskazać osoby/role Authors, Reviewers i Approvers. Każde wydanie przeznaczone do podpisu wymaga ręcznej akceptacji zgodnie z zasadami SignPath.
5. **Polityka podpisywania** — README i strona wydań muszą zawierać sekcję Code signing policy, właściwą informację o usłudze SignPath Foundation oraz politykę prywatności.

## Zasady bezpieczeństwa wdrożenia

- Nie umieszczać klucza prywatnego certyfikatu w repozytorium ani w sekretach GitHub. Klucz certyfikatu SignPath jest przechowywany po stronie dostawcy.
- Nie podpisywać plików dostarczonych ręcznie ani binariów, których pochodzenia nie można potwierdzić.
- Ograniczyć podpisywanie do wydań/release branches i wymagać ręcznej akceptacji.
- Zachować sumy SHA-256 dla niepodpisanych i podpisanych artefaktów oraz raport budowania.
- Nie wyłączać Microsoft Defender ani SmartScreen i nie instruować użytkowników, aby obchodzili zabezpieczenia.
- Sam podpis nie gwarantuje natychmiastowego zniknięcia ostrzeżenia SmartScreen; reputacja pliku/wydawcy może budować się z czasem.

## Decyzje i działania

- [x] Właściciel wybrał GPL-3.0.
- [x] Dodano tekst licencji w pliku `LICENSE` w tej gałęzi.
- [ ] Potwierdzić prawa autorskie do całego kodu i zgodność zależności/zasobów.
- [ ] Potwierdzić skład zespołu i przypisanie ról Authors, Reviewers, Approvers.
- [ ] Zatwierdzić treść polityki podpisywania i prywatności.
- [ ] Złożyć wniosek do SignPath Foundation i oczekiwać na akceptację.

## Uzupełnienie po przeglądzie warunków SignPath Foundation

- [x] Dodano stronę [Code signing policy](../CODE_SIGNING_POLICY.md) z dokładnym wymaganym oznaczeniem usługi, statusem nieaktywnego podpisywania oraz przypisaniem Authors, Reviewers i Approvers do konta GitHub `webpodatki`.
- [x] Dodano [politykę prywatności](../PRIVACY.md), opisującą przesyłanie współrzędnych GPS do Nominatim i Overpass.
- [ ] **Blokada:** v9.3.6 nie ma osobnego przełącznika wyłączającego wyszukiwanie online ani ekranu instalatora prezentującego politykę. Wymagania SignPath Foundation dotyczące prywatności, prezentacji polityki i możliwości wyłączenia transferu nie są jeszcze spełnione. Nie należy składać wniosku jako kompletnego, dopóki ten punkt nie zostanie rozwiązany.
- [ ] Przygotować workflow Windows budujący v9.3.6 z repozytorium i potwierdzić weryfikowalne pochodzenie artefaktu.

## Status

To jest etap przygotowawczy. Nie wysłano wniosku do SignPath, nie utworzono projektu SignPath, nie skonfigurowano sekretów ani nie uruchomiono podpisywania. Nie zmieniono kodu aplikacji, gałęzi `main`, wydania v9.3.6 ani żadnych ustawień Cloudflare.
