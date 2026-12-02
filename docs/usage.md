# Usage

*English | [Polski](usage.pl.md)*

## Syntax

```text
eb PACKAGE [-u] [-d] [-m] [-l] [--arch ARCH] [--all-repos | --offline]
eb --list-repos
eb --version
eb --help
```

## Options

| Option | Meaning |
|---|---|
| `PACKAGE` | the package to check: a bare name (`github-cli`) or a full atom (`dev-util/github-cli`) |
| `-s`, `--search` | does nothing; kept so that the older `eb -s PACKAGE` invocation keeps working. It takes no value, so it can be bundled with other letters in any order: `-usd`, `-dus`, `-sud` |
| `-u`, `--use` | also shows the package's USE flags below the summary, see [USE flags](#use-flags) |
| `-d`, `--deps` | also shows the package's dependencies below the summary, see [Dependencies](#dependencies) |
| `-m`, `--masks` | also shows, below the summary, why each version is visible to Portage or not, see [Masks and keywords](#masks-and-keywords) |
| `-l`, `--licenses` | also shows, below the summary, the licences of every version and whether they are accepted, see [Licences](#licences) |
| `--arch ARCH` | the architecture `KEYWORDS` are judged for; by default `ARCH` from Portage (`portage.settings["ARCH"]`) |
| `--all-repos` | also shows versions from overlays known to ebuilds.info that you do not have configured |
| `--offline` | does not use the network; the local Portage tree only |
| `--list-repos` | prints the repositories configured in Portage (name and path) |
| `-V`, `--version` | prints the program version |
| `-h`, `--help` | prints the help |

Rules for combining options:

- **`PACKAGE` or `--list-repos`:** one of them is required, both at once is an error. `--list-repos` with `-u`, `-d`, `-m` or `-l` is an error too.
- **`--all-repos` with `--offline`:** an error, because `--all-repos` needs ebuilds.info.
- **`--arch`:** accepts the names from `profiles/arch.list` of the `gentoo` repository, e.g. `amd64`, `arm64`, `riscv`. An unknown name ends with an error.

## How to specify a package

**A full atom** `category/name` is always unambiguous and works best in scripts.

**A bare name** is looked up in all configured repositories and among the installed packages. This way you also find a package that has disappeared from every repository but is still installed. The name has to match exactly, case-sensitively, with no substring matching:

- **one package:** `eb` shows it,
- **several packages:** `eb` prints their list and exits with code `2` (example below),
- **no package:** an error. With `--all-repos` `eb` additionally looks the name up in ebuilds.info.

**A full atom that is not in the local tree:** without `--offline` `eb` asks ebuilds.info about that package in `gentoo`, and with `--all-repos` in all overlays. This makes packages added after the last sync visible.

`eb` always shows all versions of a package. A version or an operator in the argument (`=dev-util/github-cli-2.96.0`, `>=...`) is not supported.

## Output format

The output always has the same layout:

```text
$ eb github-cli

dev-util/github-cli (amd64)                  <- atom and architecture (from Portage or --arch)

  VERSION  SLOT  STATUS   REPOSITORY  INFO   <- table of all ebuilds
  9999     0     live     gentoo
  2.100.0  0     testing  gentoo
  2.98.0   0     testing  gentoo
* 2.96.0   0     stable   gentoo      installed   <- * marks an installed row

Installed:      2.96.0 (gentoo)              <- installed versions
Latest stable:  2.96.0                       <- newest stable for the architecture
Latest testing: 2.100.0                      <- newest testing for the architecture
Status:         up to date                   <- whether there is an update
```

The output consists of three parts: the header, the table and the summary. The summary is `Installed`, optionally `Newer upstream`, and then `Latest stable`, `Latest testing`, `Status` and optionally `Update`. The values are aligned to one column.

### The `Installed` row

Shows all installed versions of the package, newest first, in the format `version (repository)`. The repository is the one the version was installed from (as recorded in `/var/db/pkg`). With several slots the versions are separated by commas:

```text
Installed:      3.14.7 (gentoo), 3.13.15 (gentoo)
```

When the package is not installed:

```text
Installed:      not installed
```

### Table columns

| Column | Contents |
|---|---|
| `VERSION` | the ebuild's version including the revision, e.g. `3.11.15-r1` |
| `SLOT` | the slot without the subslot: `0/3` is displayed as `0` |
| `STATUS` | `live`, `stable`, `testing` or `unsupported`, see [statuses.md](statuses.md) |
| `REPOSITORY` | the repository this ebuild is in |
| `INFO` | additional information about the row, or an empty field (table below) |

The same version in several repositories (e.g. `gentoo` and an overlay) gives a separate row for each of them.

Installed rows start with a `*` character, also without colours. The column widths depend on the longest value, so the table for `dev-lang/python` is wider than for `github-cli`.

### Values in the `INFO` column

| Value | Meaning |
|---|---|
| *(empty)* | the ebuild is in the local tree and is not installed |
| `installed` | this version from this repository is installed |
| `installed (no longer in tree)` | the version is installed, but the repository it comes from no longer has it |
| `not synced` | ebuilds.info knows this version in a repository you have configured, but your local copy does not have it yet; `emerge --sync` will help |
| `not configured` | a version from an overlay you do not have configured (only with `--all-repos`); it cannot be installed without adding the overlay |

### Row order

1. Live ebuilds at the top.
2. The remaining versions in descending Gentoo version order (`portage.versions.vercmp`), not alphabetically. So `2.100.0` is above `2.98.0`, `1.0_rc1` below `1.0`, and `1.0-r1` above `1.0`.
3. For the same version, rows from the local tree first, then from ebuilds.info. In both groups the rows are ordered alphabetically by repository, case-insensitively.

### `Latest stable` and `Latest testing`

The newest `stable` and the newest `testing` version for the selected architecture, excluding live ebuilds. Only ebuilds from the local tree are considered, that is the ones Portage can install. When no version has the given status, `none` is displayed.

For an installed package only the ebuilds from the slot of the installed version count, and with several slots the rows appear separately in each `Slot` block. For a package that is not installed, all slots are counted together. Details in [statuses.md](statuses.md#several-slots).

### `Newer upstream`

An optional row below `Installed`:

```text
Newer upstream: 2.99.0 (gentoo, not synced)
```

It appears when ebuilds.info knows a version newer than the newest version in the local tree (excluding live). It is purely informational: it changes neither `Latest stable`, `Latest testing` nor the status.

### Summary

The last rows are `Status` and, when there is an update, `Update`. The rules are described in [statuses.md](statuses.md). Examples:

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

## Masks and keywords

With `-m`, right below the summary (before the `-u` and `-d` sections), a table appears with Portage's verdict for every ebuild in the local tree:

```text
$ eb games-util/protonplus -m --offline
...
Masks and keywords of games-util/protonplus (ACCEPT_KEYWORDS: amd64):

  VERSION  REPOSITORY    KEYWORDS  VISIBLE  NOTE
  9999     overlay-nuda  (none)    yes      ** accepted in package.accept_keywords
  0.6.4    overlay-nuda  ~amd64    no       testing keyword ~amd64
  0.5.19   guru          ~amd64    no       testing keyword ~amd64
```

### What `VISIBLE` means

`yes`: `emerge` can pick this version. `no`: it will not consider it, and `NOTE` says why. This is a verdict for **this system**: what counts is the profile, `ACCEPT_KEYWORDS`, `ACCEPT_LICENSE` and everything in `/etc/portage` (`package.accept_keywords`, `package.mask`, `package.unmask`, `package.license`). Unlike the `STATUS` column in the version table, `--arch` has no effect here: keywords are judged for the architecture `eb` is running on.

A version can be visible and still not be picked by `emerge`, because it is older than another visible one or its dependencies cannot be satisfied. `eb` shows one ebuild at a time, without resolving dependencies.

### Values in the `NOTE` column

| Value | Meaning |
|---|---|
| *(empty)* | visible without any unlocking |
| `~amd64 accepted in package.accept_keywords` | visible because an entry in `/etc/portage/package.accept_keywords` accepts this keyword; `**` means accepting a version without keywords |
| `unmasked in package.unmask` | it is in `package.mask`, but an entry in `/etc/portage/package.unmask` unlocked it |
| `testing keyword ~amd64` | it has only a testing keyword, and `ACCEPT_KEYWORDS` accepts stable ones; to unlock: `package.accept_keywords` |
| `no keyword for amd64` | it has no keyword for this architecture at all (e.g. a live ebuild); to unlock: `**` in `package.accept_keywords` |
| `keyword -amd64` | the ebuild excludes this architecture (`-amd64` or `-*`) |
| `masked in gentoo::profiles/package.mask` | masked; the repository name and the file, and below the row the comment of the mask's author (usually the reason and a bug number); to unlock: `package.unmask` |
| `masked in /etc/portage/package.mask/...` | masked by you |
| `license EULA not accepted` | a licence outside `ACCEPT_LICENSE`; to unlock: `package.license` |
| `EAPI 9 not supported` | your Portage does not know this EAPI; updating `sys-apps/portage` will help |

Several reasons at once are separated by a semicolon. The mask comment is printed verbatim, with `#` at the start of each line, dimmed in a terminal.

### The `KEYWORDS` column

The full contents of the ebuild's `KEYWORDS`, `(none)` when empty. The keyword of your architecture is coloured: `amd64` green, `~amd64` yellow, `-amd64` and `-*` red. The other architectures stay uncoloured.

### Which versions

Only ebuilds from the local tree, in the same order as the version table (live, then descending). Versions known only from ebuilds.info and versions installed without an ebuild have nothing to judge. When the package has no ebuild in the tree at all:

```text
Masks:          no ebuild in the local tree
```

## Licences

With `-l`, below the summary (after `-m`, before `-u` and `-d`), two tables appear:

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

### The first table: every version

| Column | Contents |
|---|---|
| `LICENSE` | the ebuild's `LICENSE` after expanding the `flag? ( ... )` conditionals according to the USE flags in effect for that version; a `\|\| ( A B )` group is written as `(A \| B)`, repetitions are dropped, `(none)` when empty |
| `ACCEPTED` | `yes` when `ACCEPT_LICENSE` together with `package.license` accept all licences of that version; otherwise `no`, and Portage will not install it without a configuration change |
| `NOTE` | `X not accepted` for every licence that is not accepted; `X accepted in package.license` when an entry in `/etc/portage/package.license` accepts it for that version |

The evaluation is the same one `emerge` performs (`LicenseManager.getMissingLicenses`), so `no` here means `masked by: X license(s)` there. To unlock: a `category/name X` entry in `/etc/portage/package.license`.

### The second table: every licence

All licence names from the first table, alphabetically, each once:

| Column | Contents |
|---|---|
| `GROUPS` | the groups from `profiles/license_groups` in which the licence is listed directly, e.g. `@GPL-COMPATIBLE`; `(none)` for licences outside any group (typically EULAs) |
| `FILE` | the full path to the licence text: `licenses/NAME` in the ebuild's repository, and if the overlay does not have it, in any configured one; `(no file)` when it is nowhere |

The umbrella groups (`@FREE`, `@FREE-SOFTWARE`, `@FSF-APPROVED`, `@OSI-APPROVED`) contain other groups rather than individual licences, so they rarely appear in `GROUPS`; whether a licence falls under `@FREE` is told by the `ACCEPTED` column.

When the package has no ebuild in the tree:

```text
Licenses:       no ebuild in the local tree
```

## USE flags

With `-u` one more section appears below the summary:

```text
$ eb dev-lang/python -u --offline
...
Status:         up to date

USE flags of 3.14.7 (gentoo):                <- the ebuild emerge would pick now

    + ensurepip         Install the ensurepip module that uses bundled wheels to
                        bootstrap pip and setuptools
    + gdbm              Add support for sys-libs/gdbm (GNU database libraries)
    + ssl               Add support for SSL/TLS connections
    - bluetooth         Build Bluetooth protocol support in socket module
  (-) jit               Enable experimental Just-In-Time compilation support.
    - tk*               Add support for Tk GUI toolkit

  LLVM_SLOT                                  <- a USE_EXPAND group
    + 19                Use LLVM 19.

  + enabled   - disabled   (-) masked   * differs from the installed build
```

### Which version the flags belong to

The one `emerge` would install now (`bestmatch-visible` from Portage, i.e. taking `ACCEPT_KEYWORDS` and masks into account). When no version is visible, the newest one in the tree is taken. When the package is no longer in any repository but is installed, the flags recorded at installation are shown (`installed, no longer in tree`). The section header always says which version is meant.

The state of each flag is what follows from the current configuration: the profile, `make.conf`, `package.use` and the `USE` variable from the environment. So it is the same as what `emerge -pv` would show.

### Notation

| Notation | Meaning |
|---|---|
| `+ flag` | enabled |
| `- flag` | disabled |
| `(+) flag` | permanently enabled by the profile (`use.force`); it cannot be disabled |
| `(-) flag` | masked by the profile (`use.mask`); it cannot be enabled |
| `flag*` | a state different from the installed version of the same slot; the package needs a rebuild for this to take effect |

The legend at the end of the section lists only the markers that occurred. When the package is not installed, there is never an asterisk.

### Order and groups

Ordinary flags first: enabled, then disabled, alphabetically within both groups. Then every `USE_EXPAND` group (`PYTHON_TARGETS`, `LLVM_SLOT`, `ABI_X86`, `VIDEO_CARDS`...) under its own header, with the values without the prefix: `python_targets_python3_14` is `python3_14` in the `PYTHON_TARGETS` group. Groups from `USE_EXPAND_HIDDEN` (`KERNEL`, `ELIBC`, `ABI_MIPS`...) are skipped, as in `emerge`.

### Descriptions

A flag's description comes, in this order, from:

1. the package's `metadata.xml` (a local, package-specific description),
2. `profiles/desc/GROUP.desc` for `USE_EXPAND` flags,
3. `profiles/use.desc` (the global description).

The files from `profiles/` are read from all configured repositories, in Portage's order. A flag with no description at all has an empty field. In a terminal the descriptions are wrapped to the window width; when redirected to a file or a pipe each description is on one line.

### A package without flags or without an ebuild

```text
USE flags:      none for 2.96.0 (gentoo)
```

```text
USE flags:      no ebuild in the local tree and not installed
```

The second case is a package known only from ebuilds.info (`not synced`, `not configured`): Portage does not have its ebuild, so it cannot compute the flags.

## Dependencies

With `-d`, below the summary (and below the USE flags, if `-u` was given too), a dependency table appears:

```text
$ eb dev-lang/python -d --offline
...
Status:         up to date

Dependencies of 3.14.7 (gentoo):             <- the same ebuild as with -u

  ATOM                                 NEEDED      INSTALLED
  app-arch/bzip2:=                     build, run  1.0.8-r5
  any of:                                          <- a || ( ... ) group: one of them is enough
    >=dev-build/autoconf-2.73:2.73     build       2.72-r7 (does not match)
    >=dev-build/autoconf-2.72-r1:2.72  build       2.72-r7
  dev-libs/libffi:=                    build, run  3.5.2
  dev-python/ensurepip-pip             run         not installed
  sys-libs/gdbm:=[berkdb]              build, run  1.26
  virtual/pkgconfig                    build       3
  !<sys-apps/shadow-4.7-r2             blocker     none      <- a blocker
```

### Which version and which flags they belong to

The same ebuild as `-u`: the one `emerge` would install now, or the record of the installed version when the ebuild is gone. The `flag? ( ... )` conditionals are expanded according to the USE flags in effect for that ebuild, and conditional USE dependencies in atoms (`[ssl?]`) are converted to plain ones (`[ssl]`). Dependencies that do not apply under these flags are not shown. If you want to see them, change the flags (e.g. `USE="tk" eb dev-lang/python -d`).

### Columns

| Column | Contents |
|---|---|
| `ATOM` | the dependency as written in the ebuild: with the version operator, slot and USE flags |
| `NEEDED` | what the dependency is needed for (table below) |
| `INSTALLED` | what is installed for this dependency (table further down) |

| Value | Ebuild variables | Meaning |
|---|---|---|
| `build` | `BDEPEND`, `DEPEND` | needed to build the package: tools, libraries, headers |
| `run` | `RDEPEND`, `PDEPEND` | needed for the package to run (`PDEPEND` may be installed only after it) |
| `install` | `IDEPEND` | needed during installation, e.g. in `pkg_postinst` |
| `blocker` | an atom with `!` | a package that cannot be installed together with this one |

The same atom in several variables is one row with several words: `build, run` is a dependency for both building and running. `eb` does not show the distinction between `BDEPEND` and `DEPEND`, or between `RDEPEND` and `PDEPEND`; whoever needs it can look into the ebuild.

### Values in the `INSTALLED` column

| Value | Meaning | Colour |
|---|---|---|
| `1.0.8-r5` | an installed version that satisfies the atom (with several slots, several versions separated by commas) | cyan |
| `2.72-r7 (does not match)` | the package is installed, but in a version, slot or with USE flags that do not satisfy the atom | yellow |
| `not installed` | the package is not there | red |
| `none` | a blocker: nothing that would be in its way is installed | none |
| `1.3 (blocked)` | a blocker: an installed version this ebuild does not tolerate | yellow |

In an `any of:` group it is enough for one row to be satisfied. The other unsatisfied ones are then dimmed rather than yellow or red. When none is satisfied, all are coloured normally.

The check is done with `vartree.match(atom)`, that is the way Portage would do it: the version, the slot and the USE dependencies in the atom all count. `eb` does not resolve dependencies recursively and does not say what `emerge` would actually do; that is what `emerge -pv` is for.

### Order

Alphabetically by `category/name`, ignoring version operators. An `any of:` group sits at the position of its first atom, and its rows keep the order from the ebuild (Portage prefers the first one too). Blockers are at the end.

### A package without dependencies or without an ebuild

```text
Dependencies:   none for 1.0 (gentoo)
Dependencies:   no ebuild in the local tree and not installed
Dependencies:   cannot be parsed for 1.0 (gentoo)
```

The last case is an ebuild with an invalid dependency string that Portage cannot reduce.

## Language

Everything `eb` prints (the table, the summary, the `-u` and `-d` sections, the help, errors) is in Polish when the system language is Polish, and in English in every other case. The first of these variables that is set decides, as in gettext: `LANGUAGE`, `LC_ALL`, `LC_MESSAGES`, `LANG`. A value starting with `pl` means Polish.

```bash
eb github-cli                   # in Polish under LANG=pl_PL.UTF-8
LC_ALL=C eb github-cli          # in English
LANGUAGE=pl eb github-cli       # in Polish, although LANG is different
```

Package names, versions, repositories, atoms and USE flag descriptions (these come from the Portage tree) stay as they are. The output layout is the same in both languages, only the words change; the label column of the summary is wider, because `Najnowsza stabilna:` is longer than `Latest stable:`. The equivalents of the most important words:

| English | Polish |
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

The full list is in `eb/messages.py`. The documentation gives its examples in English, because that is what the output looks like in scripts and on systems without a Polish locale.

## Colours

`eb` colours its output only when standard output is a terminal and the `NO_COLOR` variable is unset or empty. When redirected to a file or a pipe the output is plain text.

| Element | Colour |
|---|---|
| `stable` status | green |
| `testing` status | yellow |
| `live` status | magenta |
| `unsupported` status | dimmed |
| the version and `installed` in an installed table row, the installed versions in `Installed` | cyan |
| table header | bold |
| `Status: up to date…` | green |
| `Status: update available…` | yellow |
| enabled USE flag (`-u`) | red |
| disabled USE flag (`-u`) | light blue |
| the `USE flags` header and the `USE_EXPAND` group names | bold |
| `VISIBLE` (`-m`): `yes` | green |
| `VISIBLE`: `no` | red |
| the keyword of your architecture in `KEYWORDS`: stable, testing, excluded | green, yellow, red |
| the comment from `package.mask` | dimmed |
| `ACCEPTED` (`-l`): `yes`, `no` | green, red |
| satisfied dependency (`-d`): the installed version | cyan |
| unsatisfied dependency: `not installed` | red |
| unsatisfied dependency: a `(does not match)` version, a `(blocked)` blocker | yellow |
| an unsatisfied row of an `any of:` group when another one satisfies it | dimmed |
| the `Dependencies` header and the dependency table header | bold |
| `error:` | red |
| `warning:` | yellow |
| the atom in the header | bold |

## Examples

### A package from an overlay, an update in testing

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

### An installed live ebuild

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

### Several installed slots

Abridged, because `dev-lang/python` has several dozen ebuilds:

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

Each slot has its own `Latest stable` and `Latest testing`; [statuses.md](statuses.md#several-slots) explains why.

### A different architecture

```bash
eb dev-util/github-cli --arch arm64
```

The statuses in the table, `Latest stable`, `Latest testing` and the summary are computed for `arm64` from the same `KEYWORDS`. The installed versions still come from this system.

### Overlays not configured locally

Abridged:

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

A package that is not in any configured repository:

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

### An ambiguous name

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

### Without the network

```bash
eb github-cli --offline
```

The output has the same layout, but without `not synced` and `not configured` rows and without `Newer upstream`. `eb` does not connect to the network at all.

When the network is unavailable without `--offline`, `eb` prints one warning on stderr and shows the local data:

```text
warning: ebuilds.info unavailable, showing local Portage tree only
```

### The list of repositories

```text
$ eb --list-repos
NAME          PATH
gentoo        /var/db/repos/gentoo
gentstore     /var/db/repos/gentstore
guru          /var/db/repos/guru
hyproverlay   /var/db/repos/hyproverlay
overlay-nuda  /var/db/repos/overlay-nuda
```

If an overlay is not on this list, Portage does not see it and `eb` will not show its ebuilds either. Check `/etc/portage/repos.conf` first.

## In scripts

- **The result** (the table, the `Masks and keywords`, `Licenses`, `USE flags` and `Dependencies` sections, `--list-repos`) goes to stdout.
- **Errors, warnings and the list of ambiguous names** go to stderr.
- **Colours** switch themselves off when the output is redirected.
- **The language** depends on the locale; a script that reads the output should set `LC_ALL=C` to get English regardless of the machine.
- **Exit codes** (`0`, `1`, `2`, `130`) are described in [errors.md](errors.md).
- **A fixed architecture:** for comparisons between machines, pass `--arch`.
- **A reproducible result:** pass `--offline` so that the result depends only on the local tree.
