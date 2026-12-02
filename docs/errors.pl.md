# Błędy i kody wyjścia

*[English](errors.md) | Polski*

## Kody wyjścia

| Kod | Znaczenie |
|---|---|
| `0` | sukces: wynik został wypisany, także gdy jest dostępna aktualizacja albo ebuilds.info było niedostępne, ale wystarczyły dane lokalne |
| `1` | błąd: brak pakietu, brak modułu `portage`, złe argumenty |
| `2` | niejednoznaczna nazwa pakietu: pasuje kilka atomów |
| `130` | przerwanie przez Ctrl+C, jak w powłoce (128 + SIGINT) |

`argparse` domyślnie kończy z kodem `2` przy złych argumentach. `eb` zmienia to na `1`, bo kod `2` jest zarezerwowany dla niejednoznacznej nazwy.

## Strumienie

- **stdout:** wynik (nagłówek, tabela, podsumowanie, sekcje `Masks and keywords`, `Licenses`, `USE flags` i `Dependencies`, `--list-repos`, `--version`, `--help`).
- **stderr:** komunikaty `error:` i `warning:`, lista niejednoznacznych nazw oraz skrót składni przy złych argumentach.

## Komunikaty

Poniżej wersje angielskie. Przy polskiej lokalizacji (zob. [usage.pl.md](usage.pl.md#język)) te same komunikaty są po polsku, np. `błąd: nie znaleziono pakietu 'nosuch'` zamiast `error: package 'nosuch' was not found`; kody wyjścia i strumienie są te same.

Wszystkie komunikaty są krótkie, po angielsku i zaczynają się od `error:` albo `warning:`.

| Komunikat | Kiedy | Kod |
|---|---|---|
| `error: package 'foo' was not found` | nazwy nie ma w lokalnym drzewie ani nie jest zainstalowana; jeśli pytano ebuilds.info, tam też jej nie ma | `1` |
| `error: python module 'portage' not available (are you on Gentoo?)` | nie da się zaimportować `portage`: system to nie Gentoo albo venv bez `--system-site-packages` | `1` |
| `error: ebuilds.info unavailable and local Portage tree has no ebuilds for dev-util/foo` | podano pełny atom, którego nie ma lokalnie, a ebuilds.info nie odpowiada | `1` |
| `error: 'bad//name' is not a package name or category/name` | zapis nie jest ani nazwą pakietu, ani atomem `kategoria/nazwa` | `1` |
| `error: unknown architecture 'bogus'` | `--arch` spoza `profiles/arch.list` repozytorium `gentoo` | `1` |
| `error: --all-repos needs ebuilds.info and cannot be combined with --offline` | podano jednocześnie `--all-repos` i `--offline` | `1` |
| `error: a package is required (or --list-repos)` | nie podano ani pakietu, ani `--list-repos` (poprzedzone skrótem składni) | `1` |
| `error: --list-repos takes no package, -u, -d, -m or -l` | `--list-repos` razem z nazwą pakietu, `-u`, `-d`, `-m` albo `-l` | `1` |
| `warning: ebuilds.info unavailable, showing local Portage tree only` | problem z ebuilds.info (szczegóły niżej); program działa dalej | - |
| `Multiple packages found:` + lista | sama nazwa pasuje do kilku pakietów | `2` |

Pełny wydruk przy niejednoznacznej nazwie:

```text
Multiple packages found:

  acct-group/1password
  gui-apps/1password

Use the full package atom, for example:

  eb acct-group/1password
```

## Sytuacje wyjątkowe

| Sytuacja | Zachowanie |
|---|---|
| brak sieci | ostrzeżenie, dalej dane lokalne |
| przekroczony czas (10 s na zapytanie) | ostrzeżenie, dalej dane lokalne |
| API niedostępne (błąd HTTP inny niż 404, np. 500 albo 429 przy przekroczeniu limitu) | ostrzeżenie, dalej dane lokalne |
| błędna odpowiedź API (niepoprawny JSON albo nieoczekiwana struktura) | ostrzeżenie, dalej dane lokalne |
| brak modułu `httpx` | traktowane jak niedostępne API: ostrzeżenie, dalej dane lokalne |
| 404 z API | nie błąd: overlay nie ma tego pakietu, więc nie ma czego dodać |
| brak pakietu | `error: package '…' was not found`, kod `1` |
| kilka pasujących pakietów | lista na stderr, kod `2` |
| brak zainstalowanej wersji | nie błąd: `Installed: not installed` i `Status: not installed` |
| brak `KEYWORDS` dla architektury | nie błąd: wersja ma status `unsupported` |
| ebuild z uszkodzonymi metadanymi | wiersz jest pomijany; Portage też nie mógłby go zainstalować |
| brak modułu `portage` | `error: python module 'portage' not available (are you on Gentoo?)`, kod `1` |
| Ctrl+C | koniec bez śladu stosu, kod `130` |

Ostrzeżenie o ebuilds.info pojawia się najwyżej raz na uruchomienie. Po pierwszym niepowodzeniu `eb` nie wysyła już kolejnych zapytań. Jeśli przez to nie ma żadnych danych, po ostrzeżeniu pojawia się jeszcze błąd:

```text
warning: ebuilds.info unavailable, showing local Portage tree only
error: ebuilds.info unavailable and local Portage tree has no ebuilds for dev-util/foo
```

## Użycie w skryptach

```bash
eb dev-util/github-cli --offline > /dev/null
case $? in
    0) echo "found" ;;
    2) echo "ambiguous name, use category/name" ;;
    130) echo "interrupted" ;;
    *) echo "error" ;;
esac
```

W fish:

```fish
eb dev-util/github-cli --offline > /dev/null
switch $status
    case 0
        echo found
    case 2
        echo "ambiguous name, use category/name"
    case '*'
        echo error
end
```
