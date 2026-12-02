# Architektura

*[English](architecture.md) | Polski*

## Założenia

- **Zwykła komenda terminalowa:** wypisuje wynik i kończy działanie. Nie ma TUI, GUI, serwera, bazy danych, demona, usług systemd, pliku konfiguracyjnego ani pamięci podręcznej.
- **Źródła danych:** główne dane pochodzą z lokalnego Portage. ebuilds.info tylko je uzupełnia i nigdy nie nadpisuje.
- **Prosty kod:** skryptowy, bez zbędnych warstw abstrakcji.
- **Języki:** komunikaty programu są po angielsku albo, przy polskiej lokalizacji, po polsku (`messages.py`); dokumentacja jest po angielsku i po polsku (pliki `*.pl.md`).

## Struktura

```text
eb/
  __init__.py     wersja programu
  __main__.py     python -m eb
  messages.py     polskie tłumaczenie komunikatów i wybór języka z lokalizacji
  cli.py          argumenty, rozwiązanie nazwy, złożenie tabeli, statusy, wydruk,
                  sekcje masek, licencji, flag USE i zależności
  api.py          klient ebuilds.info (httpx)
  local.py        odczyt z Portage: repozytoria, ebuildy, wersje zainstalowane,
                  porządek wersji, status KEYWORDS, flagi USE z opisami, zależności,
                  werdykt Portage o widoczności wersji, licencje
tests/
  test_eb.py      testy unittest: statusy, sortowanie, podsumowanie, wydruk,
                  flagi USE, zależności, maski, licencje, argumenty
pyproject.toml    metadane pakietu i komenda eb = "eb.cli:main"
README.md         po angielsku; README.pl.md po polsku
docs/             dokumentacja po angielsku (*.md) i po polsku (*.pl.md)
```

Zależności między modułami:

```text
cli.py  -->  local.py  -->  portage (moduł systemowy)
   |            ^
   v            |
api.py  --------+          (wspólny typ ebuilda)
   |
   v
httpx
```

- **`local.py`** nie korzysta z sieci.
- **`api.py`** nie korzysta z Portage, poza wspólnym typem danych.
- **`httpx`** jest importowany dopiero przy pierwszym zapytaniu, więc `--offline` i `--list-repos` go nie ładują.

## Model danych

**Ebuild**, zarówno z lokalnego drzewa, z bazy zainstalowanych pakietów, jak i z ebuilds.info:

| Pole | Opis |
|---|---|
| wersja | z rewizją, np. `2.96.0-r1` |
| slot | bez subslotu |
| `KEYWORDS` | pusty napis, gdy brak |
| repozytorium | nazwa repozytorium albo overlaya |
| `PROPERTIES` | tylko z Portage; z API zawsze puste |

**Wiersz tabeli** to ebuild razem ze:

- **statusem** dla architektury,
- **źródłem:** lokalne drzewo, zainstalowana wersja bez ebuilda albo ebuilds.info,
- **wartością kolumny `INFO`.**

**Flaga USE** (tylko z `-u`): nazwa, czy włączona, czy wymuszona albo zamaskowana przez profil, jej stan w zainstalowanej wersji tego slotu (albo brak), opis i grupa `USE_EXPAND` (pusta dla zwykłej flagi). **Raport USE** to ebuild, którego dotyczą, znacznik „tylko zainstalowany, bez ebuilda” i lista flag.

**Zależność** (tylko z `-d`): atom z rozwiniętymi warunkami USE, litery zmiennych, z których pochodzi (`B`, `D`, `R`, `P`, `I` dla `BDEPEND`... `IDEPEND`; wydruk skleja je w `build`, `run`, `install`), zainstalowane wersje spełniające atom, wszystkie zainstalowane wersje tego pakietu, czy to bloker i numer grupy `||` (albo brak). **Raport zależności** to ebuild, ten sam znacznik i lista zależności (albo brak listy, gdy zapisu nie da się sparsować).

**Widoczność** (tylko z `-m`): ebuild, czy Portage go widzi, lista powodów (rodzaj, tekst, plik maski), keywordy przyjęte w `package.accept_keywords` i czy jest odmaskowany. **Raport masek** to architektura, `ACCEPT_KEYWORDS` i lista widoczności dla każdego ebuilda z drzewa.

**Licencja** (tylko z `-l`): ebuild, `LICENSE` zredukowane do flag USE, licencje nieprzyjęte i licencje przyjęte przez `package.license`. **Raport licencji** to `ACCEPT_LICENSE`, lista dla każdego ebuilda i lista wszystkich nazwanych licencji z grupami i ścieżką pliku.

