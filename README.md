# ebinfo

`eb` to małe narzędzie wiersza poleceń dla Gentoo Linux. Dla podanego pakietu pokazuje w jednym miejscu:

- wszystkie dostępne wersje ebuildów ze wszystkich skonfigurowanych repozytoriów,
- status każdej wersji dla twojej architektury: `stable`, `testing`, `live` albo `unsupported`,
- zainstalowane wersje i repozytorium, z którego pochodzą,
- najnowszą wersję stable i testing,
- podsumowanie: czy masz aktualną wersję i do jakiej możesz zaktualizować,
- z `-u` także flagi USE: jak Portage zbudowałby pakiet teraz, z opisami i z porównaniem do zainstalowanej wersji,
- z `-d` także zależności: dla aktualnych flag USE, z informacją, co jest dla nich zainstalowane.

Program wypisuje wynik i kończy działanie. Nie ma TUI, GUI ani interaktywnego menu. Komunikaty są po polsku, gdy język systemu jest polski (`LANG=pl_PL.UTF-8`), a po angielsku w każdym innym przypadku; `LC_ALL=C eb ...` wymusza angielski.

## Przykład

```text
$ eb github-cli

dev-util/github-cli (amd64)

  VERSION  SLOT  STATUS   REPOSITORY  INFO
  9999     0     live     gentoo
  2.100.0  0     testing  gentoo
  2.98.0   0     testing  gentoo
* 2.96.0   0     stable   gentoo      installed

Installed:      2.96.0 (gentoo)
Latest stable:  2.96.0
Latest testing: 2.100.0
Status:         up to date
```

W terminalu statusy, zainstalowane wersje (`*`) i podsumowanie są dodatkowo kolorowane.

### Flagi USE

```text
$ eb dev-lang/python -u --offline
...
USE flags of 3.14.7 (gentoo):

    + ensurepip         Install the ensurepip module that uses bundled wheels to
                        bootstrap pip and setuptools
    + gdbm              Add support for sys-libs/gdbm (GNU database libraries)
    + ssl               Add support for SSL/TLS connections
    - bluetooth         Build Bluetooth protocol support in socket module
  (-) jit               Enable experimental Just-In-Time compilation support.
    - tk*               Add support for Tk GUI toolkit

  LLVM_SLOT
    + 19                Use LLVM 19.

  + enabled   - disabled   (-) masked   * differs from the installed build
```

Włączone flagi są czerwone, wyłączone niebieskie, tak jak w `emerge -pv`. `(+)` i `(-)` to flagi wymuszone albo zamaskowane przez profil, a `*` oznacza flagę ustawioną inaczej niż w zainstalowanej wersji. Opisy pochodzą z `metadata.xml` pakietu i z `profiles/` repozytoriów.

### Zależności

```text
$ eb dev-lang/python -d --offline
...
Dependencies of 3.14.7 (gentoo):

  ATOM                                 NEEDED      INSTALLED
  app-arch/bzip2:=                     build, run  1.0.8-r5
  any of:
    >=dev-build/autoconf-2.73:2.73     build       2.72-r7 (does not match)
    >=dev-build/autoconf-2.72-r1:2.72  build       2.72-r7
  dev-libs/libffi:=                    build, run  3.5.2
  dev-python/ensurepip-pip             run         not installed
  virtual/pkgconfig                    build       3
  !<sys-apps/shadow-4.7-r2             blocker     none
```

Zależności są policzone dla flag USE, które obowiązują teraz, więc warunki `flaga? ( ... )` są już rozwinięte. `NEEDED` mówi, do czego zależność jest potrzebna: do zbudowania, do działania albo podczas instalacji. `INSTALLED` mówi, czy zależność jest spełniona: zainstalowana wersja (cyjan), wersja, która nie pasuje do atomu (żółty), albo `not installed` (czerwony).

## Użycie

```bash
eb github-cli                      # sama nazwa pakietu
eb dev-util/github-cli             # pełny atom
eb -s github-cli                   # to samo; -s/--search nic nie robi, zostało dla zgodności
eb github-cli -u                   # także flagi USE
eb github-cli -d                   # także zależności
eb github-cli -ud                  # jedno i drugie (kolejność liter dowolna)
LC_ALL=C eb github-cli             # po angielsku, choć system jest po polsku
eb github-cli --arch arm64         # statusy dla innej architektury
eb github-cli --all-repos          # także overlaye, których nie masz skonfigurowanych
eb github-cli --offline            # bez sieci, tylko lokalne drzewo Portage
eb --list-repos                    # repozytoria widoczne dla Portage
```

Kody wyjścia: `0` sukces, `1` błąd, `2` niejednoznaczna nazwa pakietu, `130` przerwanie przez Ctrl+C.

## Skąd są dane

Głównym źródłem jest lokalne drzewo Portage, czyli wszystkie repozytoria z `/etc/portage/repos.conf`: `gentoo`, overlaye dodane przez `eselect repository` i twoje lokalne overlaye. Dane są tak aktualne jak ostatni `emerge --sync`.

Uzupełniającym źródłem jest API [ebuilds.info](https://ebuilds.info/). Pokazuje wersje, które pojawiły się w repozytorium po twoim ostatnim syncu (`not synced`), a z `--all-repos` także wersje z overlayów, których nie masz skonfigurowanych (`not configured`). Takie wersje nigdy nie wpływają na `Latest stable`, `Latest testing` ani na status aktualizacji. Opcja `--offline` wyłącza sieć całkowicie.

## Instalacja

Wymagania: Gentoo z `sys-apps/portage`, Python 3.11+ i `httpx`.

Na Gentoo zwykłe `pip install .` kończy się błędem `externally-managed-environment` (PEP 668). Moduł `portage` nie jest na PyPI i istnieje tylko w systemowym site-packages, więc środowisko, w którym działa `eb`, musi widzieć pakiety systemowe:

```bash
# zalecane: własny venv z dostępem do pakietów systemowych
python3 -m venv --system-site-packages ~/.venvs/eb
~/.venvs/eb/bin/pip install .
ln -s ~/.venvs/eb/bin/eb ~/.local/bin/eb

# albo pipx
pipx install --system-site-packages .

# albo świadomie, z pominięciem ochrony PEP 668
pip install --user --break-system-packages .
```

Szczegóły, weryfikacja, aktualizacja, odinstalowanie i konflikty nazw: [docs/instalacja.md](docs/instalacja.md).

## Dokumentacja

| Dokument | Zawartość |
|---|---|
| [docs/instalacja.md](docs/instalacja.md) | instalacja na Gentoo, PEP 668, konflikty nazwy `eb`, odinstalowanie |
| [docs/uzycie.md](docs/uzycie.md) | opcje, podawanie pakietu, format wyniku, flagi USE, zależności, kolory, przykłady |
| [docs/statusy.md](docs/statusy.md) | jak wyznaczany jest status wersji i podsumowanie aktualizacji |
| [docs/zrodla-danych.md](docs/zrodla-danych.md) | odczyt z Portage i API ebuilds.info |
| [docs/bledy.md](docs/bledy.md) | komunikaty błędów, ostrzeżenia i kody wyjścia |
| [docs/architektura.md](docs/architektura.md) | budowa programu i decyzje projektowe |

## Licencja

[MIT](LICENSE).
