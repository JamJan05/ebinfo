# Errors and exit codes

*English | [Polski](errors.pl.md)*

## Exit codes

| Code | Meaning |
|---|---|
| `0` | success: the result was printed, also when an update is available or ebuilds.info was unavailable but the local data was enough |
| `1` | error: no such package, no `portage` module, bad arguments |
| `2` | ambiguous package name: several atoms match |
| `130` | interrupted with Ctrl+C, as in a shell (128 + SIGINT) |

By default `argparse` exits with code `2` on bad arguments. `eb` changes that to `1`, because code `2` is reserved for an ambiguous name.

## Streams

- **stdout:** the result (header, table, summary, the `Masks and keywords`, `Licenses`, `USE flags` and `Dependencies` sections, `--list-repos`, `--version`, `--help`).
- **stderr:** `error:` and `warning:` messages, the list of ambiguous names and the usage line on bad arguments.

## Messages

The English versions are listed below. Under a Polish locale (see [usage.md](usage.md#language)) the same messages are in Polish, e.g. `błąd: nie znaleziono pakietu 'nosuch'` instead of `error: package 'nosuch' was not found`; the exit codes and streams are the same.

All messages are short and start with `error:` or `warning:`.

| Message | When | Code |
|---|---|---|
| `error: package 'foo' was not found` | the name is not in the local tree and is not installed; if ebuilds.info was asked, it is not there either | `1` |
| `error: python module 'portage' not available (are you on Gentoo?)` | `portage` cannot be imported: the system is not Gentoo, or the venv lacks `--system-site-packages` | `1` |
| `error: ebuilds.info unavailable and local Portage tree has no ebuilds for dev-util/foo` | a full atom was given that does not exist locally, and ebuilds.info does not respond | `1` |
| `error: 'bad//name' is not a package name or category/name` | the argument is neither a package name nor a `category/name` atom | `1` |
| `error: unknown architecture 'bogus'` | `--arch` not listed in `profiles/arch.list` of the `gentoo` repository | `1` |
| `error: --all-repos needs ebuilds.info and cannot be combined with --offline` | both `--all-repos` and `--offline` were given | `1` |
| `error: a package is required (or --list-repos)` | neither a package nor `--list-repos` was given (preceded by the usage line) | `1` |
| `error: --list-repos takes no package, -u, -d, -m or -l` | `--list-repos` together with a package name, `-u`, `-d`, `-m` or `-l` | `1` |
| `warning: ebuilds.info unavailable, showing local Portage tree only` | a problem with ebuilds.info (details below); the program carries on | - |
| `Multiple packages found:` + a list | a bare name matches several packages | `2` |

The full output for an ambiguous name:

```text
Multiple packages found:

  acct-group/1password
  gui-apps/1password

Use the full package atom, for example:

  eb acct-group/1password
```

## Exceptional situations

| Situation | Behaviour |
|---|---|
| no network | a warning, then local data |
| timeout (10 s per request) | a warning, then local data |
| API unavailable (an HTTP error other than 404, e.g. 500, or 429 when the rate limit is exceeded) | a warning, then local data |
| malformed API response (invalid JSON or an unexpected structure) | a warning, then local data |
| no `httpx` module | treated like an unavailable API: a warning, then local data |
| 404 from the API | not an error: the overlay does not have this package, so there is nothing to add |
| no such package | `error: package '…' was not found`, code `1` |
| several matching packages | a list on stderr, code `2` |
| no installed version | not an error: `Installed: not installed` and `Status: not installed` |
| no `KEYWORDS` for the architecture | not an error: the version has the `unsupported` status |
| an ebuild with broken metadata | the row is skipped; Portage could not install it either |
| no `portage` module | `error: python module 'portage' not available (are you on Gentoo?)`, code `1` |
| Ctrl+C | exits without a traceback, code `130` |

The ebuilds.info warning appears at most once per run. After the first failure `eb` sends no more requests. If that leaves no data at all, the warning is followed by an error:

```text
warning: ebuilds.info unavailable, showing local Portage tree only
error: ebuilds.info unavailable and local Portage tree has no ebuilds for dev-util/foo
```

## Use in scripts

```bash
eb dev-util/github-cli --offline > /dev/null
case $? in
    0) echo "found" ;;
    2) echo "ambiguous name, use category/name" ;;
    130) echo "interrupted" ;;
    *) echo "error" ;;
esac
```

In fish:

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
