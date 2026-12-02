# Statusy

*[English](statuses.md) | Polski*

`eb` używa dwóch rodzajów statusu:

- **status wersji:** kolumna `STATUS`, osobno dla każdego ebuilda,
- **podsumowanie:** wiersze `Latest stable`, `Latest testing`, `Status` i `Update` na końcu wyniku, dla zainstalowanych wersji.

## Status wersji dla architektury

Status zależy wyłącznie od `KEYWORDS` ebuilda i wybranej architektury (`ARCH` z Portage albo `--arch`). Nigdy nie jest liczony globalnie dla wszystkich architektur.

Reguły są sprawdzane po kolei i wygrywa pierwsza pasująca. Poniżej przykład dla `amd64`:

1. **`live`**, gdy spełniony jest któryś warunek:
   - ostatni człon wersji składa się z samych dziewiątek, co najmniej czterech: `9999`, `99999999`, `3.15.9999`,
   - `PROPERTIES` ebuilda zawiera `live`.

   Ebuildy live mają zwykle puste `KEYWORDS`, co nie czyni ich `unsupported`.
2. **`stable`**: `KEYWORDS` zawiera `amd64`.
3. **`testing`**: `KEYWORDS` zawiera `~amd64`.
4. **`unsupported`**: wszystko inne, czyli `KEYWORDS` zawiera `-amd64` albo `-*`, nie ma ani `amd64`, ani `~amd64`, albo jest puste.

| `KEYWORDS` | Wersja | Status dla `amd64` |
|---|---|---|
| `amd64 arm64 ~loong ppc64 ~riscv` | 2.96.0 | `stable` |
| `~amd64 ~arm64 ~loong ~ppc64 ~riscv` | 2.100.0 | `testing` |
| `-* amd64 ~arm arm64` | 1.137.0 | `stable` (reguła 2 jest przed regułą 4) |
| `-* arm64` | 1.0 | `unsupported` |
| `~arm64 ~riscv` | 1.0 | `unsupported` |
| `-amd64 ~arm64` | 1.0 | `unsupported` |
| *(puste)* | 9999 | `live` |
| *(puste)* | 1.0 | `unsupported` |

### Czego status wersji nie uwzględnia

