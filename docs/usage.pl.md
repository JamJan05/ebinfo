# Użycie

*[English](usage.md) | Polski*

## Składnia

```text
eb PAKIET [-u] [-d] [-m] [-l] [--arch ARCH] [--all-repos | --offline]
eb --list-repos
eb --version
eb --help
```

## Opcje

| Opcja | Znaczenie |
|---|---|
| `PAKIET` | pakiet do sprawdzenia: sama nazwa (`github-cli`) albo pełny atom (`dev-util/github-cli`) |
| `-s`, `--search` | nic nie robi; zostało, żeby starsze wywołanie `eb -s PAKIET` nadal działało. Nie przyjmuje wartości, więc można je łączyć z innymi literami w dowolnej kolejności: `-usd`, `-dus`, `-sud` |
| `-u`, `--use` | pod podsumowaniem pokazuje też flagi USE pakietu, zob. [Flagi USE](#flagi-use) |
| `-d`, `--deps` | pod podsumowaniem pokazuje też zależności pakietu, zob. [Zależności](#zależności) |
| `-m`, `--masks` | pod podsumowaniem pokazuje też, czemu każda wersja jest widoczna dla Portage albo nie, zob. [Maski i keywordy](#maski-i-keywordy) |
| `-l`, `--licenses` | pod podsumowaniem pokazuje też licencje każdej wersji i czy są zaakceptowane, zob. [Licencje](#licencje) |
| `--arch ARCH` | architektura, dla której oceniane są `KEYWORDS`; domyślnie `ARCH` z Portage (`portage.settings["ARCH"]`) |
| `--all-repos` | pokazuje także wersje z overlayów znanych ebuilds.info, których nie masz skonfigurowanych |
| `--offline` | nie używa sieci; tylko lokalne drzewo Portage |
| `--list-repos` | wypisuje repozytoria skonfigurowane w Portage (nazwa i ścieżka) |
| `-V`, `--version` | wypisuje wersję programu |
| `-h`, `--help` | wypisuje pomoc |

Zasady łączenia opcji:

- **`PAKIET` albo `--list-repos`:** jedno z nich jest wymagane, oba naraz są błędem. `--list-repos` z `-u`, `-d`, `-m` albo `-l` też jest błędem.
- **`--all-repos` z `--offline`:** to błąd, bo `--all-repos` potrzebuje ebuilds.info.
- **`--arch`:** przyjmuje nazwy z `profiles/arch.list` repozytorium `gentoo`, np. `amd64`, `arm64`, `riscv`. Nieznana nazwa kończy się błędem.

## Jak podać pakiet

**Pełny atom** `kategoria/nazwa` jest zawsze jednoznaczny i najlepiej sprawdza się w skryptach.

**Sama nazwa** jest wyszukiwana we wszystkich skonfigurowanych repozytoriach i wśród zainstalowanych pakietów. Dzięki temu znajdziesz też pakiet, który zniknął ze wszystkich repozytoriów, ale nadal jest zainstalowany. Nazwa musi pasować dokładnie, z rozróżnieniem wielkości liter, bez dopasowania fragmentu:

- **jeden pakiet:** `eb` pokazuje go,
- **kilka pakietów:** `eb` wypisuje ich listę i kończy z kodem `2` (przykład niżej),
- **brak pakietu:** błąd. Z `--all-repos` `eb` szuka jeszcze tej nazwy w ebuilds.info.

**Pełny atom, którego nie ma w lokalnym drzewie:** bez `--offline` `eb` pyta ebuilds.info o ten pakiet w `gentoo`, a z `--all-repos` we wszystkich overlayach. Dzięki temu widać pakiety dodane po ostatnim syncu.

`eb` zawsze pokazuje wszystkie wersje pakietu. Wersja albo operator w zapisie (`=dev-util/github-cli-2.96.0`, `>=...`) nie są obsługiwane.

## Format wyniku

Wynik ma zawsze ten sam układ:

```text
$ eb github-cli

dev-util/github-cli (amd64)                  <- atom i architektura (z Portage albo z --arch)

  VERSION  SLOT  STATUS   REPOSITORY  INFO   <- tabela wszystkich ebuildów
  9999     0     live     gentoo
  2.100.0  0     testing  gentoo
  2.98.0   0     testing  gentoo
* 2.96.0   0     stable   gentoo      installed   <- * oznacza zainstalowany wiersz

Installed:      2.96.0 (gentoo)              <- zainstalowane wersje
Latest stable:  2.96.0                       <- najnowsza stable dla architektury
Latest testing: 2.100.0                      <- najnowsza testing dla architektury
Status:         up to date                   <- czy jest aktualizacja
```

Wynik składa się z trzech części: nagłówka, tabeli i podsumowania. Podsumowanie to `Installed`, opcjonalnie `Newer upstream`, a potem `Latest stable`, `Latest testing`, `Status` i opcjonalnie `Update`. Wartości są wyrównane do jednej kolumny.

### Wiersz `Installed`

Pokazuje wszystkie zainstalowane wersje pakietu, od najnowszej, w formacie `wersja (repozytorium)`. Repozytorium to to, z którego wersję zainstalowano (zapis w `/var/db/pkg`). Przy kilku slotach wersje są rozdzielone przecinkami:

```text
Installed:      3.14.7 (gentoo), 3.13.15 (gentoo)
```

Gdy pakiet nie jest zainstalowany:

```text
Installed:      not installed
```

### Kolumny tabeli

| Kolumna | Zawartość |
|---|---|
| `VERSION` | wersja ebuilda razem z rewizją, np. `3.11.15-r1` |
| `SLOT` | slot bez subslotu: `0/3` wyświetla się jako `0` |
| `STATUS` | `live`, `stable`, `testing` albo `unsupported`, zob. [statuses.pl.md](statuses.pl.md) |
| `REPOSITORY` | repozytorium, w którym jest ten ebuild |
| `INFO` | dodatkowa informacja o wierszu albo puste pole (tabela niżej) |

Ta sama wersja w kilku repozytoriach (np. `gentoo` i overlay) daje osobny wiersz dla każdego z nich.

Zainstalowane wiersze mają na początku znak `*`, także bez kolorów. Szerokość kolumn zależy od najdłuższej wartości, więc tabela dla `dev-lang/python` jest szersza niż dla `github-cli`.

### Wartości w kolumnie `INFO`

| Wartość | Znaczenie |
|---|---|
| *(puste)* | ebuild jest w lokalnym drzewie i nie jest zainstalowany |
| `installed` | ta wersja z tego repozytorium jest zainstalowana |
| `installed (no longer in tree)` | wersja jest zainstalowana, ale repozytorium, z którego pochodzi, już jej nie ma |
| `not synced` | ebuilds.info zna tę wersję w repozytorium, które masz skonfigurowane, ale twoja lokalna kopia jeszcze jej nie ma; pomoże `emerge --sync` |
| `not configured` | wersja z overlaya, którego nie masz skonfigurowanego (tylko z `--all-repos`); nie da się jej zainstalować bez dodania overlaya |

### Kolejność wierszy

1. Ebuildy live na górze.
2. Pozostałe wersje malejąco według porządku wersji Gentoo (`portage.versions.vercmp`), a nie alfabetycznie. `2.100.0` jest więc nad `2.98.0`, `1.0_rc1` pod `1.0`, a `1.0-r1` nad `1.0`.
3. Przy tej samej wersji najpierw wiersze z lokalnego drzewa, potem z ebuilds.info. W obu grupach wiersze są ułożone alfabetycznie według repozytorium, bez rozróżniania wielkości liter.

### `Latest stable` i `Latest testing`

Najnowsza wersja `stable` i najnowsza `testing` dla wybranej architektury, bez ebuildów live. Pod uwagę brane są tylko ebuildy z lokalnego drzewa, czyli takie, które Portage może zainstalować. Gdy żadna wersja nie ma danego statusu, wyświetla się `none`.

Dla zainstalowanego pakietu liczą się tylko ebuildy ze slotu zainstalowanej wersji, a przy kilku slotach wiersze pojawiają się osobno w każdym bloku `Slot`. Dla pakietu, który nie jest zainstalowany, liczone są wszystkie sloty razem. Szczegóły w [statuses.pl.md](statuses.pl.md#kilka-slotów).

### `Newer upstream`

Opcjonalny wiersz pod `Installed`:

```text
Newer upstream: 2.99.0 (gentoo, not synced)
```

Pojawia się, gdy ebuilds.info zna wersję nowszą od najnowszej wersji z lokalnego drzewa (bez live). Jest tylko informacją: nie zmienia `Latest stable`, `Latest testing` ani statusu.

### Podsumowanie

Ostatnie wiersze to `Status` i, gdy jest aktualizacja, `Update`. Zasady opisuje [statuses.pl.md](statuses.pl.md). Przykłady:

```text
Status:         up to date
```

```text
Status:         update available
Update:         2.95.0 -> 2.96.0
```

```text
Status:         update available (testing)
Update:         1.94.117 -> 1.94.121
```

## Maski i keywordy

Z `-m` zaraz pod podsumowaniem (przed sekcjami `-u` i `-d`) pojawia się tabela z werdyktem Portage dla każdego ebuilda z lokalnego drzewa:

```text
$ eb games-util/protonplus -m --offline
...
Masks and keywords of games-util/protonplus (ACCEPT_KEYWORDS: amd64):

  VERSION  REPOSITORY    KEYWORDS  VISIBLE  NOTE
  9999     overlay-nuda  (none)    yes      ** accepted in package.accept_keywords
  0.6.4    overlay-nuda  ~amd64    no       testing keyword ~amd64
  0.5.19   guru          ~amd64    no       testing keyword ~amd64
```

### Co znaczy `VISIBLE`

`yes`: `emerge` może tę wersję wybrać. `no`: nie weźmie jej pod uwagę, a `NOTE` mówi dlaczego. To ocena dla **tego systemu**: liczą się profil, `ACCEPT_KEYWORDS`, `ACCEPT_LICENSE` i wszystko z `/etc/portage` (`package.accept_keywords`, `package.mask`, `package.unmask`, `package.license`). W przeciwieństwie do kolumny `STATUS` w tabeli wersji, `--arch` nie ma tu znaczenia: keywordy są oceniane dla architektury, na której `eb` działa.

Wersja może być widoczna, a mimo to nie być wybrana przez `emerge`, bo jest starsza od innej widocznej albo jej zależności są niespełnialne. `eb` pokazuje jeden ebuild na raz, bez rozwiązywania zależności.

### Wartości w kolumnie `NOTE`

| Wartość | Znaczenie |
|---|---|
| *(puste)* | widoczna bez żadnego odblokowania |
| `~amd64 accepted in package.accept_keywords` | widoczna, bo wpis w `/etc/portage/package.accept_keywords` przyjmuje ten keyword; `**` oznacza przyjęcie wersji bez keywordów |
| `unmasked in package.unmask` | jest w `package.mask`, ale wpis w `/etc/portage/package.unmask` ją odblokował |
| `testing keyword ~amd64` | ma tylko keyword testowy, a `ACCEPT_KEYWORDS` przyjmuje stabilne; odblokowanie: `package.accept_keywords` |
| `no keyword for amd64` | nie ma żadnego keyworda dla tej architektury (np. ebuild live); odblokowanie: `**` w `package.accept_keywords` |
| `keyword -amd64` | ebuild wyklucza tę architekturę (`-amd64` albo `-*`) |
| `masked in gentoo::profiles/package.mask` | zamaskowana; nazwa repozytorium i plik, a pod wierszem komentarz autora maski (zwykle powód i numer błędu); odblokowanie: `package.unmask` |
| `masked in /etc/portage/package.mask/...` | zamaskowana przez ciebie |
| `license EULA not accepted` | licencja spoza `ACCEPT_LICENSE`; odblokowanie: `package.license` |
| `EAPI 9 not supported` | twój Portage nie zna tego EAPI; pomoże aktualizacja `sys-apps/portage` |

Kilka powodów naraz jest rozdzielonych średnikiem. Komentarz maski jest wypisany dosłownie, z `#` na początku każdej linii, przygaszony w terminalu.

### Kolumna `KEYWORDS`

Pełna zawartość `KEYWORDS` ebuilda, `(none)` gdy jest pusta. Keyword twojej architektury jest kolorowany: `amd64` zielony, `~amd64` żółty, `-amd64` i `-*` czerwony. Pozostałe architektury pozostają bez koloru.

### Które wersje

Tylko ebuildy z lokalnego drzewa, w tej samej kolejności co tabela wersji (live, potem malejąco). Wersje znane tylko z ebuilds.info i wersje zainstalowane bez ebuilda nie mają czego oceniać. Gdy pakiet nie ma żadnego ebuilda w drzewie:

```text
Masks:          no ebuild in the local tree
```

## Licencje

Z `-l` pod podsumowaniem (po `-m`, przed `-u` i `-d`) pojawiają się dwie tabele:

```text
$ eb sys-kernel/linux-firmware -l --offline
...
Licenses of sys-kernel/linux-firmware (ACCEPT_LICENSE: @FREE):

  VERSION   REPOSITORY  LICENSE                                        ACCEPTED  NOTE
  20260910  gentoo      GPL-2 GPL-2+ BSD MIT (MPL-1.1 | GPL-2) linux-fw-redistributable  yes  linux-fw-redistributable accepted in package.license

  LICENSE                   GROUPS                                              FILE
  BSD                       @COPYFREE @GPL-COMPATIBLE @OSI-APPROVED-FREE        /var/db/repos/gentoo/licenses/BSD
  GPL-2                     @FSF-APPROVED-OTHER @GPL-COMPATIBLE @OSI-APPROVED-FREE  /var/db/repos/gentoo/licenses/GPL-2
  linux-fw-redistributable  @BINARY-REDISTRIBUTABLE                             /var/db/repos/gentoo/licenses/linux-fw-redistributable
```

### Pierwsza tabela: każda wersja

| Kolumna | Zawartość |
|---|---|
| `LICENSE` | `LICENSE` ebuilda po rozwinięciu warunków `flaga? ( ... )` według flag USE obowiązujących dla tej wersji; grupa `\|\| ( A B )` jest zapisana jako `(A \| B)`, powtórzenia pominięte, `(none)` gdy pusta |
| `ACCEPTED` | `yes`, gdy `ACCEPT_LICENSE` razem z `package.license` przyjmują wszystkie licencje tej wersji; inaczej `no` i Portage nie zainstaluje jej bez zmiany konfiguracji |
| `NOTE` | `X not accepted` dla każdej nieprzyjętej licencji; `X accepted in package.license`, gdy wpis w `/etc/portage/package.license` przyjmuje ją dla tej wersji |

Ocena jest ta sama, którą robi `emerge` (`LicenseManager.getMissingLicenses`), więc `no` tutaj oznacza `masked by: X license(s)` tam. Odblokowanie: wpis `kategoria/nazwa X` w `/etc/portage/package.license`.

### Druga tabela: każda licencja

Wszystkie nazwy licencji z pierwszej tabeli, alfabetycznie, każda raz:

| Kolumna | Zawartość |
|---|---|
| `GROUPS` | grupy z `profiles/license_groups`, w których licencja jest wymieniona bezpośrednio, np. `@GPL-COMPATIBLE`; `(none)` dla licencji spoza grup (typowo EULA) |
| `FILE` | pełna ścieżka do tekstu licencji: `licenses/NAZWA` w repozytorium ebuilda, a gdy overlay go nie ma, w którymkolwiek skonfigurowanym; `(no file)`, gdy nie ma nigdzie |

Grupy zbiorcze (`@FREE`, `@FREE-SOFTWARE`, `@FSF-APPROVED`, `@OSI-APPROVED`) zawierają inne grupy, a nie pojedyncze licencje, więc rzadko pojawiają się w `GROUPS`; to, czy licencja mieści się w `@FREE`, mówi kolumna `ACCEPTED`.

Gdy pakiet nie ma ebuilda w drzewie:

```text
Licenses:       no ebuild in the local tree
```

## Flagi USE

Z `-u` pod podsumowaniem pojawia się jeszcze jedna sekcja:

```text
$ eb dev-lang/python -u --offline
...
Status:         up to date

USE flags of 3.14.7 (gentoo):                <- ebuild, który emerge wybrałby teraz

    + ensurepip         Install the ensurepip module that uses bundled wheels to
                        bootstrap pip and setuptools
    + gdbm              Add support for sys-libs/gdbm (GNU database libraries)
    + ssl               Add support for SSL/TLS connections
    - bluetooth         Build Bluetooth protocol support in socket module
  (-) jit               Enable experimental Just-In-Time compilation support.
    - tk*               Add support for Tk GUI toolkit

  LLVM_SLOT                                  <- grupa USE_EXPAND
    + 19                Use LLVM 19.

  + enabled   - disabled   (-) masked   * differs from the installed build
```

### Której wersji dotyczą flagi

Tej, którą `emerge` zainstalowałby teraz (`bestmatch-visible` z Portage, czyli z uwzględnieniem `ACCEPT_KEYWORDS` i masek). Gdy żadna wersja nie jest widoczna, brana jest najnowsza z drzewa. Gdy pakietu nie ma już w żadnym repozytorium, ale jest zainstalowany, pokazywane są flagi zapisane przy instalacji (`installed, no longer in tree`). Nagłówek sekcji zawsze mówi, o którą wersję chodzi.

Stan każdej flagi jest taki, jaki wynika z bieżącej konfiguracji: profilu, `make.conf`, `package.use` i zmiennej `USE` ze środowiska. Jest to więc to samo, co pokazałoby `emerge -pv`.

### Oznaczenia

| Zapis | Znaczenie |
|---|---|
| `+ flaga` | włączona |
| `- flaga` | wyłączona |
| `(+) flaga` | włączona na stałe przez profil (`use.force`); nie da się jej wyłączyć |
| `(-) flaga` | zamaskowana przez profil (`use.mask`); nie da się jej włączyć |
| `flaga*` | stan inny niż w zainstalowanej wersji z tego samego slotu; pakiet wymaga przebudowy, żeby to uwzględnić |

Legenda na końcu sekcji wymienia tylko te oznaczenia, które wystąpiły. Gdy pakiet nie jest zainstalowany, gwiazdki nie ma nigdy.

### Kolejność i grupy

Najpierw zwykłe flagi: włączone, potem wyłączone, w obu grupach alfabetycznie. Dalej każda grupa `USE_EXPAND` (`PYTHON_TARGETS`, `LLVM_SLOT`, `ABI_X86`, `VIDEO_CARDS`...) pod własnym nagłówkiem, z wartościami bez przedrostka: `python_targets_python3_14` to `python3_14` w grupie `PYTHON_TARGETS`. Grupy z `USE_EXPAND_HIDDEN` (`KERNEL`, `ELIBC`, `ABI_MIPS`...) są pomijane, tak jak w `emerge`.

### Opisy

Opis flagi pochodzi kolejno z:

1. `metadata.xml` pakietu (opis lokalny, specyficzny dla pakietu),
2. `profiles/desc/GRUPA.desc` dla flag `USE_EXPAND`,
3. `profiles/use.desc` (opis globalny).

Pliki z `profiles/` są czytane ze wszystkich skonfigurowanych repozytoriów, w kolejności Portage. Flaga bez żadnego opisu ma puste pole. W terminalu opisy są zawijane do szerokości okna; po przekierowaniu do pliku lub potoku każdy opis jest w jednej linii.

### Pakiet bez flag albo bez ebuilda

```text
USE flags:      none for 2.96.0 (gentoo)
```

```text
USE flags:      no ebuild in the local tree and not installed
```

Drugi przypadek to pakiet znany tylko z ebuilds.info (`not synced`, `not configured`): Portage nie ma jego ebuilda, więc nie może policzyć flag.

## Zależności

Z `-d` pod podsumowaniem (i pod flagami USE, jeśli podano też `-u`) pojawia się tabela zależności:

```text
$ eb dev-lang/python -d --offline
...
Status:         up to date

Dependencies of 3.14.7 (gentoo):             <- ten sam ebuild co przy -u

  ATOM                                 NEEDED      INSTALLED
  app-arch/bzip2:=                     build, run  1.0.8-r5
  any of:                                          <- grupa || ( ... ): wystarczy jedna z nich
    >=dev-build/autoconf-2.73:2.73     build       2.72-r7 (does not match)
    >=dev-build/autoconf-2.72-r1:2.72  build       2.72-r7
  dev-libs/libffi:=                    build, run  3.5.2
  dev-python/ensurepip-pip             run         not installed
  sys-libs/gdbm:=[berkdb]              build, run  1.26
  virtual/pkgconfig                    build       3
  !<sys-apps/shadow-4.7-r2             blocker     none      <- bloker
```

### Której wersji i jakich flag dotyczą

Tego samego ebuilda co `-u`: tego, który `emerge` zainstalowałby teraz, albo zapisu zainstalowanej wersji, gdy ebuilda już nie ma. Warunki `flaga? ( ... )` są rozwinięte według flag USE obowiązujących dla tego ebuilda, a warunkowe zależności USE w atomach (`[ssl?]`) są przeliczone na zwykłe (`[ssl]`). Zależności, które przy tych flagach nie obowiązują, nie są pokazywane. Chcesz je zobaczyć, zmień flagi (np. `USE="tk" eb dev-lang/python -d`).

### Kolumny

| Kolumna | Zawartość |
|---|---|
| `ATOM` | zależność tak, jak zapisano ją w ebuildzie: z operatorem wersji, slotem i flagami USE |
| `NEEDED` | do czego zależność jest potrzebna (tabela niżej) |
| `INSTALLED` | co jest zainstalowane dla tej zależności (tabela dalej) |

| Wartość | Zmienne ebuilda | Znaczenie |
|---|---|---|
| `build` | `BDEPEND`, `DEPEND` | potrzebne, żeby pakiet zbudować: narzędzia, biblioteki, nagłówki |
| `run` | `RDEPEND`, `PDEPEND` | potrzebne, żeby pakiet działał (`PDEPEND` może zostać zainstalowane dopiero po nim) |
| `install` | `IDEPEND` | potrzebne podczas instalacji, np. w `pkg_postinst` |
| `blocker` | atom z `!` | pakiet, który nie może być zainstalowany razem z tym |

Ten sam atom w kilku zmiennych to jeden wiersz z kilkoma słowami: `build, run` to zależność i do budowania, i do działania. Rozróżnienia `BDEPEND` od `DEPEND` i `RDEPEND` od `PDEPEND` `eb` nie pokazuje; kto go potrzebuje, zajrzy do ebuilda.

### Wartości w kolumnie `INSTALLED`

| Wartość | Znaczenie | Kolor |
|---|---|---|
| `1.0.8-r5` | zainstalowana wersja spełniająca atom (przy kilku slotach kilka wersji po przecinku) | cyjan |
| `2.72-r7 (does not match)` | pakiet jest zainstalowany, ale w wersji, slocie albo z flagami USE, które nie spełniają atomu | żółty |
| `not installed` | pakietu nie ma | czerwony |
| `none` | bloker: nic, co by mu przeszkadzało, nie jest zainstalowane | brak |
| `1.3 (blocked)` | bloker: zainstalowana wersja, której ten ebuild nie toleruje | żółty |

W grupie `any of:` wystarczy, że jeden wiersz jest spełniony. Pozostałe niespełnione są wtedy przygaszone, a nie żółte lub czerwone. Gdy żaden nie jest spełniony, wszystkie są kolorowane normalnie.

Sprawdzenie odbywa się przez `vartree.match(atom)`, czyli tak, jak zrobiłby to Portage: liczy się wersja, slot i zależności USE w atomie. `eb` nie rozwiązuje zależności rekurencyjnie i nie mówi, co `emerge` faktycznie by zrobił; do tego służy `emerge -pv`.

### Kolejność

Alfabetycznie według `kategoria/nazwa`, bez operatorów wersji. Grupa `any of:` stoi w miejscu swojego pierwszego atomu, a jej wiersze zachowują kolejność z ebuilda (Portage też woli pierwszy). Blokery są na końcu.

### Pakiet bez zależności albo bez ebuilda

```text
Dependencies:   none for 1.0 (gentoo)
Dependencies:   no ebuild in the local tree and not installed
Dependencies:   cannot be parsed for 1.0 (gentoo)
```

Ostatni przypadek to ebuild z błędnym zapisem zależności, którego Portage nie umie zredukować.

## Język

Wszystko, co `eb` wypisuje (tabela, podsumowanie, sekcje `-u` i `-d`, pomoc, błędy), jest po polsku, gdy język systemu jest polski, a po angielsku w każdym innym przypadku. Decyduje pierwsza ustawiona z tych zmiennych, tak jak w gettext: `LANGUAGE`, `LC_ALL`, `LC_MESSAGES`, `LANG`. Wartość zaczynająca się od `pl` oznacza polski.

```bash
eb github-cli                   # po polsku przy LANG=pl_PL.UTF-8
LC_ALL=C eb github-cli          # po angielsku
LANGUAGE=pl eb github-cli       # po polsku, choć LANG jest inny
```

Nazwy pakietów, wersje, repozytoria, atomy i opisy flag USE (te pochodzą z drzewa Portage) pozostają takie, jakie są. Układ wyniku jest ten sam w obu językach, zmieniają się tylko słowa; kolumna etykiet podsumowania jest szersza, bo `Najnowsza stabilna:` jest dłuższe niż `Latest stable:`. Odpowiedniki najważniejszych słów:

| Angielski | Polski |
|---|---|
| `VERSION`, `REPOSITORY` | `WERSJA`, `REPOZYTORIUM` |
| `stable`, `testing`, `live`, `unsupported` | `stabilna`, `testowa`, `live`, `nieobsługiwana` |
| `installed`, `installed (no longer in tree)` | `zainstalowana`, `zainstalowana (nie ma już w drzewie)` |
| `not synced`, `not configured` | `niezsynchronizowana`, `overlay nieskonfigurowany` |
| `Installed`, `Newer upstream`, `Latest stable`, `Latest testing`, `Update` | `Zainstalowana`, `Nowsza w indeksie`, `Najnowsza stabilna`, `Najnowsza testowa`, `Aktualizacja` |
| `up to date`, `update available`, `not installed`, `none` | `aktualny`, `dostępna aktualizacja`, `niezainstalowany`, `brak` |
| `USE flags of …`, `enabled`, `disabled`, `forced`, `masked` | `Flagi USE dla …`, `włączona`, `wyłączona`, `wymuszona`, `zamaskowana` |
| `Dependencies of …`, `NEEDED`, `build`, `run`, `install`, `blocker`, `any of:` | `Zależności dla …`, `POTRZEBNA`, `budowanie`, `działanie`, `instalacja`, `bloker`, `jedna z:` |
| `Masks and keywords of …`, `VISIBLE`, `NOTE`, `yes`, `no`, `masked in …`, `testing keyword …` | `Maski i keywordy dla …`, `WIDOCZNA`, `UWAGI`, `tak`, `nie`, `zamaskowana w …`, `keyword testowy …` |
| `Licenses of …`, `LICENSE`, `ACCEPTED`, `GROUPS`, `FILE`, `… not accepted` | `Licencje dla …`, `LICENCJA`, `AKCEPTOWANA`, `GRUPY`, `PLIK`, `… nieakceptowana` |
| `not installed`, `(does not match)`, `(blocked)` | `niezainstalowany`, `(nie pasuje)`, `(blokowana)` |
| `error:`, `warning:` | `błąd:`, `ostrzeżenie:` |

Pełna lista jest w `eb/messages.py`. Dokumentacja podaje przykłady po angielsku, bo tak wygląda wynik w skryptach i na systemach bez polskiej lokalizacji.

## Kolory

`eb` koloruje wynik tylko wtedy, gdy standardowe wyjście jest terminalem, a zmienna `NO_COLOR` nie jest ustawiona albo jest pusta. Po przekierowaniu do pliku lub potoku wynik jest zwykłym tekstem.

| Element | Kolor |
|---|---|
| status `stable` | zielony |
| status `testing` | żółty |
| status `live` | purpurowy |
| status `unsupported` | przygaszony |
| wersja i `installed` w zainstalowanym wierszu tabeli, zainstalowane wersje w `Installed` | cyjan |
| nagłówek tabeli | pogrubiony |
| `Status: up to date…` | zielony |
| `Status: update available…` | żółty |
| flaga USE włączona (`-u`) | czerwony |
| flaga USE wyłączona (`-u`) | jasnoniebieski |
| nagłówek `USE flags` i nazwy grup `USE_EXPAND` | pogrubione |
| `VISIBLE` (`-m`): `yes` | zielony |
| `VISIBLE`: `no` | czerwony |
| keyword twojej architektury w `KEYWORDS`: stabilny, testowy, wykluczony | zielony, żółty, czerwony |
| komentarz z `package.mask` | przygaszony |
| `ACCEPTED` (`-l`): `yes`, `no` | zielony, czerwony |
| zależność spełniona (`-d`): zainstalowana wersja | cyjan |
| zależność niespełniona: `not installed` | czerwony |
| zależność niespełniona: wersja `(does not match)`, bloker `(blocked)` | żółty |
| niespełniony wiersz grupy `any of:`, gdy inny ją spełnia | przygaszony |
| nagłówek `Dependencies` i nagłówek tabeli zależności | pogrubione |
| `error:` | czerwony |
| `warning:` | żółty |
| atom w nagłówku | pogrubiony |

## Przykłady

### Pakiet z overlaya, aktualizacja w testing

```text
$ eb brave-origin-bin

www-client/brave-origin-bin (amd64)

  VERSION   SLOT  STATUS   REPOSITORY    INFO
  1.94.121  0     testing  overlay-nuda
  1.94.119  0     testing  overlay-nuda
* 1.94.117  0     testing  overlay-nuda  installed

Installed:      1.94.117 (overlay-nuda)
Latest stable:  none
Latest testing: 1.94.121
Status:         update available (testing)
Update:         1.94.117 -> 1.94.121
```

### Zainstalowany ebuild live

```text
$ eb protonplus --offline

games-util/protonplus (amd64)

  VERSION  SLOT  STATUS   REPOSITORY    INFO
* 9999     0     live     overlay-nuda  installed
  0.6.4    0     testing  overlay-nuda
  0.5.19   0     testing  guru

Installed:      9999 (overlay-nuda)
Latest stable:  none
Latest testing: 0.6.4
Status:         live ebuild installed
```

### Kilka zainstalowanych slotów

Skrócone, bo `dev-lang/python` ma kilkadziesiąt ebuildów:

```text
$ eb dev-lang/python --offline

dev-lang/python (amd64)

  VERSION           SLOT   STATUS       REPOSITORY  INFO
  3.15.9999         3.15   live         gentoo
  3.14.9999         3.14   live         gentoo
...
  3.15.0_rc2        3.15   unsupported  gentoo
* 3.14.7            3.14   stable       gentoo      installed
  3.14.6_p1         3.14   stable       gentoo
* 3.13.15           3.13   stable       gentoo      installed
  3.13.14           3.13   stable       gentoo
...

Installed:      3.14.7 (gentoo), 3.13.15 (gentoo)

Slot 3.14:
  Latest stable:  3.14.7
  Latest testing: none
  Status:         up to date

Slot 3.13:
  Latest stable:  3.13.15
  Latest testing: none
  Status:         up to date
```

Każdy slot ma własne `Latest stable` i `Latest testing`; wyjaśnia to [statuses.pl.md](statuses.pl.md#kilka-slotów).

### Inna architektura

```bash
eb dev-util/github-cli --arch arm64
```

Statusy w tabeli, `Latest stable`, `Latest testing` i podsumowanie są liczone dla `arm64` na podstawie tych samych `KEYWORDS`. Zainstalowane wersje nadal pochodzą z tego systemu.

### Overlaye nieskonfigurowane lokalnie

Skrócone:

```text
$ eb app-editors/vscode --all-repos

app-editors/vscode (amd64)

  VERSION  SLOT  STATUS   REPOSITORY  INFO
  9999     0     live     pf4public   not configured
* 1.137.0  0     stable   gentoo      installed
  1.137.0  0     stable   pf4public   not configured
  1.136.2  0     stable   pf4public   not configured
  1.136.1  0     stable   gentoo
  1.130.0  0     testing  Miezhiko    not configured
...

Installed:      1.137.0 (gentoo)
Latest stable:  1.137.0
Latest testing: none
Status:         up to date
```

Pakiet, którego nie ma w żadnym skonfigurowanym repozytorium:

```text
$ eb easybuild --all-repos

sys-cluster/easybuild (amd64)

  VERSION   SLOT  STATUS   REPOSITORY  INFO
  9999      0     live     science     not configured
  5.1.1-r1  0     testing  science     not configured

Installed:      not installed
Newer upstream: 5.1.1-r1 (science, not configured)
Latest stable:  none
Latest testing: none
Status:         not installed
```

### Niejednoznaczna nazwa

```text
$ eb 1password
Multiple packages found:

  acct-group/1password
  gui-apps/1password

Use the full package atom, for example:

  eb acct-group/1password
$ echo $?
2
```

### Bez sieci

```bash
eb github-cli --offline
```

Wynik ma ten sam układ, ale bez wierszy `not synced` i `not configured` oraz bez `Newer upstream`. `eb` w ogóle nie łączy się z siecią.

Gdy sieć jest niedostępna bez `--offline`, `eb` wypisuje jedno ostrzeżenie na stderr i pokazuje dane lokalne:

```text
warning: ebuilds.info unavailable, showing local Portage tree only
```

### Lista repozytoriów

```text
$ eb --list-repos
NAME          PATH
gentoo        /var/db/repos/gentoo
gentstore     /var/db/repos/gentstore
guru          /var/db/repos/guru
hyproverlay   /var/db/repos/hyproverlay
overlay-nuda  /var/db/repos/overlay-nuda
```

Jeśli overlaya nie ma na tej liście, Portage go nie widzi i `eb` też nie pokaże jego ebuildów. Najpierw sprawdź `/etc/portage/repos.conf`.

## W skryptach

- **Wynik** (tabela, sekcje `Masks and keywords`, `Licenses`, `USE flags` i `Dependencies`, `--list-repos`) trafia na stdout.
- **Błędy, ostrzeżenia i lista niejednoznacznych nazw** trafiają na stderr.
- **Kolory** wyłączają się same po przekierowaniu wyjścia.
- **Język** zależy od lokalizacji; skrypt, który czyta wynik, powinien ustawić `LC_ALL=C`, żeby dostać angielski niezależnie od maszyny.
- **Kody wyjścia** (`0`, `1`, `2`, `130`) opisuje [errors.pl.md](errors.pl.md).
- **Stała architektura:** do porównań między maszynami podawaj `--arch`.
- **Powtarzalny wynik:** podawaj `--offline`, żeby wynik zależał tylko od lokalnego drzewa.
