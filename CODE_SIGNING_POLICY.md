# Polityka podpisywania kodu — GPS Renamer

**Status: dokument przygotowawczy. Podpisywanie nie jest obecnie aktywne.**

## Cel i zakres

Polityka opisuje planowany sposób podpisywania wydań Windows aplikacji GPS Renamer. Podpisywane mają być wyłącznie pliki wykonywalne zbudowane z wersjonowanego kodu źródłowego repozytorium `webpodatki/gps-renamer`, w kontrolowanym procesie budowania.

Nie wolno podpisywać plików dostarczonych ręcznie ani binariów, których pochodzenia nie można powiązać z zatwierdzonym kodem i przebiegiem budowania.

## Stan obecny

- Publiczne repozytorium: https://github.com/webpodatki/gps-renamer
- Aktualnie zachowane źródło aplikacji: `releases/v9.3.6/GPS_Renamer_v9_3_6.py`.
- Wydanie v9.3.6 jest dostępne w GitHub Releases i obecnie jest niepodpisane.
- Instrukcja budowania v9.3.6 znajduje się w `docs/BUILD_GPS_Renamer_v9.3.6.md`.
- Obecny workflow testowy nie buduje EXE v9.3.6. Przed uruchomieniem podpisywania należy przygotować i zweryfikować kontrolowany workflow Windows, który buduje ten plik z repozytorium.
- Nie utworzono jeszcze projektu GPS Renamer w SignPath, nie skonfigurowano integracji, sekretów ani polityki podpisywania po stronie SignPath. Nie wysłano wniosku do SignPath Foundation.

## Zasady planowanego procesu

1. Źródłem prawdy jest kod w publicznym repozytorium i wskazany, niezmienny commit.
2. Plik do podpisu musi powstać w kontrolowanym procesie CI z tego kodu. Nie przyjmujemy lokalnych, ręcznie dostarczonych EXE.
3. Dla każdego wydania zachowujemy identyfikator commita, log budowania oraz sumy SHA-256 artefaktu przed podpisaniem i po podpisaniu.
4. Podpisywanie jest ograniczone do zatwierdzonych wydań aplikacji Windows.
5. Każde żądanie podpisania wymaga ręcznej akceptacji przed wykonaniem. Automatyczne, bezwarunkowe podpisywanie każdego commita nie jest planowane.
6. Nie przechowujemy klucza prywatnego certyfikatu w repozytorium ani w sekretach GitHub. Klucz certyfikatu pozostaje po stronie dostawcy usługi podpisywania.
7. Podpis nie jest obietnicą natychmiastowego usunięcia ostrzeżeń Microsoft SmartScreen.

## Role i odpowiedzialność

Projekt jest utrzymywany jednoosobowo przez konto GitHub **[webpodatki](https://github.com/webpodatki)**, będące właścicielem repozytorium. Planowany podział ról przypisuje wszystkie trzy odpowiedzialności temu samemu maintainerowi:

- **Authors — [webpodatki](https://github.com/webpodatki):** może wprowadzać zmiany w repozytorium bez dodatkowej recenzji.
- **Reviewers — [webpodatki](https://github.com/webpodatki):** sprawdza każdą propozycję zmiany od osoby spoza grona committerów przed scaleniem. Analiza AI może być materiałem pomocniczym, ale AI nie jest formalnym członkiem zespołu ani osobą zatwierdzającą w SignPath.
- **Approvers — [webpodatki](https://github.com/webpodatki):** ręcznie zatwierdza każde żądanie podpisania; bez takiej decyzji wydanie nie może zostać podpisane.

To jednoosobowe przypisanie ról jest deklaracją organizacyjną projektu. Musi zostać skonfigurowane w SignPath po przyjęciu projektu; obecnie role nie są tam aktywne. Właściciel deklaruje stosowanie MFA w GitHub; MFA w SignPath będzie można włączyć dopiero po utworzeniu konta i przyznaniu dostępu.

## Prywatność

Polityka prywatności: [PRIVACY.md](PRIVACY.md). Opisuje ona wysyłanie współrzędnych GPS do Nominatim i Overpass. Wskazuje również ograniczenie v9.3.6: brak osobnego przełącznika wyłączającego wyszukiwanie online. Ten warunek wymaga rozwiązania przed uznaniem projektu za gotowy do podpisywania w SignPath Foundation.

## Informacja o usłudze

Po przyjęciu projektu i uruchomieniu podpisywania obowiązkowa informacja na stronie projektu i przy wydaniach będzie brzmiała:

> Free code signing provided by SignPath.io, certificate by SignPath Foundation

**Status na dziś:** jest to zapowiedziane oznaczenie przyszłej usługi. Nie oznacza, że v9.3.6 lub inne obecne pliki są podpisane przez SignPath. Oznaczenie będzie przedstawiane jako aktywna informacja o usłudze dopiero po akceptacji projektu i uruchomieniu podpisywania.

## Warunki uruchomienia

Przed pierwszym podpisaniem należy:
- przygotować i sprawdzić workflow Windows budujący EXE v9.3.6 z repozytorium;
- zakończyć wymagane sprawdzenia praw autorskich i licencji zależności oraz zasobów;
- złożyć wniosek i uzyskać akceptację SignPath Foundation;
- utworzyć projekt i skonfigurować integrację zgodnie z wymaganiami SignPath;
- skonfigurować role, MFA, ograniczenia procesu oraz ręczną akceptację;
- opublikować politykę podpisywania i politykę prywatności;
- wykonać próbę procesu i zweryfikować podpis oraz pochodzenie artefaktu.

## Zmiany polityki

Każda zmiana procesu podpisywania, zakresu artefaktów lub ról powinna być odnotowana w historii repozytorium. Zmiana tej polityki sama w sobie nie aktywuje podpisywania.