- **`ACCEPT_KEYWORDS` i `package.accept_keywords`:** wersja `~amd64` pozostaje `testing`, nawet jeśli ją odblokowałeś.
- **`package.mask`, `package.unmask` i maski z profilu:** statusu `masked` nie ma. Maski i to, co faktycznie widzi Portage, pokazuje osobno `-m` (zob. [usage.pl.md](usage.pl.md#maski-i-keywordy)).
- **Licencje (`ACCEPT_LICENSE`), flagi USE i zależności.** Licencje pokazuje osobno `-l`, flagi USE `-u`, a zależności `-d`, ale nie wpływają one na status.

Status opisuje ebuild, a nie to, czy Portage zgodzi się go zainstalować na tym systemie. To drugie pokazuje `eb PAKIET -m`.

### Wersje z ebuilds.info

Obowiązują te same reguły. API nie podaje `PROPERTIES`, więc wersję z ebuilds.info `eb` rozpoznaje jako live tylko po numerze wersji.

## Podsumowanie

Dla pakietu, który nie jest zainstalowany:

```text
Installed:      not installed
Latest stable:  2.96.0
Latest testing: 2.100.0
Status:         not installed
```

`Latest stable` i `Latest testing` są wtedy liczone ze wszystkich slotów razem.

Dla zainstalowanej wersji `eb` wypisuje `Latest stable` i `Latest testing` ze slotu tej wersji, a po nich dokładnie jeden z wariantów poniżej. Warunki są sprawdzane w tej kolejności:

| # | Sytuacja | Wynik |
|---|---|---|
| 1 | zainstalowana wersja jest live | `Status: live ebuild installed` |
| 2 | zainstalowanej wersji nie ma już w repozytorium, z którego ją zainstalowano | `Status: installed version no longer in tree`<br>+ `Update: X -> Y`, jeśli w tym slocie jest nowsza wersja stable |
| 3 | zainstalowana wersja ma status `testing`, a w slocie jest nowsza wersja testing lub stable | `Status: update available (testing)`<br>`Update: X -> Y` |
| 4 | zainstalowana wersja ma status `testing` i nie ma nic nowszego | `Status: up to date (testing)` |
| 5 | zainstalowana wersja ma status `stable` i jest starsza niż `Latest stable` w slocie | `Status: update available`<br>`Update: X -> Y` |
| 6 | zainstalowana wersja ma status `stable` i jest najnowszą stable w slocie | `Status: up to date` |
| 7 | zainstalowana wersja ma status `unsupported`, np. odblokowana przez `**` | `Status: update available (unsupported)` + `Update: X -> Y`, gdy w slocie jest nowsza stable lub testing; w przeciwnym razie `Status: up to date (unsupported)` |

### Szczegóły

- **Status zainstalowanej wersji** jest brany z `KEYWORDS` ebuilda, który jest teraz w drzewie, a nie z chwili instalacji. Jeśli zainstalowałeś wersję jako `~amd64`, a potem ją ustabilizowano, `eb` traktuje ją jako `stable`. Tylko w wariancie 2, gdy ebuilda już nie ma, `eb` korzysta z `KEYWORDS` zapisanych w `/var/db/pkg`.
- **„W drzewie”** oznacza tę samą wersję w tym samym repozytorium, z którego ją zainstalowano. Wersja zainstalowana z overlaya, której overlay już nie ma, jest „no longer in tree”, nawet jeśli taka sama wersja jest w `gentoo`.
- **Kandydaci do aktualizacji** to wyłącznie ebuildy z lokalnego drzewa, z tego samego slotu co zainstalowana wersja, bez ebuildów live. Wiersze `not synced` i `not configured` nigdy nie są proponowane jako `Update`, bo Portage nie może ich teraz zainstalować.
- **Wersje** są porównywane przez `portage.versions.vercmp`.
- **Kanał w nawiasie:** `(testing)` albo `(unsupported)` po `Status` to status zainstalowanej wersji; dla wersji `stable` nawiasu nie ma.
- **Kanał testing:** dla wersji z `~arch` aktualizacją jest także nowsza wersja **stable**, nie tylko testing. Specyfikacja mówi o „nowszej testing”, ale proponowanie `up to date (testing)`, gdy istnieje nowsza stabilna wersja, byłoby mylące. `Update` wskazuje najnowszą wersję stable lub testing w slocie.
- **Wariant 7** wykracza poza specyfikację. Dotyczy wersji zainstalowanych mimo braku słowa kluczowego dla architektury.
- **Zainstalowana wersja nowsza niż `Latest stable`** (możliwe np. przy wariancie 3 lub 7) nie jest traktowana jako aktualizacja wstecz. `eb` nigdy nie proponuje downgrade'u.

### Przykłady

Wersja stable, jest nowsza stable:

```text
Latest stable:  2.96.0
Latest testing: 2.100.0
Status:         update available
Update:         2.95.0 -> 2.96.0
```

Wersja testing, jest nowsza testing:

```text
Latest stable:  none
Latest testing: 1.94.121
Status:         update available (testing)
Update:         1.94.117 -> 1.94.121
```

Wersja usunięta z drzewa:

```text
Latest stable:  2.96.0
Latest testing: 2.100.0
Status:         installed version no longer in tree
Update:         2.92.0 -> 2.96.0
```

## Kilka slotów

Każda zainstalowana wersja, czyli każdy slot, jest oceniana osobno, na tle ebuildów z własnego slotu. `Latest stable` i `Latest testing` też są wtedy liczone dla każdego slotu osobno. Sloty są wypisywane od najnowszej zainstalowanej wersji:

```text
Installed:      3.14.7 (gentoo), 3.13.15 (gentoo)

Slot 3.14:
  Latest stable:  3.14.7
  Latest testing: none
  Status:         up to date

Slot 3.13:
  Latest stable:  3.13.15
  Latest testing: 3.13.16
  Status:         update available (testing)
  Update:         3.13.15 -> 3.13.16
```

Przy jednym zainstalowanym slocie wiersze nie mają nagłówka `Slot` ani wcięcia, a `Latest stable` i `Latest testing` dotyczą tylko slotu zainstalowanej wersji. Inne sloty widać w tabeli.

Dlatego `Latest` liczone ze wszystkich slotów razem pojawia się tylko dla pakietu, który nie jest zainstalowany. Porównywanie wersji między slotami bywa mylące: `dev-lang/python` ma wersje free-threading w slotach `3.13t` i `3.14t`, numerowane od `0.` (np. `0.3.14.7`), więc globalne `Latest testing` mogłoby pokazać `0.3.14.7` obok `Latest stable: 3.14.7`.

## Sloty i subsloty

`SLOT` zawiera czasem subslot, np. `0/3` dla `dev-libs/openssl`. `eb` porównuje i wyświetla tylko slot główny (`0`). Zmiana subslotu nie tworzy osobnego slotu, tylko wymusza przebudowę zależnych pakietów.
