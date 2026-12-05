# Przygotowanie GPS Renamer do podpisywania SignPath Foundation

## Cel

Przygotować bezpieczny, możliwy do zweryfikowania proces budowania i podpisywania wydań Windows GPS Renamer. Podpisywanie ma dotyczyć wyłącznie plików zbudowanych z kodu źródłowego tego repozytorium. Nie zmieniamy logiki aplikacji.

## Stan repozytorium sprawdzony 2026-12-05

- Repozytorium: https://github.com/webpodatki/gps-renamer
- Gałąź główna: `main`
- Źródło GPS Renamer v9.3.6 znajduje się w `releases/v9.3.6/GPS_Renamer_v9_3_6.py`.
- Wydanie v9.3.6 jest opublikowane w GitHub Releases.
- Istniejący workflow `.github/workflows/tests.yml` wykonuje testy i kompilację składniową starszego źródła v8.2.4. Nie buduje EXE v9.3.6.
- W repozytorium nie znaleziono pliku `LICENSE`.
- README opisuje aplikację i informuje, że obecny EXE nie jest podpisany.

## Warunki blokujące złożenie kompletnego wniosku

1. **Licencja open source** — SignPath Foundation wymaga licencji zatwierdzonej przez OSI, bez komercyjnego dual-licensing oraz bez zamkniętych/proprietary komponentów. Właściciel projektu musi sam wybrać licencję i zatwierdzić jej treść. Nie wolno automatycznie przypisać licencji do projektu.
2. **Budowanie z repozytorium** — należy przygotować workflow GitHub Actions na Windows, który buduje EXE v9.3.6 (lub kolejne wydanie) bezpośrednio z wersjonowanego źródła. Nie należy wysyłać do podpisu pliku EXE zbudowanego poza tym procesem.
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

## Decyzje wymagane od właściciela

- Wybór i zatwierdzenie licencji OSI.
- Potwierdzenie składu zespołu i przypisania ról Authors, Reviewers, Approvers (w projekcie jednoosobowym role mogą być pełnione przez tę samą osobę, jeśli SignPath to zaakceptuje).
- Zatwierdzenie treści polityki podpisywania i prywatności.
- Złożenie wniosku do SignPath Foundation i oczekiwanie na akceptację.

## Status

To jest dokument przygotowawczy. Nie wysłano wniosku do SignPath, nie utworzono projektu SignPath, nie skonfigurowano sekretów ani nie uruchomiono podpisywania. Nie zmieniono kodu aplikacji, gałęzi `main`, wydania v9.3.6 ani żadnych ustawień Cloudflare.
