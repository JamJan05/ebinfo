# Użycie

## Składnia

```text
eb -s PAKIET [--arch ARCH] [--all-repos | --offline]
eb --list-repos
eb --version
eb --help
```

## Opcje

| Opcja | Znaczenie |
|---|---|
| `-s PAKIET`, `--search PAKIET` | pakiet do sprawdzenia: sama nazwa (`github-cli`) albo pełny atom (`dev-util/github-cli`) |
| `--arch ARCH` | architektura, dla której oceniane są `KEYWORDS`; domyślnie `ARCH` z Portage (`portage.settings["ARCH"]`) |
| `--all-repos` | pokazuje także wersje z overlayów znanych ebuilds.info, których nie masz skonfigurowanych |
| `--offline` | nie używa sieci; tylko lokalne drzewo Portage |
| `--list-repos` | wypisuje repozytoria skonfigurowane w Portage (nazwa i ścieżka) |
| `-V`, `--version` | wypisuje wersję programu |
| `-h`, `--help` | wypisuje pomoc |

Zasady łączenia opcji:

- **`-s` albo `--list-repos`:** jedno z nich jest wymagane, oba naraz są błędem.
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
$ eb -s github-cli

dev-util/github-cli                          <- atom
Architecture: amd64                          <- architektura z Portage albo z --arch

Installed: 2.96.0 (gentoo)                   <- zainstalowane wersje

VERSION     SLOT   STATUS       REPOSITORY   INFO
9999        0      live         gentoo
2.100.0     0      testing      gentoo
2.98.0      0      testing      gentoo
2.96.0      0      stable       gentoo       installed

Latest stable:  2.96.0                       <- najnowsza stable dla architektury
Latest testing: 2.100.0                      <- najnowsza testing dla architektury

Status: up to date                           <- podsumowanie
```

### Wiersz `Installed`

Pokazuje wszystkie zainstalowane wersje pakietu, od najnowszej, w formacie `wersja (repozytorium)`. Repozytorium to to, z którego wersję zainstalowano (zapis w `/var/db/pkg`). Przy kilku slotach wersje są rozdzielone przecinkami:

```text
Installed: 3.14.7 (gentoo), 3.13.15 (gentoo)
```

Gdy pakiet nie jest zainstalowany:

```text
Installed: not installed
```

### Kolumny tabeli

| Kolumna | Zawartość |
|---|---|
| `VERSION` | wersja ebuilda razem z rewizją, np. `3.11.15-r1` |
| `SLOT` | slot bez subslotu: `0/3` wyświetla się jako `0` |
| `STATUS` | `live`, `stable`, `testing` albo `unsupported`, zob. [statusy.md](statusy.md) |
| `REPOSITORY` | repozytorium, w którym jest ten ebuild |
| `INFO` | dodatkowa informacja o wierszu albo puste pole (tabela niżej) |

Ta sama wersja w kilku repozytoriach (np. `gentoo` i overlay) daje osobny wiersz dla każdego z nich.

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

### `Newer upstream`

Opcjonalny wiersz pod `Latest testing`:

```text
Newer upstream: 2.99.0 (gentoo, not synced)
```

Pojawia się, gdy ebuilds.info zna wersję nowszą od najnowszej wersji z lokalnego drzewa (bez live). Jest tylko informacją: nie zmienia `Latest stable`, `Latest testing` ani statusu.

### Podsumowanie

Ostatnia część to wiersze `Channel`, `Status` i `Update`. Zasady opisuje [statusy.md](statusy.md). Przykłady:

```text
Status: up to date
```

```text
Status: update available
Update: 2.95.0 -> 2.96.0
```

```text
Channel: testing
Status: update available (testing)
Update: 1.94.117 -> 1.94.121
```

## Kolory

`eb` koloruje wynik tylko wtedy, gdy standardowe wyjście jest terminalem, a zmienna `NO_COLOR` nie jest ustawiona albo jest pusta. Po przekierowaniu do pliku lub potoku wynik jest zwykłym tekstem.

| Element | Kolor |
|---|---|
| status `stable` | zielony |
| status `testing` | żółty |
| `installed` w kolumnie `INFO` i zainstalowane wersje w `Installed` | cyjan |
| status `live` i `unsupported` | przygaszony |
| `Status: up to date…` | zielony |
| `Status: update available…` | żółty |
| `error:` | czerwony |
| `warning:` | żółty |
| atom w nagłówku | pogrubiony |

## Przykłady

### Pakiet z overlaya, aktualizacja w testing

```text
$ eb -s brave-origin-bin

www-client/brave-origin-bin
Architecture: amd64

Installed: 1.94.117 (overlay-nuda)

VERSION     SLOT   STATUS       REPOSITORY    INFO
1.94.121    0      testing      overlay-nuda
1.94.119    0      testing      overlay-nuda
1.94.117    0      testing      overlay-nuda  installed

Latest stable:  none
Latest testing: 1.94.121