**Cel** (`Target` w `local.py`) to wspólny punkt wyjścia obu raportów: wybrany ebuild, baza, z której pochodzi (drzewo albo zainstalowane pakiety), i flagi USE obowiązujące dla niego.

## Przebieg `eb PAKIET`

1. **Język:** z `LANGUAGE`, `LC_ALL`, `LC_MESSAGES` albo `LANG`; każdy komunikat przechodzi przez `messages.t()`, które dla angielskiego zwraca tekst bez zmian.
2. **Argumenty:** wymagany jest pakiet albo `--list-repos`. `--all-repos` z `--offline` to błąd.
3. **Moduł `portage`:** jeśli go nie ma, błąd.
4. **Zapis pakietu:** musi być nazwą albo atomem `kategoria/nazwa`.
5. **Architektura:** `ARCH` z Portage albo `--arch`, sprawdzone z `profiles/arch.list`.
6. **Nazwa na atom:** najpierw lokalnie (`cp_list()` dla każdej kategorii z drzewa oraz `cp_all()` z zainstalowanych pakietów). Pełny atom spoza drzewa przechodzi dalej, jeśli sieć jest dozwolona. Sama nazwa z `--all-repos` jest szukana przez `/search`. Kilka dopasowań daje lista i kod `2`.
7. **Zainstalowane wersje:** z `vartree`.
8. **Dostępne ebuildy:** z `porttree`, osobno z każdego repozytorium, każdy ze statusem.
9. **Zainstalowane wersje bez ebuilda** w swoim repozytorium stają się wierszami `installed (no longer in tree)`.
10. **ebuilds.info** (bez `--offline`): wersje, których nie ma lokalnie, jako `not synced` albo `not configured`. Szczegóły w [data-sources.pl.md](data-sources.pl.md).
11. **Brak jakichkolwiek wierszy** to błąd.
12. **Sortowanie:** live, wersja malejąco, źródło lokalne przed ebuilds.info, repozytorium.
13. **Wydruk:** nagłówek, tabela, podsumowanie: `Installed`, opcjonalnie `Newer upstream`, potem `Latest stable`, `Latest testing`, `Status` i `Update`, przy kilku slotach osobno dla każdego slotu.
14. **Flagi USE** (tylko z `-u`): ebuild wybrany jak przez `emerge`, jego `IUSE` ocenione przez kopię konfiguracji Portage, porównane z zainstalowaną wersją tego slotu i opisane z `metadata.xml` oraz `profiles/`. Szczegóły w [usage.pl.md](usage.pl.md#flagi-use) i [data-sources.pl.md](data-sources.pl.md#flagi-use--u-i-zależności--d).
15. **Zależności** (tylko z `-d`): zapisy `*DEPEND` tego samego ebuilda zredukowane przez `use_reduce` do obowiązujących flag, każdy atom sprawdzony w `vartree`. Szczegóły w [usage.pl.md](usage.pl.md#zależności).
16. **Maski i keywordy** (tylko z `-m`, wypisywane przed `-u` i `-d`): werdykt Portage dla każdego ebuilda z drzewa, z komentarzem maski i wpisami użytkownika, które go odblokowały. Szczegóły w [usage.pl.md](usage.pl.md#maski-i-keywordy).
17. **Licencje** (tylko z `-l`, po `-m`): `LICENSE` każdego ebuilda pod jego flagami USE, ocena `ACCEPT_LICENSE` i `package.license`, a potem grupy i plik każdej licencji. Szczegóły w [usage.pl.md](usage.pl.md#licencje).

## Testy

Testy w `tests/` nie czytają drzewa Portage ani `/var/db/pkg` i nie używają sieci. Funkcje z `local.py`, które sięgają do Portage, są podmieniane na fałszywe dane. Potrzebne są tylko moduły `portage.versions` (porównywanie wersji) i `portage.dep` (atomy), więc testy działają na każdym Gentoo:

```bash
python -m unittest        # albo: python -m pytest, jeśli jest zainstalowany
```

## Decyzje projektowe

Poniższe punkty doprecyzowują specyfikację albo z niej wynikają. Każdy ma uzasadnienie.

1. **Dostępne wersje przez `cp_list()`, a nie przez `match()`.**
   `porttree.match(cp)` zwraca tylko wersje widoczne przy bieżących `ACCEPT_KEYWORDS` i maskach. Dla `dev-util/github-cli` zwrócił samo `2.96.0`, choć w drzewie są też `2.98.0`, `2.100.0` i `9999`. `cp_list(cp)` zwraca wszystkie ebuildy. Tę samą wersję z dwóch repozytoriów zwraca dwa razy, a każdy wpis ma własny atrybut `repo`, więc każde repozytorium dostaje osobny wiersz.

2. **Nazwa na atom przez `cp_all()` i dokładne porównanie nazwy, a nie przez `portage.dep_expand`.**
   `dep_expand("1password")` po cichu zwraca `gui-apps/1password`, choć w drzewie jest też `acct-group/1password`. Własne porównanie pozwala wypisać wszystkie dopasowania. Przeszukiwane są także zainstalowane pakiety (`vartree.cp_all()`), żeby pakiet usunięty ze wszystkich repozytoriów dało się znaleźć po nazwie.

3. **Domyślne zapytanie do API zawsze z `overlay=gentoo`.**
   Bez parametru `overlay` API wybiera overlay samo. Gdy pakietu nie ma w `gentoo`, zwraca dowolny overlay, który go ma. Ciche porównanie lokalnego `gentoo` z cudzym overlayem dałoby fałszywe `not synced`.

4. **Pomijanie ebuildów `historic` z API.**
   To wersje usunięte już z repozytorium. Nie da się ich zainstalować, a w tabeli udawałyby wersje „not synced”.

5. **`not synced` tylko dla wersji nie starszych niż najstarsza lokalna wersja z tego repozytorium.**
   Indeks bywa opóźniony względem lokalnego syncu. Wersja, której lokalnie brak, ale jest starsza od wszystkiego, co lokalnie zostało, to prawie na pewno wersja już usunięta, a nie brakująca. Nowa wersja ze starszej gałęzi (np. poprawka 3.0.x obok 3.5.x) jest nadal wyżej niż najstarsza lokalna, więc zostaje pokazana. Gdy lokalnie nie ma żadnej wersji z tego repozytorium, pokazywane są wszystkie.

6. **Z `--all-repos` `not synced` także dla innych skonfigurowanych overlayów.**
   Specyfikacja mówi o `not synced` dla `gentoo` w trybie domyślnym i o `not configured` dla `--all-repos`. Skoro `--all-repos` i tak pobiera dane dla wszystkich overlayów z pakietem, overlaye skonfigurowane lokalnie (np. `guru`) są oceniane tak samo jak `gentoo`.

7. **Kanał testing proponuje także nowszą wersję stable.**
   Zob. [statuses.pl.md](statuses.pl.md#szczegóły).

8. **Status `unsupported` dla zainstalowanej wersji ma własny wariant podsumowania.**
   Specyfikacja nie przewiduje tej sytuacji, a zdarza się przy odblokowaniu przez `**`.

9. **Status zainstalowanej wersji z aktualnych `KEYWORDS` w drzewie.**
   Stabilizacja zmienia `KEYWORDS` po instalacji, a zapis w `/var/db/pkg` pozostaje stary.

10. **Porównania bez subslotu.**
    `0/3` i `0/4` to ten sam slot dla aktualizacji.

11. **Live rozpoznawane także po `x.y.9999`.**
    Gentoo nadaje ebuildom live gałęzi numery takie jak `3.15.9999` (`dev-lang/python`) czy `3.0.9999` (`dev-libs/openssl`).

12. **Błędy argumentów kończą się kodem `1`.**
    `argparse` użyłby `2`, zarezerwowanego dla niejednoznacznej nazwy.

13. **Lista niejednoznacznych nazw na stderr.**
    To nie jest wynik, a skrypt czytający stdout nie powinien jej przetwarzać.

14. **`--all-repos` razem z `--offline` to błąd**, a nie cicha rezygnacja z jednej opcji.

15. **`--arch` sprawdzane z `profiles/arch.list`.**
    Literówka (`amd46`) dałaby inaczej same `unsupported` bez żadnej wskazówki. Gdy pliku nie da się odczytać, wartość jest przyjmowana bez sprawdzania.

16. **Wyszukiwanie w ebuilds.info najwyżej 4 stronami po 250 wyników.**
    `/search` jest pełnotekstowe (dla `github-cli` 92 wyniki), a limit API to 60 zapytań na minutę.

17. **Po pierwszym błędzie API koniec zapytań.**
    Jedno ostrzeżenie zamiast serii timeoutów po 10 sekund każdy.

18. **Flagi USE tylko na życzenie (`-u`) i tylko dla jednego ebuilda.**
    Policzenie stanu flag wymaga skopiowania konfiguracji Portage i `setcpv()`, co dla samego wydruku wersji byłoby zbędnym kosztem. Pokazywany jest ebuild, który `emerge` wybrałby teraz, bo to jego flagi mają znaczenie przy następnej instalacji; tabela wersji jest obok, więc widać, o którą wersję chodzi.

19. **`-s` jest przełącznikiem bez wartości.**
    Jako `-s PAKIET` zjadało literę po sobie w zbitce takiej jak `-usd` (`-s d`, czyli pakiet „d”), więc `-usd` działało inaczej niż `-dus`. Pakiet jest zawsze pozycyjny, a `-s` nic nie robi i istnieje tylko po to, żeby stare `eb -s PAKIET` nadal działało.

20. **Kolory flag jak w `emerge`: czerwona włączona, niebieska wyłączona.**
    Użytkownik Gentoo zna ten zapis z `emerge -pv`. Niebieski jest jasny (`94`), bo zwykły `34` bywa nieczytelny na ciemnym tle. Grupy `USE_EXPAND_HIDDEN` są pomijane z tego samego powodu co w `emerge`: to flagi wymuszone przez profil, które tylko zaciemniają listę.

21. **Zależności tylko dla obowiązujących flag USE, bez rekurencji.**
    Pełny zapis z warunkami `flaga? ( ... )` jest nieczytelny i w większości nie dotyczy tego systemu, a rozwiązywanie zależności rekurencyjnie to praca `emerge`. `eb` pokazuje jeden poziom: co ten ebuild wymaga i czy to jest zainstalowane. Jeden atom w kilku zmiennych `*DEPEND` daje jeden wiersz, bo lista `DEPEND` i `RDEPEND` w typowym pakiecie prawie się pokrywa. Pięć zmiennych jest sklejonych w trzy słowa (`build`, `run`, `install`): pierwsza wersja z literami `BDRPI` w stałych pozycjach i legendą wyglądała jak rozjechana kolumna i wymagała objaśnienia, a różnica między `BDEPEND` a `DEPEND` ma znaczenie tylko przy cross-kompilacji.

22. **`-m` pyta Portage o werdykt zamiast liczyć go samodzielnie.**
    Reguły widoczności (profil, `ACCEPT_KEYWORDS`, `package.accept_keywords` z `**` i `~*`, `package.mask` z profilu, repozytorium i użytkownika, `package.unmask`, licencje, EAPI) są złożone i zmieniają się z wersjami Portage. `_getmaskingstatus` to ta sama funkcja, z której korzysta `emerge`, więc `eb` nigdy nie powie czego innego niż `emerge`. Kolumna `STATUS` w tabeli wersji pozostaje czystą oceną `KEYWORDS`, także dla `--arch`; `-m` opisuje ten system.

23. **`-l` to osobna sekcja, choć `-m` też zgłasza nieprzyjętą licencję.**
    `-m` odpowiada na pytanie „czemu tej wersji nie widać” i o licencji mówi tylko wtedy, gdy ta blokuje. `-l` odpowiada na „na jakich warunkach jest ten program”: pokazuje licencje także wersji przyjętych, grupy i gdzie przeczytać tekst. Druga tabela wymienia każdą licencję raz, bo w pakiecie z dwudziestoma wersjami te same nazwy powtarzałyby się w każdym wierszu.

24. **Tłumaczenie własnym słownikiem, nie gettextem.**
    Kilkadziesiąt komunikatów i jeden dodatkowy język nie uzasadniają plików `.po`/`.mo` i kroku kompilacji przy instalacji. Angielski tekst jest kluczem, więc brak tłumaczenia oznacza tekst angielski, nigdy pusty. Własne słowa `argparse` („usage:”, „options:”, „show this help message and exit”) przechodzą przez ten sam słownik przez podmianę `argparse._`. Statusy i wartości wewnętrzne (`stable`, `installed`, `tree`) pozostają angielskie w kodzie i testach; tłumaczony jest dopiero wydruk.

## Czego `eb` celowo nie robi

- **Nie ma statusu `masked` w tabeli wersji:** `STATUS` ocenia same `KEYWORDS`. Maski i to, co Portage naprawdę widzi, pokazuje dopiero `-m`, a licencje `-l`.
- **Nie uwzględnia `ACCEPT_KEYWORDS`** przy statusie ebuilda.
- **Nie pokazuje historii wersji.** Flagi USE (`-u`) i zależności (`-d`) pokazuje tylko dla ebuilda, który `emerge` wybrałby teraz, bez wyjaśniania, skąd pochodzi stan każdej flagi (`make.conf`, `package.use`, profil), i bez rekurencyjnego rozwiązywania zależności.
- **Nie przechowuje odpowiedzi API** między uruchomieniami.
- **Nie instaluje ani nie aktualizuje pakietów** i nie uruchamia `emerge`.
- **Nie obsługuje operatorów wersji** w zapisie pakietu (`>=`, `=`).
