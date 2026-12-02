# Architecture

*English | [Polski](architecture.pl.md)*

## Principles

- **An ordinary terminal command:** it prints its result and exits. There is no TUI, GUI, server, database, daemon, systemd service, configuration file or cache.
- **Data sources:** the main data comes from the local Portage. ebuilds.info only supplements it and never overrides it.
- **Simple code:** script-like, without needless layers of abstraction.
- **Languages:** the program's messages are in English or, under a Polish locale, in Polish (`messages.py`); the documentation is in English and in Polish (the `*.pl.md` files).

## Structure

```text
eb/
  __init__.py     program version
  __main__.py     python -m eb
  messages.py     Polish translation of the messages and language choice from the locale
  cli.py          arguments, name resolution, building the table, statuses, output,
                  the mask, licence, USE flag and dependency sections
  api.py          ebuilds.info client (httpx)
  local.py        reading from Portage: repositories, ebuilds, installed versions,
                  version ordering, KEYWORDS status, USE flags with descriptions,
                  dependencies, Portage's verdict on version visibility, licences
tests/
  test_eb.py      unittest tests: statuses, sorting, summary, output,
                  USE flags, dependencies, masks, licences, arguments
pyproject.toml    package metadata and the command eb = "eb.cli:main"
README.md         in English; README.pl.md in Polish
docs/             documentation in English (*.md) and in Polish (*.pl.md)
```

Dependencies between the modules:

```text
cli.py  -->  local.py  -->  portage (system module)
   |            ^
   v            |
api.py  --------+          (shared ebuild type)
   |
   v
httpx
```

- **`local.py`** does not use the network.
- **`api.py`** does not use Portage, apart from the shared data type.
- **`httpx`** is imported only on the first request, so `--offline` and `--list-repos` do not load it.

## Data model

**Ebuild**, whether from the local tree, from the installed-package database or from ebuilds.info:

| Field | Description |
|---|---|
| version | with the revision, e.g. `2.96.0-r1` |
| slot | without the subslot |
| `KEYWORDS` | an empty string when there are none |
| repository | the name of the repository or overlay |
| `PROPERTIES` | from Portage only; always empty from the API |

**A table row** is an ebuild together with:

- **the status** for the architecture,
- **the source:** the local tree, an installed version without an ebuild, or ebuilds.info,
- **the value of the `INFO` column.**

**USE flag** (only with `-u`): the name, whether it is enabled, whether it is forced or masked by the profile, its state in the installed version of this slot (or none), the description and the `USE_EXPAND` group (empty for an ordinary flag). **A USE report** is the ebuild the flags belong to, an "installed only, no ebuild" marker and the list of flags.

**Dependency** (only with `-d`): the atom with USE conditionals expanded, the letters of the variables it comes from (`B`, `D`, `R`, `P`, `I` for `BDEPEND`... `IDEPEND`; the output merges them into `build`, `run`, `install`), the installed versions that satisfy the atom, all installed versions of that package, whether it is a blocker, and the number of its `||` group (or none). **A dependency report** is the ebuild, the same marker and the list of dependencies (or no list, when the dependency string cannot be parsed).

**Visibility** (only with `-m`): the ebuild, whether Portage sees it, the list of reasons (kind, text, mask file), the keywords accepted in `package.accept_keywords` and whether it is unmasked. **A mask report** is the architecture, `ACCEPT_KEYWORDS` and the visibility list for every ebuild in the tree.

**Licence** (only with `-l`): the ebuild, `LICENSE` reduced to the USE flags, the licences not accepted and the licences accepted through `package.license`. **A licence report** is `ACCEPT_LICENSE`, the list for every ebuild and the list of all named licences with their groups and file path.

**Target** (`Target` in `local.py`) is the shared starting point of both reports: the chosen ebuild, the database it comes from (the tree or the installed packages) and the USE flags in effect for it.

## The flow of `eb PACKAGE`