Channel: testing
Status: update available (testing)
Update: 1.94.117 -> 1.94.121
```

Zapis `REPOSITORY    INFO` jest szerszy niż w innych przykładach, bo kolumna rozszerza się do najdłuższej nazwy repozytorium.

### Zainstalowany ebuild live

```text
$ eb -s protonplus --offline

games-util/protonplus
Architecture: amd64

Installed: 9999 (overlay-nuda)

VERSION     SLOT   STATUS       REPOSITORY    INFO
9999        0      live         overlay-nuda  installed
0.6.4       0      testing      overlay-nuda
0.5.19      0      testing      guru

Latest stable:  none
Latest testing: 0.6.4

Channel: live
Status: live ebuild installed
```

### Kilka zainstalowanych slotów

Skrócone, bo `dev-lang/python` ma kilkadziesiąt ebuildów:

```text
$ eb -s dev-lang/python --offline

dev-lang/python
Architecture: amd64

Installed: 3.14.7 (gentoo), 3.13.15 (gentoo)

VERSION           SLOT   STATUS       REPOSITORY   INFO
3.15.9999         3.15   live         gentoo
3.14.9999         3.14   live         gentoo
...
3.15.0_rc2        3.15   unsupported  gentoo
3.14.7            3.14   stable       gentoo       installed
3.14.6_p1         3.14   stable       gentoo
3.13.15           3.13   stable       gentoo       installed
3.13.14           3.13   stable       gentoo
...

Latest stable:  3.14.7
Latest testing: 0.3.14.7

Slot 3.14:
  Status: up to date
Slot 3.13:
  Status: up to date
```

Dlaczego `Latest testing` to `0.3.14.7`, wyjaśnia [statusy.md](statusy.md#kilka-slotów).

### Inna architektura

```bash
eb -s dev-util/github-cli --arch arm64
```

Statusy w tabeli, `Latest stable`, `Latest testing` i podsumowanie są liczone dla `arm64` na podstawie tych samych `KEYWORDS`. Zainstalowane wersje nadal pochodzą z tego systemu.

### Overlaye nieskonfigurowane lokalnie

Skrócone:

```text
$ eb -s app-editors/vscode --all-repos

app-editors/vscode
Architecture: amd64

Installed: 1.137.0 (gentoo)

VERSION     SLOT   STATUS       REPOSITORY   INFO
9999        0      live         pf4public    not configured
1.137.0     0      stable       gentoo       installed
1.137.0     0      stable       pf4public    not configured
1.136.2     0      stable       pf4public    not configured
1.136.1     0      stable       gentoo
1.130.0     0      testing      Miezhiko     not configured
...

Latest stable:  1.137.0
Latest testing: none

Status: up to date
```

Pakiet, którego nie ma w żadnym skonfigurowanym repozytorium:

```text
$ eb -s easybuild --all-repos

sys-cluster/easybuild
Architecture: amd64

Installed: not installed

VERSION     SLOT   STATUS       REPOSITORY   INFO
9999        0      live         science      not configured
5.1.1-r1    0      testing      science      not configured

Latest stable:  none
Latest testing: none
Newer upstream: 5.1.1-r1 (science, not configured)

Status: not installed
```

### Niejednoznaczna nazwa

```text
$ eb -s 1password
Multiple packages found:

  acct-group/1password
  gui-apps/1password

Use the full package atom, for example:

  eb -s acct-group/1password
$ echo $?
2
```

### Bez sieci

```bash
eb -s github-cli --offline
```

Wynik ma ten sam układ, ale bez wierszy `not synced` i `not configured` oraz bez `Newer upstream`. `eb` w ogóle nie łączy się z siecią.

Gdy sieć jest niedostępna bez `--offline`, `eb` wypisuje jedno ostrzeżenie na stderr i pokazuje dane lokalne:

```text
warning: ebuilds.info unavailable, showing local Portage tree only
```

### Lista repozytoriów

```text
$ eb --list-repos
NAME           PATH
gentoo         /var/db/repos/gentoo
gentstore      /var/db/repos/gentstore
guru           /var/db/repos/guru
hyproverlay    /var/db/repos/hyproverlay
overlay-nuda   /var/db/repos/overlay-nuda
```

Jeśli overlaya nie ma na tej liście, Portage go nie widzi i `eb` też nie pokaże jego ebuildów. Najpierw sprawdź `/etc/portage/repos.conf`.

## W skryptach

- **Wynik** (tabela, `--list-repos`) trafia na stdout.
- **Błędy, ostrzeżenia i lista niejednoznacznych nazw** trafiają na stderr.
- **Kolory** wyłączają się same po przekierowaniu wyjścia.
- **Kody wyjścia** opisuje [bledy.md](bledy.md).
- **Stała architektura:** do porównań między maszynami podawaj `--arch`.
- **Powtarzalny wynik:** podawaj `--offline`, żeby wynik zależał tylko od lokalnego drzewa.