1. **Language:** from `LANGUAGE`, `LC_ALL`, `LC_MESSAGES` or `LANG`; every message goes through `messages.t()`, which returns the text unchanged for English.
2. **Arguments:** a package or `--list-repos` is required. `--all-repos` with `--offline` is an error.
3. **The `portage` module:** if it is missing, an error.
4. **The package argument:** has to be a name or a `category/name` atom.
5. **Architecture:** `ARCH` from Portage or `--arch`, checked against `profiles/arch.list`.
6. **Name to atom:** locally first (`cp_list()` for every category in the tree, plus `cp_all()` of the installed packages). A full atom that is not in the tree is passed on if the network is allowed. A bare name with `--all-repos` is looked up through `/search`. Several matches give a list and code `2`.
7. **Installed versions:** from `vartree`.
8. **Available ebuilds:** from `porttree`, separately from each repository, each with its status.
9. **Installed versions without an ebuild** in their repository become `installed (no longer in tree)` rows.
10. **ebuilds.info** (without `--offline`): versions that are not available locally, as `not synced` or `not configured`. Details in [data-sources.md](data-sources.md).
11. **No rows at all** is an error.
12. **Sorting:** live, version descending, the local source before ebuilds.info, repository.
13. **Output:** header, table, summary: `Installed`, optionally `Newer upstream`, then `Latest stable`, `Latest testing`, `Status` and `Update`, separately for each slot when there are several.
14. **USE flags** (only with `-u`): the ebuild chosen the way `emerge` would, its `IUSE` evaluated by a copy of the Portage configuration, compared with the installed version of this slot and described from `metadata.xml` and `profiles/`. Details in [usage.md](usage.md#use-flags) and [data-sources.md](data-sources.md#use-flags--u-and-dependencies--d).
15. **Dependencies** (only with `-d`): the `*DEPEND` strings of the same ebuild reduced by `use_reduce` to the flags in effect, each atom checked in `vartree`. Details in [usage.md](usage.md#dependencies).
16. **Masks and keywords** (only with `-m`, printed before `-u` and `-d`): Portage's verdict for every ebuild in the tree, with the mask comment and the user entries that unlocked it. Details in [usage.md](usage.md#masks-and-keywords).
17. **Licences** (only with `-l`, after `-m`): the `LICENSE` of every ebuild under its USE flags, the `ACCEPT_LICENSE` and `package.license` evaluation, and then the groups and file of each licence. Details in [usage.md](usage.md#licences).

## Tests

The tests in `tests/` do not read the Portage tree or `/var/db/pkg` and do not use the network. The functions in `local.py` that reach into Portage are replaced with fake data. Only the `portage.versions` (version comparison) and `portage.dep` (atoms) modules are needed, so the tests run on any Gentoo:

```bash
python -m unittest        # or: python -m pytest, if it is installed
```

## Design decisions

The points below refine the specification or follow from it. Each has a rationale.

1. **Available versions through `cp_list()`, not `match()`.**
   `porttree.match(cp)` returns only the versions visible under the current `ACCEPT_KEYWORDS` and masks. For `dev-util/github-cli` it returned just `2.96.0`, although the tree also has `2.98.0`, `2.100.0` and `9999`. `cp_list(cp)` returns all ebuilds. It returns the same version from two repositories twice, and each entry has its own `repo` attribute, so each repository gets a separate row.

2. **Name to atom through `cp_all()` and an exact name comparison, not `portage.dep_expand`.**
   `dep_expand("1password")` silently returns `gui-apps/1password`, although the tree also has `acct-group/1password`. Doing the comparison ourselves makes it possible to list all matches. Installed packages are searched too (`vartree.cp_all()`), so that a package removed from every repository can still be found by name.

3. **The default API request always uses `overlay=gentoo`.**
   Without the `overlay` parameter the API picks the overlay itself. When the package is not in `gentoo`, it returns an arbitrary overlay that has it. Silently comparing the local `gentoo` with someone else's overlay would give a false `not synced`.

4. **`historic` ebuilds from the API are skipped.**
   These are versions already removed from the repository. They cannot be installed, and in the table they would pass for "not synced" versions.

5. **`not synced` only for versions no older than the oldest local version from that repository.**
   The index sometimes lags behind the local sync. A version that is missing locally but is older than everything left locally is almost certainly a version already removed, not a missing one. A new version from an older branch (e.g. a 3.0.x fix next to 3.5.x) is still above the oldest local one, so it is shown. When there is no local version from that repository at all, all of them are shown.

6. **With `--all-repos`, `not synced` also for other configured overlays.**
   The specification speaks of `not synced` for `gentoo` in the default mode and of `not configured` for `--all-repos`. Since `--all-repos` fetches data for every overlay that has the package anyway, overlays configured locally (e.g. `guru`) are judged the same way as `gentoo`.

7. **The testing channel also offers a newer stable version.**
   See [statuses.md](statuses.md#details).

8. **The `unsupported` status of an installed version has its own summary variant.**
   The specification does not foresee this situation, yet it happens when a version is unlocked with `**`.

9. **The status of the installed version comes from the current `KEYWORDS` in the tree.**
   Stabilisation changes `KEYWORDS` after installation, while the record in `/var/db/pkg` stays old.

10. **Comparisons ignore the subslot.**
    `0/3` and `0/4` are the same slot as far as updates go.

11. **Live is also recognised by `x.y.9999`.**
    Gentoo gives branch live ebuilds numbers such as `3.15.9999` (`dev-lang/python`) or `3.0.9999` (`dev-libs/openssl`).

12. **Argument errors exit with code `1`.**
    `argparse` would use `2`, which is reserved for an ambiguous name.

13. **The list of ambiguous names goes to stderr.**
    It is not a result, and a script reading stdout should not process it.

14. **`--all-repos` together with `--offline` is an error**, not a silent drop of one of the options.

15. **`--arch` is checked against `profiles/arch.list`.**
    Otherwise a typo (`amd46`) would give nothing but `unsupported` with no hint. When the file cannot be read, the value is accepted unchecked.

16. **Searching ebuilds.info uses at most 4 pages of 250 results.**
    `/search` is full-text (92 results for `github-cli`), and the API limit is 60 requests per minute.

17. **No more requests after the first API error.**
    One warning instead of a series of timeouts of 10 seconds each.

18. **USE flags only on request (`-u`) and only for one ebuild.**
    Computing the state of the flags requires copying the Portage configuration and calling `setcpv()`, which would be a needless cost for just printing versions. The ebuild shown is the one `emerge` would pick now, because its flags are the ones that matter for the next installation; the version table is right there, so it is clear which version is meant.

19. **`-s` is a switch without a value.**
    As `-s PACKAGE` it swallowed the letter after it in a bundle such as `-usd` (`-s d`, i.e. the package "d"), so `-usd` behaved differently from `-dus`. The package is always positional, and `-s` does nothing and exists only so that the old `eb -s PACKAGE` keeps working.

20. **Flag colours as in `emerge`: red for enabled, blue for disabled.**
    A Gentoo user knows this notation from `emerge -pv`. The blue is bright (`94`), because the ordinary `34` can be unreadable on a dark background. `USE_EXPAND_HIDDEN` groups are skipped for the same reason as in `emerge`: they are flags forced by the profile that only clutter the list.

21. **Dependencies only for the USE flags in effect, without recursion.**
    The full string with `flag? ( ... )` conditionals is unreadable and mostly does not apply to this system, and resolving dependencies recursively is the job of `emerge`. `eb` shows one level: what this ebuild requires and whether it is installed. One atom in several `*DEPEND` variables gives one row, because the `DEPEND` and `RDEPEND` lists of a typical package almost overlap. The five variables are merged into three words (`build`, `run`, `install`): the first version, with the letters `BDRPI` in fixed positions and a legend, looked like a misaligned column and needed explaining, and the difference between `BDEPEND` and `DEPEND` matters only when cross-compiling.

22. **`-m` asks Portage for the verdict instead of computing it itself.**
    The visibility rules (profile, `ACCEPT_KEYWORDS`, `package.accept_keywords` with `**` and `~*`, `package.mask` from the profile, the repository and the user, `package.unmask`, licences, EAPI) are complex and change between Portage versions. `_getmaskingstatus` is the same function `emerge` uses, so `eb` never says anything different from `emerge`. The `STATUS` column in the version table remains a pure evaluation of `KEYWORDS`, also for `--arch`; `-m` describes this system.

23. **`-l` is a separate section, although `-m` also reports a licence that is not accepted.**
    `-m` answers the question "why is this version not visible" and mentions a licence only when it blocks. `-l` answers "under what terms is this program available": it shows the licences of accepted versions too, the groups and where to read the text. The second table lists each licence once, because in a package with twenty versions the same names would repeat in every row.

24. **Translation with our own dictionary, not gettext.**
    A few dozen messages and one additional language do not justify `.po`/`.mo` files and a compilation step at installation. The English text is the key, so a missing translation means the English text, never an empty one. The words of `argparse` itself ("usage:", "options:", "show this help message and exit") go through the same dictionary by replacing `argparse._`. Statuses and internal values (`stable`, `installed`, `tree`) remain English in the code and tests; only the output is translated.

## What `eb` deliberately does not do

- **There is no `masked` status in the version table:** `STATUS` evaluates `KEYWORDS` alone. Masks and what Portage really sees are shown only by `-m`, and licences by `-l`.
- **It does not take `ACCEPT_KEYWORDS` into account** for an ebuild's status.
- **It does not show version history.** USE flags (`-u`) and dependencies (`-d`) are shown only for the ebuild `emerge` would pick now, without explaining where the state of each flag comes from (`make.conf`, `package.use`, the profile) and without resolving dependencies recursively.
- **It does not keep API responses** between runs.
- **It does not install or update packages** and does not run `emerge`.
- **It does not support version operators** in the package argument (`>=`, `=`).
